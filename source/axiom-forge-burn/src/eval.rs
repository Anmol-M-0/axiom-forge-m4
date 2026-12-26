use anyhow::{Context, Result};
use burn::{prelude::*, tensor::TensorData};
use serde::Serialize;
use std::collections::{BTreeMap, HashMap};

use crate::{
    constants::{DIGIT_CLASSES, MAX_DIGITS, MAX_NODES, OUTPUT_STEPS, PAD_ID, PREFIX_FEATURES, TRACE_TARGETS},
    data::{prefix_feature_vec, Example},
    model::Model,
};

#[derive(Debug, Serialize, Clone)]
pub struct EvalMetrics {
    pub count: usize,
    pub free_running_exact_match: f64,
    pub valid_integer_rate: f64,
    pub mean_absolute_error_on_valid_outputs: f64,
    pub unique_predictions: usize,
    pub top_prediction: Option<String>,
    pub top_prediction_share: f64,
    pub target_majority_share: f64,
    pub constant_one_baseline_accuracy: f64,
    pub training_majority_answer: u64,
    pub training_majority_baseline_accuracy: f64,
    pub prediction_distribution: BTreeMap<String, usize>,
    pub target_distribution: BTreeMap<String, usize>,
    pub mean_generated_sequence_log_probability: f64,
    pub mean_generated_token_entropy: f64,
    pub intermediate_node_exact_match: f64,
    pub intermediate_nodes_scored: usize,
    pub by_root_operator: BTreeMap<String, GroupMetrics>,
    pub by_expression_depth: BTreeMap<String, GroupMetrics>,
    pub by_template_skeleton: BTreeMap<String, GroupMetrics>,
    pub by_target_value: BTreeMap<String, GroupMetrics>,
    pub macro_exact_by_template: f64,
    pub macro_exact_by_target: f64,
    pub predictions: Vec<PredictionRecord>,
}

#[derive(Debug, Serialize, Clone)]
pub struct PredictionRecord {
    pub example_id: String,
    pub split: String,
    pub expression: String,
    pub operand_group: String,
    pub root_operator: String,
    pub expression_depth: usize,
    pub template_skeleton: String,
    pub template_family: Option<String>,
    pub expected_integer: u64,
    pub predicted_integer: Option<u64>,
    pub exact_match: bool,
    pub sequence_log_probability: f64,
    pub mean_generated_token_entropy: f64,
}

#[derive(Debug, Serialize, Clone)]
pub struct GroupMetrics {
    pub count: usize,
    pub exact_match: f64,
    pub unique_predictions: usize,
    pub top_prediction_share: f64,
}

#[derive(Debug, Serialize)]
pub struct TeacherForcedMetrics {
    pub tokens_scored: usize,
    pub token_accuracy: f64,
    pub sequence_exact_match: f64,
    pub mean_token_nll: f64,
    pub multiclass_brier: f64,
    pub token_ece_10_bins: f64,
}

#[derive(Debug)]
struct Generated {
    value: Option<u64>,
    log_probability: f64,
    mean_entropy: f64,
}

fn tensor_f32(data: Vec<f32>, rows: usize, cols: usize, device: &Device) -> Tensor<2> {
    Tensor::<2>::from_data(TensorData::new(data, [rows, cols]), device)
}

fn constrained_integer_logits(logits: &[f32], generated: &[i32]) -> Vec<f32> {
    let mut legal = logits.to_vec();
    legal[PAD_ID as usize] = f32::NEG_INFINITY;
    let at_digit_limit = generated.len() >= MAX_DIGITS;
    let zero_already_emitted = generated.first() == Some(&0);
    if at_digit_limit || zero_already_emitted {
        for (token_id, logit) in legal.iter_mut().enumerate() {
            if token_id != 10 { *logit = f32::NEG_INFINITY; }
        }
    } else if generated.is_empty() {
        // A canonical unsigned decimal integer is either "0" or starts with
        // 1..9; EOS cannot be the first token.
        legal[10] = f32::NEG_INFINITY;
    }
    legal
}

fn row_argmax_and_probs(logits: &[f32]) -> (usize, Vec<f64>) {
    let max_logit = logits.iter().copied().fold(f32::NEG_INFINITY, f32::max) as f64;
    let exps: Vec<f64> = logits.iter().map(|v| ((*v as f64) - max_logit).exp()).collect();
    let sum: f64 = exps.iter().sum();
    let probs: Vec<f64> = exps.iter().map(|v| v / sum.max(f64::MIN_POSITIVE)).collect();
    let mut best = 0usize;
    for index in 1..probs.len() {
        if probs[index] > probs[best] { best = index; }
    }
    (best, probs)
}

fn greedy_batch(
    model: &Model,
    encoded: Tensor<2>,
    count: usize,
    device: &Device,
) -> Result<Vec<Generated>> {
    let mut generated: Vec<Vec<i32>> = vec![Vec::new(); count];
    let mut finished = vec![false; count];
    let mut log_probability = vec![0.0f64; count];
    let mut entropy_sum = vec![0.0f64; count];
    let mut entropy_steps = vec![0usize; count];

    for _step in 0..OUTPUT_STEPS {
        let mut prefixes = Vec::with_capacity(count * PREFIX_FEATURES);
        for tokens in &generated {
            prefixes.extend(prefix_feature_vec(tokens));
        }
        let prefix_tensor = tensor_f32(prefixes, count, PREFIX_FEATURES, device);
        let logits = model.decode_next(encoded.clone(), prefix_tensor);
        let values = logits.into_data().try_to_vec::<f32>()?;
        for row in 0..count {
            if finished[row] { continue; }
            let start = row * DIGIT_CLASSES;
            // PAD is a training-only sequence-padding symbol, never a legal output.
            let legal_logits = constrained_integer_logits(
                &values[start..start + DIGIT_CLASSES],
                &generated[row],
            );
            if values[start..start + DIGIT_CLASSES].iter().any(|value| !value.is_finite()) {
                anyhow::bail!("decoder emitted a non-finite logit");
            }
            let (token, probs) = row_argmax_and_probs(&legal_logits);
            let probability = probs[token].max(f64::MIN_POSITIVE);
            log_probability[row] += probability.ln();
            entropy_sum[row] += probs.iter().filter(|p| **p > 0.0).map(|p| -p * p.ln()).sum::<f64>();
            entropy_steps[row] += 1;
            if token == 10 { // EOS
                finished[row] = true;
            } else if token == PAD_ID as usize || token > 9 {
                finished[row] = true;
            } else {
                generated[row].push(token as i32);
            }
        }
        if finished.iter().all(|value| *value) { break; }
    }

    Ok((0..count).map(|row| {
        let value = if finished[row] && !generated[row].is_empty() {
            let text: String = generated[row].iter().map(|d| char::from_digit(*d as u32, 10).unwrap_or('?')).collect();
            text.parse::<u64>().ok()
        } else {
            None
        };
        Generated {
            value,
            log_probability: log_probability[row],
            mean_entropy: entropy_sum[row] / entropy_steps[row].max(1) as f64,
        }
    }).collect())
}

pub fn decode_trace(logits: &[f32], slot: usize) -> Option<u64> {
    let mut text = String::new();
    for position in 0..MAX_DIGITS {
        let base = (slot * MAX_DIGITS + position) * DIGIT_CLASSES;
        let (token, _) = row_argmax_and_probs(&logits[base..base + DIGIT_CLASSES]);
        if token == PAD_ID as usize { continue; }
        if token > 9 { return None; }
        text.push(char::from_digit(token as u32, 10)?);
    }
    if text.is_empty() { None } else { text.parse::<u64>().ok() }
}

fn group_metrics(rows: &[(&Example, Option<u64>)]) -> GroupMetrics {
    let mut distribution = BTreeMap::<String, usize>::new();
    let mut correct = 0usize;
    for (example, prediction) in rows {
        if *prediction == Some(example.target) { correct += 1; }
        *distribution.entry(prediction.map(|v| v.to_string()).unwrap_or_else(|| "INVALID".to_owned())).or_default() += 1;
    }
    let top = distribution.values().copied().max().unwrap_or(0);
    GroupMetrics {
        count: rows.len(),
        exact_match: correct as f64 / rows.len().max(1) as f64,
        unique_predictions: distribution.len(),
        top_prediction_share: top as f64 / rows.len().max(1) as f64,
    }
}

pub fn training_majority_answer(examples: &[Example]) -> Result<u64> {
    if examples.is_empty() {
        anyhow::bail!("cannot compute training majority from an empty split");
    }
    let mut counts = BTreeMap::<u64, usize>::new();
    for example in examples {
        *counts.entry(example.target).or_default() += 1;
    }
    counts.into_iter()
        .max_by(|(value_a, count_a), (value_b, count_b)| count_a.cmp(count_b).then_with(|| value_b.cmp(value_a)))
        .map(|(value, _)| value)
        .context("training target distribution is empty")
}

pub fn predict_features(model: &Model, features: &[f32], device: &Device) -> Result<serde_json::Value> {
    let ast = tensor_f32(features.to_vec(), 1, crate::constants::AST_FEATURES, device);
    let encoded = model.encode(ast);
    let generated = greedy_batch(model, encoded.answer, 1, device)?;
    let result = &generated[0];
    Ok(serde_json::json!({
        "predicted_integer": result.value,
        "sequence_log_probability": result.log_probability,
        "mean_generated_token_entropy": result.mean_entropy,
        "decoder": "autoregressive decimal next-token distributions with a deterministic unsigned-integer grammar mask",
        "probability_note": "sequence_log_probability is the product-factorization likelihood under the constrained decoder distribution; it is not a calibrated probability of answer correctness",
        "verification_boundary": "the exact oracle is evaluated separately after generation and is not present in model-visible input features"
    }))
}

pub fn evaluate_split(
    model: &Model,
    examples: &[Example],
    training_majority_answer: u64,
    device: &Device,
) -> Result<EvalMetrics> {
    let mut predictions: Vec<Option<u64>> = vec![None; examples.len()];
    let mut log_probabilities = vec![0.0f64; examples.len()];
    let mut entropies = vec![0.0f64; examples.len()];
    let mut trace_correct = 0usize;
    let mut trace_scored = 0usize;

    for (batch_index, batch) in examples.chunks(128).enumerate() {
        let batch_size = batch.len();
        let mut ast_data = Vec::with_capacity(batch_size * crate::constants::AST_FEATURES);
        for example in batch { ast_data.extend_from_slice(&example.features); }
        let ast = tensor_f32(ast_data, batch_size, crate::constants::AST_FEATURES, device);
        let encoded = model.encode(ast);
        let outputs = greedy_batch(model, encoded.answer, batch_size, device)?;
        for (offset, result) in outputs.into_iter().enumerate() {
            let index = batch_index * 128 + offset;
            predictions[index] = result.value;
            log_probabilities[index] = result.log_probability;
            entropies[index] = result.mean_entropy;
        }

        let trace_tensor = model.predict_intermediate(encoded.nodes);
        let trace_data = trace_tensor.into_data().try_to_vec::<f32>()?;
        for (row, example) in batch.iter().enumerate() {
            let row_start = row * TRACE_TARGETS * DIGIT_CLASSES;
            let row_logits = &trace_data[row_start..row_start + TRACE_TARGETS * DIGIT_CLASSES];
            for (slot, expected) in example.trace_values.iter().enumerate().take(MAX_NODES) {
                if let Some(expected) = expected {
                    trace_scored += 1;
                    if decode_trace(row_logits, slot) == Some(*expected) { trace_correct += 1; }
                }
            }
        }
    }

    let mut target_distribution = BTreeMap::<String, usize>::new();
    let mut prediction_distribution = BTreeMap::<String, usize>::new();
    let mut by_operator_rows: HashMap<String, Vec<(&Example, Option<u64>)>> = HashMap::new();
    let mut by_depth_rows: HashMap<String, Vec<(&Example, Option<u64>)>> = HashMap::new();
    let mut by_template_rows: HashMap<String, Vec<(&Example, Option<u64>)>> = HashMap::new();
    let mut by_target_rows: HashMap<String, Vec<(&Example, Option<u64>)>> = HashMap::new();
    let mut exact = 0usize;
    let mut valid = 0usize;
    let mut absolute_error = 0f64;
    let mut prediction_records = Vec::with_capacity(examples.len());

    for (index, example) in examples.iter().enumerate() {
        *target_distribution.entry(example.target.to_string()).or_default() += 1;
        let prediction = predictions[index];
        *prediction_distribution.entry(prediction.map(|v| v.to_string()).unwrap_or_else(|| "INVALID".to_owned())).or_default() += 1;
        if prediction.is_some() { valid += 1; }
        if prediction == Some(example.target) { exact += 1; }
        if let Some(value) = prediction {
            absolute_error += value.abs_diff(example.target) as f64;
        }
        prediction_records.push(PredictionRecord {
            example_id: example.example_id.clone(),
            split: example.split.clone(),
            expression: example.expression.clone(),
            operand_group: example.operand_group.clone(),
            root_operator: example.root_operator.clone(),
            expression_depth: example.expression_depth,
            template_skeleton: example.template_skeleton.clone(),
            template_family: example.template_family.clone(),
            expected_integer: example.target,
            predicted_integer: prediction,
            exact_match: prediction == Some(example.target),
            sequence_log_probability: log_probabilities[index],
            mean_generated_token_entropy: entropies[index],
        });
        by_operator_rows.entry(example.root_operator.clone()).or_default().push((example, prediction));
        by_depth_rows.entry(example.expression_depth.to_string()).or_default().push((example, prediction));
        by_template_rows.entry(example.template_skeleton.clone()).or_default().push((example, prediction));
        by_target_rows.entry(example.target.to_string()).or_default().push((example, prediction));
    }
    let count = examples.len().max(1);
    let top_prediction = prediction_distribution.iter().max_by_key(|(_, n)| *n).map(|(key, _)| key.clone());
    let top_prediction_count = prediction_distribution.values().copied().max().unwrap_or(0);
    let target_mode = target_distribution.values().copied().max().unwrap_or(0);
    let mean_abs_error = absolute_error / valid.max(1) as f64;
    let constant_one_baseline_accuracy = examples.iter().filter(|example| example.target == 1).count() as f64 / count as f64;
    let training_majority_baseline_accuracy = examples.iter()
        .filter(|example| example.target == training_majority_answer)
        .count() as f64 / count as f64;

    let by_root_operator: BTreeMap<String, GroupMetrics> = by_operator_rows.into_iter().map(|(key, rows)| (key, group_metrics(&rows))).collect();
    let by_expression_depth: BTreeMap<String, GroupMetrics> = by_depth_rows.into_iter().map(|(key, rows)| (key, group_metrics(&rows))).collect();
    let by_template_skeleton: BTreeMap<String, GroupMetrics> = by_template_rows.into_iter().map(|(key, rows)| (key, group_metrics(&rows))).collect();
    let by_target_value: BTreeMap<String, GroupMetrics> = by_target_rows.into_iter().map(|(key, rows)| (key, group_metrics(&rows))).collect();
    let macro_exact_by_template = by_template_skeleton.values().map(|m| m.exact_match).sum::<f64>() / by_template_skeleton.len().max(1) as f64;
    let macro_exact_by_target = by_target_value.values().map(|m| m.exact_match).sum::<f64>() / by_target_value.len().max(1) as f64;

    Ok(EvalMetrics {
        count: examples.len(),
        free_running_exact_match: exact as f64 / count as f64,
        valid_integer_rate: valid as f64 / count as f64,
        mean_absolute_error_on_valid_outputs: mean_abs_error,
        unique_predictions: prediction_distribution.len(),
        top_prediction,
        top_prediction_share: top_prediction_count as f64 / count as f64,
        target_majority_share: target_mode as f64 / count as f64,
        constant_one_baseline_accuracy,
        training_majority_answer,
        training_majority_baseline_accuracy,
        prediction_distribution,
        target_distribution,
        mean_generated_sequence_log_probability: log_probabilities.iter().sum::<f64>() / count as f64,
        mean_generated_token_entropy: entropies.iter().sum::<f64>() / count as f64,
        intermediate_node_exact_match: trace_correct as f64 / trace_scored.max(1) as f64,
        intermediate_nodes_scored: trace_scored,
        by_root_operator,
        by_expression_depth,
        by_template_skeleton,
        by_target_value,
        macro_exact_by_template,
        macro_exact_by_target,
        predictions: prediction_records,
    })
}

pub fn teacher_forced_metrics(
    model: &Model,
    examples: &[Example],
    batch_size: usize,
    device: &Device,
) -> Result<TeacherForcedMetrics> {
    let mut token_count = 0usize;
    let mut correct_tokens = 0usize;
    let mut exact_sequences = 0usize;
    let mut nll_sum = 0.0f64;
    let mut brier_sum = 0.0f64;
    let mut calibration: Vec<(f64, bool)> = Vec::new();

    for batch in examples.chunks(batch_size) {
        let (ast, prefixes, answer_targets, _) = crate::data::build_batch_tensors(batch, device);
        let encoded = model.encode(ast);
        let repeated = Tensor::cat(vec![encoded.answer; OUTPUT_STEPS], 0);
        let logits = model.decode_next(repeated, prefixes).into_data().try_to_vec::<f32>()?;
        let mut batch_exact = vec![true; batch.len()];
        for step in 0..OUTPUT_STEPS {
            for (sample_index, example) in batch.iter().enumerate() {
                let target = example.output_tokens[step];
                if target == PAD_ID { continue; }
                let row = step * batch.len() + sample_index;
                let start = row * DIGIT_CLASSES;
                let (prediction, probs) = row_argmax_and_probs(&logits[start..start + DIGIT_CLASSES]);
                let is_correct = prediction as i32 == target;
                token_count += 1;
                if is_correct { correct_tokens += 1; } else { batch_exact[sample_index] = false; }
                let probability = probs[target as usize].max(f64::MIN_POSITIVE);
                nll_sum += -probability.ln();
                let mut brier = 0.0;
                for (class, p) in probs.iter().enumerate() {
                    let y = if class == target as usize { 1.0 } else { 0.0 };
                    brier += (p - y).powi(2);
                }
                brier_sum += brier;
                let confidence = probs[prediction];
                calibration.push((confidence, is_correct));
            }
        }
        exact_sequences += batch_exact.into_iter().filter(|x| *x).count();
    }

    let bins = 10usize;
    let mut ece = 0.0f64;
    for bin in 0..bins {
        let low = bin as f64 / bins as f64;
        let high = (bin + 1) as f64 / bins as f64;
        let values: Vec<_> = calibration.iter().filter(|(confidence, _)| {
            *confidence >= low && (*confidence < high || (bin == bins - 1 && *confidence <= high))
        }).collect();
        if values.is_empty() { continue; }
        let mean_confidence = values.iter().map(|x| x.0).sum::<f64>() / values.len() as f64;
        let accuracy = values.iter().filter(|x| x.1).count() as f64 / values.len() as f64;
        ece += values.len() as f64 / calibration.len().max(1) as f64 * (mean_confidence - accuracy).abs();
    }

    Ok(TeacherForcedMetrics {
        tokens_scored: token_count,
        token_accuracy: correct_tokens as f64 / token_count.max(1) as f64,
        sequence_exact_match: exact_sequences as f64 / examples.len().max(1) as f64,
        mean_token_nll: nll_sum / token_count.max(1) as f64,
        multiclass_brier: brier_sum / token_count.max(1) as f64,
        token_ece_10_bins: ece,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn integer_decoder_enforces_canonical_grammar() {
        let logits = vec![0.0f32; DIGIT_CLASSES];
        let first = constrained_integer_logits(&logits, &[]);
        assert!(first[10].is_infinite() && first[10].is_sign_negative());
        assert!(first[PAD_ID as usize].is_infinite());
        assert!(first[0].is_finite());

        let after_zero = constrained_integer_logits(&logits, &[0]);
        assert!(after_zero[10].is_finite());
        assert!(after_zero[..10].iter().all(|v| v.is_infinite() && v.is_sign_negative()));

        let after_nonzero = constrained_integer_logits(&logits, &[4]);
        assert!(after_nonzero[10].is_finite());
        assert!(after_nonzero[..10].iter().all(|v| v.is_finite()));

        let at_limit = constrained_integer_logits(&logits, &vec![7; MAX_DIGITS]);
        assert!(at_limit[10].is_finite());
        assert!(at_limit[..10].iter().all(|v| v.is_infinite() && v.is_sign_negative()));
    }

    #[test]
    fn training_majority_is_deterministic_on_ties() {
        let examples = vec![
            Example { example_id: "a".into(), split: "train".into(), expression: "PHI(1)".into(), root_operator: "PHI".into(), expression_depth: 1, template_skeleton: "PHI(N)".into(), template_family: None, operand_group: "a".into(), features: vec![], target: 1, output_tokens: vec![], trace_targets: vec![], trace_values: vec![], node_count: 2 },
            Example { example_id: "b".into(), split: "train".into(), expression: "PHI(2)".into(), root_operator: "PHI".into(), expression_depth: 1, template_skeleton: "PHI(N)".into(), template_family: None, operand_group: "b".into(), features: vec![], target: 2, output_tokens: vec![], trace_targets: vec![], trace_values: vec![], node_count: 2 },
        ];
        assert_eq!(training_majority_answer(&examples).unwrap(), 1);
    }

    #[test]
    fn template_skeleton_groups_numeric_variants() {
        use crate::ast::AstNode;
        use serde_json::json;
        let left = AstNode::from_json(&json!(["OMEGA", ["GCD", 13, 18]])).unwrap();
        let right = AstNode::from_json(&json!(["OMEGA", ["GCD", 25, 28]])).unwrap();
        assert_eq!(left.template_skeleton(), "OMEGA(GCD(N,N))");
        assert_eq!(left.template_skeleton(), right.template_skeleton());
    }

    #[test]
    fn grouped_metrics_do_not_hide_invalid_predictions() {
        let dummy = Example {
            example_id: "x".into(), split: "test".into(), expression: "GCD(4,6)".into(),
            root_operator: "GCD".into(), expression_depth: 1, template_skeleton: "GCD(N,N)".into(), template_family: None, operand_group: "pair:4:6".into(),
            features: vec![], target: 2, output_tokens: vec![], trace_targets: vec![],
            trace_values: vec![], node_count: 3,
        };
        let metrics = group_metrics(&[(&dummy, None)]);
        assert_eq!(metrics.exact_match, 0.0);
        assert_eq!(metrics.unique_predictions, 1);
    }
}
