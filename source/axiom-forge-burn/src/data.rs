use anyhow::{bail, Context, Result};
use burn::tensor::{Int, Tensor, TensorData};
use serde::Deserialize;
use serde_json::Value;
use std::{collections::{BTreeMap, HashMap, HashSet}, fs::File, io::{BufRead, BufReader}, path::{Path, PathBuf}};

use crate::{ast::{encode_ast, AstNode}, constants::{
    AST_FEATURES, DIGIT_CLASSES, EOS_ID, MAX_DIGITS, MAX_NODES, OUTPUT_STEPS,
    PAD_ID, PREFIX_CLASSES, PREFIX_FEATURES, TRACE_TARGETS,
}};

#[derive(Debug, Deserialize)]
pub struct DatasetRow {
    pub example_id: String,
    pub split: String,
    pub expression: String,
    pub program_ast: Value,
    pub target: String,
    pub target_integer: u64,
    #[serde(default)]
    pub root_operator: Option<String>,
    #[serde(default)]
    pub expression_depth: Option<usize>,
    pub operand_group: String,
    #[serde(default)]
    pub template_family: Option<String>,
}

#[derive(Debug, Clone)]
pub struct Example {
    pub example_id: String,
    pub split: String,
    pub expression: String,
    pub root_operator: String,
    pub expression_depth: usize,
    pub template_skeleton: String,
    pub template_family: Option<String>,
    pub operand_group: String,
    pub features: Vec<f32>,
    pub target: u64,
    pub output_tokens: Vec<i32>,
    pub trace_targets: Vec<i32>,
    pub trace_values: Vec<Option<u64>>,
    pub node_count: usize,
}

pub fn decimal_tokens(value: u64) -> Result<Vec<i32>> {
    let text = value.to_string();
    if text.len() > MAX_DIGITS {
        bail!("target {value} exceeds MAX_DIGITS={MAX_DIGITS}");
    }
    let mut tokens = vec![PAD_ID; OUTPUT_STEPS];
    for (index, ch) in text.chars().enumerate() {
        tokens[index] = ch.to_digit(10).context("invalid target digit")? as i32;
    }
    tokens[text.len()] = EOS_ID;
    Ok(tokens)
}

pub fn fixed_decimal_digits(value: u64) -> Result<Vec<i32>> {
    let text = value.to_string();
    if text.len() > MAX_DIGITS {
        bail!("trace value {value} exceeds MAX_DIGITS={MAX_DIGITS}");
    }
    let mut digits = vec![PAD_ID; MAX_DIGITS];
    let offset = MAX_DIGITS - text.len();
    for (index, ch) in text.chars().enumerate() {
        digits[offset + index] = ch.to_digit(10).context("invalid trace digit")? as i32;
    }
    Ok(digits)
}

pub fn prefix_features(output_tokens: &[i32], step: usize) -> Result<Vec<f32>> {
    if output_tokens.len() != OUTPUT_STEPS || step >= OUTPUT_STEPS {
        bail!("invalid output sequence or decoder step");
    }
    let mut features = vec![0.0f32; PREFIX_FEATURES];
    for slot in 0..OUTPUT_STEPS {
        let token = if slot == 0 {
            12usize // BOS
        } else if slot <= step {
            let previous = output_tokens[slot - 1];
            if previous < 0 || previous as usize >= PREFIX_CLASSES { bail!("invalid prefix token"); }
            previous as usize
        } else {
            PAD_ID as usize
        };
        features[slot * PREFIX_CLASSES + token] = 1.0;
    }
    Ok(features)
}

fn row_to_example(row: DatasetRow) -> Result<Example> {
    let ast = AstNode::from_json(&row.program_ast)
        .with_context(|| format!("{}: malformed AST", row.example_id))?;
    if ast.render() != row.expression {
        bail!("{}: rendered expression does not match AST", row.example_id);
    }
    let root_operator = ast.root_operator()
        .context("formal number-theory expression must have an operator at the root")?
        .to_owned();
    if let Some(metadata_operator) = row.root_operator.as_deref() {
        if metadata_operator != root_operator {
            bail!("{}: root_operator metadata disagrees with AST", row.example_id);
        }
    }
    let expression_depth = ast.operation_depth();
    let template_skeleton = ast.template_skeleton();
    if let Some(metadata_depth) = row.expression_depth {
        if metadata_depth != expression_depth {
            bail!("{}: expression_depth metadata disagrees with AST", row.example_id);
        }
    }
    let encoded = encode_ast(&ast).with_context(|| format!("{}: AST encoding", row.example_id))?;
    if encoded.root_value != row.target_integer {
        bail!(
            "{}: independent Rust oracle returned {}, dataset says {}",
            row.example_id, encoded.root_value, row.target_integer
        );
    }
    if row.target.parse::<u64>().ok() != Some(row.target_integer) {
        bail!("{}: target string/value mismatch", row.example_id);
    }

    let output_tokens = decimal_tokens(row.target_integer)?;
    let mut trace_targets = vec![PAD_ID; TRACE_TARGETS];
    for (slot, value) in encoded.trace_values.iter().enumerate() {
        if let Some(value) = value {
            let digits = fixed_decimal_digits(*value)?;
            let offset = slot * MAX_DIGITS;
            trace_targets[offset..offset + MAX_DIGITS].copy_from_slice(&digits);
        }
    }

    Ok(Example {
        example_id: row.example_id,
        split: row.split,
        expression: row.expression,
        root_operator,
        expression_depth,
        template_skeleton,
        template_family: row.template_family,
        operand_group: row.operand_group,
        features: encoded.features,
        target: row.target_integer,
        output_tokens,
        trace_targets,
        trace_values: encoded.trace_values,
        node_count: encoded.node_count,
    })
}

pub fn load_jsonl(path: &Path) -> Result<Vec<Example>> {
    let file = File::open(path).with_context(|| format!("opening {}", path.display()))?;
    let reader = BufReader::new(file);
    let mut examples = Vec::new();
    for (line_index, line) in reader.lines().enumerate() {
        let line = line?;
        if line.trim().is_empty() { continue; }
        let row: DatasetRow = serde_json::from_str(&line)
            .with_context(|| format!("{} line {}", path.display(), line_index + 1))?;
        examples.push(row_to_example(row)?);
    }
    Ok(examples)
}

pub fn load_split_map(dataset_dir: &Path) -> Result<BTreeMap<String, Vec<Example>>> {
    let rows = load_jsonl(&dataset_dir.join("examples.jsonl"))?;
    let mut splits: BTreeMap<String, Vec<Example>> = BTreeMap::new();
    for row in rows {
        splits.entry(row.split.clone()).or_default().push(row);
    }
    Ok(splits)
}

pub fn validate_dataset(dataset_dir: &Path) -> Result<Value> {
    let splits = load_split_map(dataset_dir)?;
    let mut counts = BTreeMap::new();
    let mut expr_to_split: HashMap<String, String> = HashMap::new();
    let mut group_to_split: HashMap<String, String> = HashMap::new();
    let mut example_ids = HashSet::new();
    let mut duplicate_ids = 0usize;
    let mut duplicate_expr = 0usize;
    let mut group_leaks = 0usize;
    let mut target_counts: BTreeMap<String, usize> = BTreeMap::new();
    let mut operator_counts: BTreeMap<String, usize> = BTreeMap::new();

    for (split_name, rows) in &splits {
        counts.insert(split_name.clone(), rows.len());
        for row in rows {
            if !example_ids.insert(row.example_id.clone()) { duplicate_ids += 1; }
            if expr_to_split.insert(row.expression.clone(), split_name.clone()).is_some() {
                duplicate_expr += 1;
            }
            if let Some(previous) = group_to_split.insert(row.operand_group.clone(), split_name.clone()) {
                if previous != *split_name { group_leaks += 1; }
            }
            *target_counts.entry(row.target.to_string()).or_default() += 1;
            *operator_counts.entry(row.root_operator.clone()).or_default() += 1;
        }
    }
    if duplicate_ids > 0 { bail!("duplicate example IDs: {duplicate_ids}"); }
    if duplicate_expr > 0 { bail!("duplicate expressions across or within splits: {duplicate_expr}"); }
    if group_leaks > 0 { bail!("operand-group leakage across splits: {group_leaks}"); }
    let train = splits.get("train").context("train split missing")?;
    let validation = splits.get("validation").context("validation split missing")?;
    let test = splits.get("test").context("test split missing")?;
    let ood = splits.get("ood_composition").context("ood_composition split missing")?;
    let total: usize = counts.values().sum();
    if total == 0 || train.is_empty() || validation.is_empty() || test.is_empty() || ood.is_empty() {
        bail!("required dataset split is empty");
    }
    Ok(serde_json::json!({
        "status": "PASS",
        "records": total,
        "split_counts": counts,
        "duplicate_example_ids": duplicate_ids,
        "duplicate_expressions": duplicate_expr,
        "operand_group_leaks": group_leaks,
        "root_operator_counts": operator_counts,
        "target_distribution": target_counts,
        "positive_only": true,
        "label_validation": "every row independently recomputed by the Rust number-theory oracle",
        "input_label_separation": "AST features are constructed only from program_ast; target fields are used only as supervision",
        "training_rows": train.len(),
        "validation_rows": validation.len(),
        "test_rows": test.len(),
        "ood_composition_rows": ood.len(),
    }))
}

pub fn build_batch_tensors(
    examples: &[Example],
    device: &burn::prelude::Device,
) -> (Tensor<2>, Tensor<2>, Tensor<1, Int>, Tensor<2, Int>) {
    let batch = examples.len();
    let mut ast_data = Vec::with_capacity(batch * AST_FEATURES);
    let mut prefix_data = Vec::with_capacity(batch * OUTPUT_STEPS * PREFIX_FEATURES);
    let mut answer_targets = Vec::with_capacity(batch * OUTPUT_STEPS);
    let mut trace_targets = Vec::with_capacity(batch * TRACE_TARGETS);

    for example in examples {
        ast_data.extend_from_slice(&example.features);
        trace_targets.extend_from_slice(&example.trace_targets);
    }
    // Step-major order: [step0 × batch, step1 × batch, ...]. The encoded AST
    // batch is repeated in the same order by the training loop.
    for step in 0..OUTPUT_STEPS {
        for example in examples {
            prefix_data.extend(prefix_features(&example.output_tokens, step).expect("valid prefix"));
            answer_targets.push(example.output_tokens[step]);
        }
    }

    let ast = Tensor::<2>::from_data(TensorData::new(ast_data, [batch, AST_FEATURES]), device);
    let prefixes = Tensor::<2>::from_data(
        TensorData::new(prefix_data, [batch * OUTPUT_STEPS, PREFIX_FEATURES]), device,
    );
    let answers = Tensor::<1, Int>::from_data(
        TensorData::new(answer_targets, [batch * OUTPUT_STEPS]), device,
    );
    let traces = Tensor::<2, Int>::from_data(
        TensorData::new(trace_targets, [batch, TRACE_TARGETS]), device,
    );
    (ast, prefixes, answers, traces)
}

pub fn prefix_feature_vec(generated: &[i32]) -> Vec<f32> {
    let mut features = vec![0.0f32; PREFIX_FEATURES];
    // Match teacher forcing exactly: future positions are one-hot PAD, not all-zero.
    for slot in 1..OUTPUT_STEPS {
        features[slot * PREFIX_CLASSES + PAD_ID as usize] = 1.0;
    }
    features[BOS_ID_INDEX] = 1.0;
    for (index, token) in generated.iter().enumerate() {
        let slot = index + 1;
        if slot >= OUTPUT_STEPS { break; }
        if *token >= 0 && (*token as usize) < PREFIX_CLASSES {
            let start = slot * PREFIX_CLASSES;
            features[start..start + PREFIX_CLASSES].fill(0.0);
            features[start + *token as usize] = 1.0;
        }
    }
    features
}

pub fn prefix_for_inference(generated: &[i32], device: &burn::prelude::Device) -> Tensor<2> {
    Tensor::<2>::from_data(TensorData::new(prefix_feature_vec(generated), [1, PREFIX_FEATURES]), device)
}

const BOS_ID_INDEX: usize = 12;

pub fn load_balanced_diagnostic(dataset_dir: &Path) -> Result<Vec<Example>> {
    let path = dataset_dir.join("ood_composition_balanced.jsonl");
    if !path.exists() { return Ok(Vec::new()); }
    let mut rows = load_jsonl(&path)?;
    for row in &mut rows {
        // The post-hoc diagnostic intentionally stores only the canonical AST
        // and oracle label. Derive operator/depth from the AST, not from input
        // labels or model features.
        row.split = "ood_composition_balanced_diagnostic".to_owned();
    }
    Ok(rows)
}

pub fn dataset_paths(root: &Path) -> (PathBuf, PathBuf) {
    (root.join("examples.jsonl"), root.join("ood_composition_balanced.jsonl"))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn decimal_target_has_eos_and_padding() {
        let tokens = decimal_tokens(1203).unwrap();
        assert_eq!(&tokens[..5], &[1, 2, 0, 3, EOS_ID]);
        assert!(tokens[5..].iter().all(|x| *x == PAD_ID));
    }


    #[test]
    fn balanced_diagnostic_can_derive_operator_and_depth_from_ast() {
        let row: DatasetRow = serde_json::from_value(serde_json::json!({
            "example_id": "balanced-1",
            "split": "ood_composition_balanced",
            "expression": "OMEGA(GCD(13,18))",
            "program_ast": ["OMEGA", ["GCD", 13, 18]],
            "target": "0",
            "target_integer": 0,
            "operand_group": "pair:13:18"
        })).unwrap();
        let example = row_to_example(row).unwrap();
        assert_eq!(example.root_operator, "OMEGA");
        assert_eq!(example.expression_depth, 2);
        assert_eq!(example.target, 0);
    }

    #[test]
    fn prefix_is_teacher_forced_and_causal() {
        let target = decimal_tokens(42).unwrap();
        let p0 = prefix_features(&target, 0).unwrap();
        let p1 = prefix_features(&target, 1).unwrap();
        assert_eq!(p0[12], 1.0); // BOS
        assert_eq!(p1[12], 1.0); // BOS
        assert_eq!(p1[PREFIX_CLASSES + 4], 1.0); // previous digit '4'
        let inference = prefix_feature_vec(&[4]);
        assert_eq!(inference[12], 1.0);
        assert_eq!(inference[PREFIX_CLASSES + 4], 1.0);
        assert_eq!(inference[2 * PREFIX_CLASSES + PAD_ID as usize], 1.0);
        assert_eq!(inference, p1);
    }
}
