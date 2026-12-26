use burn::{
    nn::{Linear, LinearConfig, Relu},
    prelude::*,
};

use crate::constants::{
    AST_FEATURES, DECODER_HIDDEN_SIZE, DIGIT_CLASSES, HIDDEN_SIZE, PREFIX_FEATURES,
    TRACE_LOGITS,
};
use crate::shared::SharedOperatorModel;
use anyhow::{Context, Result};
use burn::store::ModuleRecord;
use std::path::Path;

/// M1b structured AST encoder + autoregressive decimal decoder.
///
/// The decoder is a shared feed-forward next-token network conditioned on the
/// encoded AST and a teacher-forced prefix. It defines a proper factorization
/// P(y|x) = product_t P(y_t | x, y_<t), unlike independent digit heads.
#[derive(Module, Debug)]
pub struct AxiomModel {
    ast_encoder_1: Linear,
    ast_activation_1: Relu,
    ast_encoder_2: Linear,
    ast_activation_2: Relu,
    answer_decoder_1: Linear,
    answer_activation_1: Relu,
    answer_decoder_2: Linear,
    answer_activation_2: Relu,
    answer_output: Linear,
    intermediate_output: Linear,
}

impl AxiomModel {
    pub fn init(device: &Device) -> Self {
        Self {
            ast_encoder_1: LinearConfig::new(AST_FEATURES, HIDDEN_SIZE).init(device),
            ast_activation_1: Relu::new(),
            ast_encoder_2: LinearConfig::new(HIDDEN_SIZE, HIDDEN_SIZE).init(device),
            ast_activation_2: Relu::new(),
            answer_decoder_1: LinearConfig::new(HIDDEN_SIZE + PREFIX_FEATURES, HIDDEN_SIZE).init(device),
            answer_activation_1: Relu::new(),
            answer_decoder_2: LinearConfig::new(HIDDEN_SIZE, DECODER_HIDDEN_SIZE).init(device),
            answer_activation_2: Relu::new(),
            answer_output: LinearConfig::new(DECODER_HIDDEN_SIZE, DIGIT_CLASSES).init(device),
            intermediate_output: LinearConfig::new(HIDDEN_SIZE, TRACE_LOGITS).init(device),
        }
    }

    pub fn encode(&self, ast_features: Tensor<2>) -> Tensor<2> {
        let hidden = self.ast_activation_1.forward(self.ast_encoder_1.forward(ast_features));
        self.ast_activation_2.forward(self.ast_encoder_2.forward(hidden))
    }

    pub fn decode_next(&self, encoded_ast: Tensor<2>, prefix_features: Tensor<2>) -> Tensor<2> {
        let joined = Tensor::cat(vec![encoded_ast, prefix_features], 1);
        let hidden = self.answer_activation_1.forward(self.answer_decoder_1.forward(joined));
        let hidden = self.answer_activation_2.forward(self.answer_decoder_2.forward(hidden));
        self.answer_output.forward(hidden)
    }

    pub fn predict_intermediate(&self, encoded_ast: Tensor<2>) -> Tensor<2> {
        self.intermediate_output.forward(encoded_ast)
    }
}

/// What an encoder hands on: `answer` for the decoder, one row for each expression; `nodes` for the values in between.
#[derive(Debug, Clone)]
pub struct Encoded {
    pub answer: Tensor<2>,
    pub nodes: Tensor<2>,
}

/// Which encoder a run uses. Everything else, from the data to the losses and the decoder, is the same.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Arm {
    /// Every tree position has its own input weights (B0 and B1).
    Slots,
    /// Every operator has one network, used wherever it stands.
    Shared,
}

#[derive(Module, Debug)]
pub enum Model {
    Slots(AxiomModel),
    Shared(SharedOperatorModel),
}

impl Model {
    pub fn init(arm: Arm, device: &Device) -> Self {
        match arm {
            Arm::Slots => Model::Slots(AxiomModel::init(device)),
            Arm::Shared => Model::Shared(SharedOperatorModel::init(device)),
        }
    }
    /// The file holds the arm's own weights under their own names, so checkpoints of B0 and B1 stay readable.
    pub fn save(&self, checkpoint: &Path) -> Result<()> {
        match self {
            Model::Slots(model) => model.clone().save_file(checkpoint),
            Model::Shared(model) => model.clone().save_file(checkpoint),
        }
        .context("saving Burn checkpoint")
    }
    pub fn load(arm: Arm, checkpoint: &Path, device: &Device) -> Result<Self> {
        let record = ModuleRecord::load(checkpoint).context("loading Burn checkpoint")?;
        match arm {
            Arm::Slots => AxiomModel::init(device).try_load_record(record).map(Model::Slots),
            Arm::Shared => SharedOperatorModel::init(device).try_load_record(record).map(Model::Shared),
        }
        .with_context(|| format!("the checkpoint does not fit the {arm:?} arm; is --arm right?"))
    }
    pub fn encode(&self, ast_features: Tensor<2>) -> Encoded {
        match self {
            Model::Slots(model) => {
                let encoded = model.encode(ast_features);
                Encoded { answer: encoded.clone(), nodes: encoded }
            }
            Model::Shared(model) => model.encode(ast_features),
        }
    }
    pub fn decode_next(&self, answer: Tensor<2>, prefix_features: Tensor<2>) -> Tensor<2> {
        match self {
            Model::Slots(model) => model.decode_next(answer, prefix_features),
            Model::Shared(model) => model.decode_next(answer, prefix_features),
        }
    }
    pub fn predict_intermediate(&self, nodes: Tensor<2>) -> Tensor<2> {
        match self {
            Model::Slots(model) => model.predict_intermediate(nodes),
            Model::Shared(model) => model.predict_intermediate(nodes),
        }
    }
}
