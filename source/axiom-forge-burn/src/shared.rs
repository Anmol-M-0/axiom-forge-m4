//! The shared-operator arm: one small network for each operator, applied wherever that operator stands in an expression.
//!
//! `AxiomModel` gives every tree position its own input weights, so GCD at the root and GCD one level down are two
//! things to learn. Here a node's state depends only on what is below it: a number goes through one shared number
//! network, an operation through the network of its operator, from the leaves up. Depth and child role are not used;
//! the order of the two arguments is.

use burn::{nn::{Linear, LinearConfig, Relu}, prelude::*, tensor::TensorData};
use std::collections::BTreeMap;

use crate::{
    constants::{
        DECODER_HIDDEN_SIZE, DIGIT_CLASSES, HIDDEN_SIZE, MAX_DIGITS, MAX_NODES, NODE_FEATURES, OPERATORS,
        PREFIX_FEATURES, TRACE_LOGITS,
    },
    model::Encoded,
};

const LEAF_FLAG: usize = OPERATORS.len();
const DIGITS: usize = LEAF_FLAG + 1;
/// The digits of a number and its log magnitude.
const NUMBER_FEATURES: usize = MAX_DIGITS * 10 + 1;

#[derive(Module, Debug)]
struct TwoLayers {
    first: Linear,
    second: Linear,
    activation: Relu,
}

impl TwoLayers {
    fn init(inputs: usize, device: &Device) -> Self {
        Self {
            first: LinearConfig::new(inputs, HIDDEN_SIZE).init(device),
            second: LinearConfig::new(HIDDEN_SIZE, HIDDEN_SIZE).init(device),
            activation: Relu::new(),
        }
    }
    fn forward(&self, input: Tensor<2>) -> Tensor<2> {
        let hidden = self.activation.forward(self.first.forward(input));
        self.activation.forward(self.second.forward(hidden))
    }
}

#[derive(Module, Debug)]
pub struct SharedOperatorModel {
    number: TwoLayers,
    /// One for each entry of `OPERATORS`, in that order.
    operators: Vec<TwoLayers>,
    answer_decoder_1: Linear,
    answer_decoder_2: Linear,
    answer_output: Linear,
    /// Reads the value of any node from its state.
    value_output: Linear,
    activation: Relu,
}

pub fn arity(operator: usize) -> usize {
    if matches!(OPERATORS[operator], "GCD" | "LCM" | "COPRIME" | "DIVIDES") { 2 } else { 1 }
}

struct Node {
    /// Place among all slots of the batch.
    slot: usize,
    operator: Option<usize>,
    children: Vec<usize>,
    /// 0 for a number, else one more than the highest child.
    height: usize,
}

/// Reads the tree back from the model-visible features, which are in preorder. Returns the height of the node.
fn read_tree(features: &[f32], base: usize, next: &mut usize, nodes: &mut Vec<Node>) -> usize {
    let slot = *next;
    *next += 1;
    assert!(slot < MAX_NODES, "features do not hold a whole expression");
    let node = &features[slot * NODE_FEATURES..(slot + 1) * NODE_FEATURES];
    let operator = node[..LEAF_FLAG].iter().position(|flag| *flag == 1.0);
    assert!(operator.is_some() != (node[LEAF_FLAG] == 1.0), "a node is a number or an operation");
    let mut children = Vec::new();
    let mut height = 0;
    for _ in 0..operator.map_or(0, arity) {
        children.push(base + *next);
        height = height.max(1 + read_tree(features, base, next, nodes));
    }
    nodes.push(Node { slot: base + slot, operator, children, height });
    height
}

fn rows(source: &Tensor<2>, index: Vec<usize>) -> Tensor<2> {
    let count = index.len();
    let index: Vec<i32> = index.into_iter().map(|i| i as i32).collect();
    source.clone().select(0, Tensor::<1, Int>::from_data(TensorData::new(index, [count]), &source.device()))
}

impl SharedOperatorModel {
    pub fn init(device: &Device) -> Self {
        Self {
            number: TwoLayers::init(NUMBER_FEATURES, device),
            operators: (0..OPERATORS.len()).map(|op| TwoLayers::init(arity(op) * HIDDEN_SIZE, device)).collect(),
            answer_decoder_1: LinearConfig::new(HIDDEN_SIZE + PREFIX_FEATURES, HIDDEN_SIZE).init(device),
            answer_decoder_2: LinearConfig::new(HIDDEN_SIZE, DECODER_HIDDEN_SIZE).init(device),
            answer_output: LinearConfig::new(DECODER_HIDDEN_SIZE, DIGIT_CLASSES).init(device),
            value_output: LinearConfig::new(HIDDEN_SIZE, MAX_DIGITS * DIGIT_CLASSES).init(device),
            activation: Relu::new(),
        }
    }

    pub fn encode(&self, ast_features: Tensor<2>) -> Encoded {
        let [batch, width] = ast_features.dims();
        let data = ast_features.clone().into_data().try_to_vec::<f32>().expect("features are f32");
        let mut nodes = Vec::new();
        for (example, features) in data.chunks(width).enumerate() {
            read_tree(features, example * MAX_NODES, &mut 0, &mut nodes);
        }

        // All numbers first, then one operator at a time, lowest nodes first. Row 0 stands for the empty slots.
        let mut groups: BTreeMap<(usize, Option<usize>), Vec<&Node>> = BTreeMap::new();
        for node in &nodes {
            groups.entry((node.height, node.operator)).or_default().push(node);
        }
        let slots = ast_features.clone().reshape([batch * MAX_NODES, NODE_FEATURES]);
        let mut row_of = vec![0; batch * MAX_NODES];
        let mut filled = 1;
        let mut states = Tensor::<2>::zeros([1, HIDDEN_SIZE], &ast_features.device());
        for ((_, operator), group) in groups {
            let state = match operator {
                None => {
                    let numbers = rows(&slots, group.iter().map(|node| node.slot).collect());
                    self.number.forward(numbers.slice([0..group.len(), DIGITS..DIGITS + NUMBER_FEATURES]))
                }
                Some(operator) => {
                    let argument = |i: usize| rows(&states, group.iter().map(|n| row_of[n.children[i]]).collect());
                    self.operators[operator].forward(Tensor::cat((0..arity(operator)).map(argument).collect(), 1))
                }
            };
            for node in &group {
                row_of[node.slot] = filled;
                filled += 1;
            }
            states = Tensor::cat(vec![states, state], 0);
        }
        Encoded {
            answer: rows(&states, (0..batch).map(|example| row_of[example * MAX_NODES]).collect()),
            nodes: rows(&states, row_of),
        }
    }

    pub fn decode_next(&self, encoded_ast: Tensor<2>, prefix_features: Tensor<2>) -> Tensor<2> {
        let joined = Tensor::cat(vec![encoded_ast, prefix_features], 1);
        let hidden = self.activation.forward(self.answer_decoder_1.forward(joined));
        let hidden = self.activation.forward(self.answer_decoder_2.forward(hidden));
        self.answer_output.forward(hidden)
    }

    /// `nodes` has one row for each slot of each expression. The result has the shape of the other arm's.
    pub fn predict_intermediate(&self, nodes: Tensor<2>) -> Tensor<2> {
        let batch = nodes.dims()[0] / MAX_NODES;
        self.value_output.forward(nodes).reshape([batch, TRACE_LOGITS])
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{ast::{encode_ast_features, AstNode}, constants::AST_FEATURES};
    use burn::{module::Module, optim::GradientsParams};
    use serde_json::{json, Value};

    fn features(expressions: &[Value], device: &Device) -> Tensor<2> {
        let data = expressions
            .iter()
            .flat_map(|e| encode_ast_features(&AstNode::from_json(e).unwrap()).unwrap())
            .collect::<Vec<f32>>();
        Tensor::from_data(TensorData::new(data, [expressions.len(), AST_FEATURES]), device)
    }
    /// The state of every slot, as rows.
    fn states(model: &SharedOperatorModel, expressions: &[Value]) -> (Vec<Vec<f32>>, Vec<Vec<f32>>) {
        let encoded = model.encode(features(expressions, &Device::flex()));
        let split = |t: Tensor<2>| {
            t.into_data().try_to_vec::<f32>().unwrap().chunks(HIDDEN_SIZE).map(<[f32]>::to_vec).collect::<Vec<_>>()
        };
        (split(encoded.answer), split(encoded.nodes))
    }
    fn close(a: &[f32], b: &[f32]) -> bool {
        a.iter().zip(b).all(|(x, y)| (x - y).abs() < 1e-5)
    }

    #[test]
    fn an_expression_has_the_same_state_wherever_it_stands() {
        let model = SharedOperatorModel::init(&Device::flex());
        let (answers, nodes) = states(&model, &[
            json!(["GCD", 12, 18]),
            json!(["PHI", ["GCD", 12, 18]]),
            json!(["DIVIDES", ["TAU", 9], ["GCD", 12, 18]]),
            json!(["GCD", 18, 12]),
        ]);
        let slot = |example: usize, slot: usize| &nodes[example * MAX_NODES + slot];
        assert!(close(&answers[0], slot(0, 0)));
        assert!(close(&answers[0], slot(1, 1)));
        assert!(close(&answers[0], slot(2, 3)));
        assert!(!close(&answers[0], &answers[1]));
        assert!(!close(&answers[0], &answers[3]), "the order of the arguments must be visible");
        assert!(slot(0, 3).iter().all(|x| *x == 0.0), "an empty slot has no state");
        assert!(answers[0].iter().any(|x| *x != 0.0));
    }

    #[test]
    fn an_expression_does_not_depend_on_the_rest_of_the_batch() {
        let model = SharedOperatorModel::init(&Device::flex());
        let all = [json!(["LCM", ["PHI", 7], 4]), json!(["TAU", ["SIGMA", ["LCM", 2, 3]]]), json!(["ISPRIME", 11])];
        let (together, _) = states(&model, &all);
        for (row, expression) in together.iter().zip(all) {
            assert!(close(row, &states(&model, &[expression]).0[0]));
        }
    }

    #[test]
    fn every_place_of_an_operator_trains_the_same_weights() {
        let device = Device::flex().autodiff();
        let model = SharedOperatorModel::init(&device);
        let encoded = model.encode(features(&[json!(["PHI", ["GCD", 12, 18]])], &device));
        let gradients = GradientsParams::from_grads(encoded.answer.sum().backward(), &model);
        // The number network, GCD and PHI, each with two layers of weight and bias. No other operator and no decoder.
        assert_eq!(gradients.len(), 12);
    }

    #[test]
    fn about_as_large_as_the_other_arm() {
        let device = Device::flex();
        let (shared, slots) = (SharedOperatorModel::init(&device).num_params(), crate::model::AxiomModel::init(&device).num_params());
        assert_eq!((shared, slots), (1_944_508, 2_011_868));
    }

    #[test]
    fn a_checkpoint_gives_the_same_model_and_not_the_other_arm() {
        use crate::model::{Arm, Model};
        let device = Device::flex();
        let path = std::env::temp_dir().join(format!("axiom-shared-{}", std::process::id()));
        let model = Model::init(Arm::Shared, &device);
        model.save(&path).unwrap();
        let loaded = Model::load(Arm::Shared, &path, &device).unwrap();
        let wrong = Model::load(Arm::Slots, &path, &device);
        let input = || features(&[json!(["TAU", ["LCM", 4, 6]])], &device);
        let answer = |m: &Model| m.encode(input()).answer.into_data().try_to_vec::<f32>().unwrap();
        assert_eq!(answer(&model), answer(&loaded));
        assert!(wrong.is_err());
        std::fs::remove_file(path.with_extension("bpk")).unwrap(); // weights are read when first used, so only now
    }
}
