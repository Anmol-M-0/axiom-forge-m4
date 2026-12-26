use anyhow::Result;
use burn::{
    module::Module,
    nn::loss::CrossEntropyLossConfig,
    optim::{AdamConfig, GradientsParams},
    prelude::*,
    tensor::{Int, Tensor},
};
use rand::{seq::SliceRandom, SeedableRng};
use rand::rngs::StdRng;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::{fs, path::Path};

use crate::{
    constants::{DIGIT_CLASSES, MAX_DIGITS, OUTPUT_STEPS, PAD_ID, TRACE_TARGETS},
    data::{build_batch_tensors, Example},
    eval::{evaluate_split, teacher_forced_metrics, training_majority_answer},
    model::{Arm, Model},
};

/// What the intermediate head is taught. The answer head, data, optimizer and budget are the same.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Recipe {
    /// As first frozen: digits only. Nothing teaches the empty positions before a number, so
    /// `intermediate_node_exact_match` stays near 0 whatever the model learns.
    One,
    /// Digits as in recipe 1, plus the empty positions of the same nodes, averaged on their own.
    Two,
}

impl Recipe {
    pub fn number(self) -> u8 {
        match self { Recipe::One => 1, Recipe::Two => 2 }
    }
}

#[derive(Debug, Clone)]
pub struct TrainConfig {
    pub epochs: usize,
    pub batch_size: usize,
    pub learning_rate: f64,
    pub trace_weight: f32,
    pub patience: usize,
    pub seed: u64,
    pub arm: Arm,
    pub recipe: Recipe,
}

impl Default for TrainConfig {
    fn default() -> Self {
        Self {
            epochs: 30,
            batch_size: 64,
            learning_rate: 0.001,
            trace_weight: 0.25,
            patience: 6,
            seed: 20261228,
            arm: Arm::Slots,
            recipe: Recipe::Two,
        }
    }
}

#[derive(Debug, Serialize)]
struct EpochRecord {
    epoch: usize,
    train_composite_loss: f64,
    train_answer_loss: f64,
    train_intermediate_loss: f64,
    validation_composite_loss: f64,
    validation_free_running_exact: f64,
    seconds: f64,
}

#[derive(Debug, Serialize)]
struct RunManifest {
    project_version: String,
    burn_version: String,
    backend: String,
    recipe: u8,
    seed: u64,
    config: TrainConfigForManifest,
    architecture: String,
    parameter_count_estimate: usize,
    /// Splits scored after training. A smoke test scores validation only.
    scored_splits: Vec<String>,
    input_encoding: String,
    answer_objective: String,
    intermediate_objective: String,
    positive_only_training: bool,
    checkpoint_policy: String,
    dataset_manifest_sha256: Option<String>,
    capability_manifest_sha256: Option<String>,
    experiment_config_sha256: Option<String>,
    training_majority_answer: u64,
}

#[derive(Debug, Serialize)]
struct TrainConfigForManifest {
    epochs: usize,
    batch_size: usize,
    learning_rate: f64,
    trace_weight: f32,
    patience: usize,
    seed: u64,
}

fn sha256_if_exists(path: &Path) -> Option<String> {
    let bytes = fs::read(path).ok()?;
    Some(format!("{:x}", Sha256::digest(bytes)))
}

fn make_loss_fn(device: &Device) -> burn::nn::loss::CrossEntropyLoss {
    CrossEntropyLossConfig::new()
        .with_pad_tokens(Some(vec![PAD_ID as usize]))
        .init(device)
}

fn batch_has_trace(examples: &[Example]) -> bool {
    examples.iter().any(|sample| sample.trace_targets.iter().any(|x| *x != PAD_ID))
}

/// Targets for the empty positions before the digits of every scored node: `PAD_ID` where the position must be empty,
/// `IGNORED` everywhere else, also in the slots of nodes that are not scored. Numbers are right-aligned, so a scored
/// slot ends with a digit.
const IGNORED: i32 = 0;
fn empty_targets(examples: &[Example]) -> Vec<i32> {
    let mut targets = Vec::with_capacity(examples.len() * TRACE_TARGETS);
    for slot in examples.iter().flat_map(|sample| sample.trace_targets.chunks(MAX_DIGITS)) {
        let scored = slot[MAX_DIGITS - 1] != PAD_ID;
        targets.extend(slot.iter().map(|token| if scored && *token == PAD_ID { PAD_ID } else { IGNORED }));
    }
    targets
}

fn batch_loss(
    model: &Model,
    examples: &[Example],
    device: &Device,
    trace_weight: f32,
    recipe: Recipe,
) -> (Tensor<1>, f32, f32) {
    let (ast, prefixes, answer_targets, trace_targets) = build_batch_tensors(examples, device);
    let batch_size = examples.len();
    let encoded = model.encode(ast);
    let repeated = Tensor::cat(vec![encoded.answer; OUTPUT_STEPS], 0);
    let answer_logits = model.decode_next(repeated, prefixes);
    let answer_loss = make_loss_fn(device).forward(answer_logits, answer_targets);

    let answer_value = answer_loss.clone().into_scalar::<f32>();
    let mut total_loss = answer_loss;
    let mut trace_value = 0.0f32;

    if trace_weight > 0.0 && batch_has_trace(examples) {
        let trace_logits = model.predict_intermediate(encoded.nodes);
        let trace_logits = trace_logits.reshape([batch_size * TRACE_TARGETS, DIGIT_CLASSES]);
        let trace_targets = trace_targets.reshape([batch_size * TRACE_TARGETS]);
        let mut trace_loss = make_loss_fn(device).forward(trace_logits.clone(), trace_targets);
        let empty = empty_targets(examples);
        if recipe == Recipe::Two && empty.contains(&PAD_ID) {
            // Two averages, not one: most positions are empty, and a common average would drown the digits.
            let empty = Tensor::<1, Int>::from_data(TensorData::new(empty, [batch_size * TRACE_TARGETS]), device);
            let empty_loss = CrossEntropyLossConfig::new()
                .with_pad_tokens(Some(vec![IGNORED as usize]))
                .init(device)
                .forward(trace_logits, empty);
            trace_loss = trace_loss + empty_loss;
        }
        trace_value = trace_loss.clone().into_scalar::<f32>();
        total_loss = total_loss + trace_loss * trace_weight;
    }
    (total_loss, answer_value, trace_value)
}

fn validation_loss(model: &Model, examples: &[Example], batch_size: usize, device: &Device, trace_weight: f32, recipe: Recipe) -> Result<f64> {
    let mut weighted_total = 0.0f64;
    let mut seen = 0usize;
    for batch in examples.chunks(batch_size) {
        let (_, answer_loss, trace_loss) = batch_loss(model, batch, device, trace_weight, recipe);
        let composite_loss = answer_loss + trace_weight * trace_loss;
        weighted_total += composite_loss as f64 * batch.len() as f64;
        seen += batch.len();
    }
    if seen == 0 { anyhow::bail!("validation split is empty"); }
    Ok(weighted_total / seen as f64)
}

pub fn train(
    train_rows: &[Example],
    validation_rows: &[Example],
    dataset_splits: &std::collections::BTreeMap<String, Vec<Example>>,
    dataset_dir: &Path,
    out_dir: &Path,
    cfg: TrainConfig,
) -> Result<()> {
    if train_rows.is_empty() || validation_rows.is_empty() {
        anyhow::bail!("train and validation splits must both be non-empty");
    }
    fs::create_dir_all(out_dir)?;
    let device = Device::flex().autodiff();
    device.seed(cfg.seed);

    let training_majority = training_majority_answer(train_rows)?;
    let mut model = Model::init(cfg.arm, &device);
    let mut optimizer = AdamConfig::new().init();
    let mut rng = StdRng::seed_from_u64(cfg.seed);
    let mut history = Vec::new();
    let mut best_validation = f64::INFINITY;
    let mut best_epoch = 0usize;
    let mut stale_epochs = 0usize;
    let checkpoint_base = out_dir.join("best-model");

    for epoch in 1..=cfg.epochs {
        let start = std::time::Instant::now();
        let mut indices: Vec<usize> = (0..train_rows.len()).collect();
        indices.shuffle(&mut rng);
        let mut train_answer_total = 0.0f64;
        let mut train_trace_total = 0.0f64;
        let mut train_seen = 0usize;

        for chunk in indices.chunks(cfg.batch_size) {
            let batch: Vec<Example> = chunk.iter().map(|index| train_rows[*index].clone()).collect();
            let (loss, answer_loss, trace_loss) = batch_loss(&model, &batch, &device, cfg.trace_weight, cfg.recipe);
            let gradients = loss.backward();
            let gradients = GradientsParams::from_grads(gradients, &model);
            model = optimizer.step(cfg.learning_rate, model, gradients);
            train_answer_total += answer_loss as f64 * batch.len() as f64;
            train_trace_total += trace_loss as f64 * batch.len() as f64;
            train_seen += batch.len();
        }

        // Burn's valid() strips the autodiff backend while preserving weights.
        let valid_model = model.valid();
        let validation = validation_loss(
            &valid_model,
            validation_rows,
            cfg.batch_size,
            &Device::flex(),
            cfg.trace_weight,
            cfg.recipe,
        )?;
        let validation_preview = evaluate_split(&valid_model, validation_rows, training_majority, &Device::flex())?;
        let train_answer_loss = train_answer_total / train_seen.max(1) as f64;
        let train_intermediate_loss = train_trace_total / train_seen.max(1) as f64;
        let train_composite_loss = train_answer_loss + cfg.trace_weight as f64 * train_intermediate_loss;
        let record = EpochRecord {
            epoch,
            train_composite_loss,
            train_answer_loss,
            train_intermediate_loss,
            validation_composite_loss: validation,
            validation_free_running_exact: validation_preview.free_running_exact_match,
            seconds: start.elapsed().as_secs_f64(),
        };
        println!(
            "epoch={:02} train={:.5} answer={:.5} trace={:.5} val={:.5} val_free_exact={:.4} sec={:.1}",
            record.epoch, record.train_composite_loss, record.train_answer_loss,
            record.train_intermediate_loss, record.validation_composite_loss,
            record.validation_free_running_exact, record.seconds
        );
        history.push(record);

        if validation < best_validation {
            best_validation = validation;
            best_epoch = epoch;
            stale_epochs = 0;
            valid_model.save(&checkpoint_base)?;
        } else {
            stale_epochs += 1;
            if stale_epochs >= cfg.patience {
                println!("early stopping after {} stale validation epochs", stale_epochs);
                break;
            }
        }
    }

    serde_json::to_writer_pretty(
        fs::File::create(out_dir.join("training_history.json"))?,
        &history,
    )?;

    let inference_device = Device::flex();
    let best_model = Model::load(cfg.arm, &checkpoint_base, &inference_device)?;

    let mut evaluations = serde_json::Map::new();
    for (split, rows) in dataset_splits {
        if split == "train" { continue; }
        let metrics = evaluate_split(&best_model, rows, training_majority, &inference_device)?;
        evaluations.insert(split.clone(), serde_json::to_value(metrics)?);
        println!("eval {split}: exact={:.4} unique={} top_share={:.4}",
            evaluations[split]["free_running_exact_match"].as_f64().unwrap_or(0.0),
            evaluations[split]["unique_predictions"].as_u64().unwrap_or(0),
            evaluations[split]["top_prediction_share"].as_f64().unwrap_or(0.0));
    }
    if let Some(validation_rows) = dataset_splits.get("validation") {
        evaluations.insert(
            "validation_teacher_forced".to_owned(),
            serde_json::to_value(teacher_forced_metrics(&best_model, validation_rows, cfg.batch_size, &inference_device)?)?,
        );
    }
    serde_json::to_writer_pretty(
        fs::File::create(out_dir.join("evaluation.json"))?,
        &serde_json::Value::Object(evaluations),
    )?;

    let manifest = RunManifest {
        project_version: "0.3.0".to_owned(),
        burn_version: "0.22.1".to_owned(),
        backend: "Burn Flex CPU + runtime autodiff".to_owned(),
        recipe: cfg.recipe.number(),
        seed: cfg.seed,
        config: TrainConfigForManifest {
            epochs: cfg.epochs,
            batch_size: cfg.batch_size,
            learning_rate: cfg.learning_rate,
            trace_weight: cfg.trace_weight,
            patience: cfg.patience,
            seed: cfg.seed,
        },
        architecture: match cfg.arm {
            Arm::Slots => "typed fixed-slot AST MLP encoder; prefix-conditioned next-digit MLP decoder; intermediate-node value head",
            Arm::Shared => "one MLP for each operator, applied from the leaves up wherever the operator stands; prefix-conditioned next-digit MLP decoder; one value head shared by all nodes",
        }.to_owned(),
        parameter_count_estimate: best_model.num_params(),
        scored_splits: dataset_splits.keys().filter(|split| *split != "train").cloned().collect(),
        input_encoding: "preorder typed AST; operator one-hot; leaf flag; 20 little-endian decimal positions with 10-way one-hot digits; log magnitude; depth; child role; active mask".to_owned(),
        answer_objective: "masked token cross-entropy over decimal digits plus EOS, with teacher forcing; free-running greedy decode at evaluation".to_owned(),
        intermediate_objective: match cfg.recipe {
            Recipe::One => "masked token cross-entropy over exact values of non-root operation nodes",
            Recipe::Two => "token cross-entropy over the digits of non-root operation nodes, plus the same over the empty positions before them, each averaged on its own",
        }.to_owned(),
        positive_only_training: true,
        checkpoint_policy: format!("lowest validation composite loss; best epoch {best_epoch}; no test/OOD selection"),
        dataset_manifest_sha256: sha256_if_exists(&dataset_dir.join("manifest.json")),
        capability_manifest_sha256: sha256_if_exists(
            &Path::new(env!("CARGO_MANIFEST_DIR")).join("configs/model-capability-manifest.json"),
        ),
        experiment_config_sha256: sha256_if_exists(
            &Path::new(env!("CARGO_MANIFEST_DIR")).join(match (cfg.arm, cfg.recipe) {
                (Arm::Slots, Recipe::One) => "configs/burn-m1b.json",
                (Arm::Slots, Recipe::Two) => "configs/burn-m1b-r2.json",
                (Arm::Shared, _) => "configs/burn-shared-operators.json",
            }),
        ),
        training_majority_answer: training_majority,
    };
    serde_json::to_writer_pretty(fs::File::create(out_dir.join("run_manifest.json"))?, &manifest)?;
    println!("best_epoch={best_epoch} best_validation_loss={best_validation:.6}");
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn default_recipe_is_positive_curriculum_and_uses_intermediate_supervision() {
        let cfg = TrainConfig::default();
        assert!(cfg.trace_weight > 0.0);
        assert!(cfg.epochs >= 5);
        assert!(cfg.batch_size > 0);
        assert_eq!(cfg.recipe, Recipe::Two);
    }

    /// One scored node with the value 42 in slot 1; every other slot is not scored.
    fn example() -> Example {
        let mut trace_targets = vec![PAD_ID; TRACE_TARGETS];
        trace_targets[MAX_DIGITS..2 * MAX_DIGITS].copy_from_slice(&crate::data::fixed_decimal_digits(42).unwrap());
        Example {
            example_id: "a".into(), split: "train".into(), expression: String::new(), root_operator: "PHI".into(),
            expression_depth: 2, template_skeleton: String::new(), template_family: None, operand_group: "a".into(),
            features: vec![0.0; crate::constants::AST_FEATURES], target: 12,
            output_tokens: crate::data::decimal_tokens(12).unwrap(), trace_targets, trace_values: vec![], node_count: 4,
        }
    }

    #[test]
    fn only_the_empty_positions_of_scored_nodes_are_taught() {
        let targets = empty_targets(&[example()]);
        let taught: Vec<usize> = (0..targets.len()).filter(|i| targets[*i] == PAD_ID).collect();
        assert_eq!(taught, (MAX_DIGITS..2 * MAX_DIGITS - 2).collect::<Vec<_>>());
    }

    #[test]
    fn recipe_2_learns_a_node_that_recipe_1_cannot_read_back() {
        for (recipe, readable) in [(Recipe::One, false), (Recipe::Two, true)] {
            let device = Device::flex().autodiff();
            device.seed(7);
            let mut model = Model::init(Arm::Slots, &device);
            let mut optimizer = AdamConfig::new().init();
            for _ in 0..30 {
                let (loss, _, _) = batch_loss(&model, &[example()], &device, 0.25, recipe);
                let gradients = GradientsParams::from_grads(loss.backward(), &model);
                model = optimizer.step(0.001, model, gradients);
            }
            let features = Tensor::<2>::zeros([1, crate::constants::AST_FEATURES], &device);
            let logits = model.predict_intermediate(model.encode(features).nodes);
            let logits = logits.into_data().try_to_vec::<f32>().unwrap();
            assert_eq!(crate::eval::decode_trace(&logits, 1) == Some(42), readable, "{recipe:?}");
        }
    }

    #[test]
    fn recipes_agree_without_intermediate_supervision() {
        let device = Device::flex().autodiff();
        device.seed(7);
        let model = Model::init(Arm::Slots, &device);
        let loss = |weight, recipe| batch_loss(&model, &[example()], &device, weight, recipe).0.into_scalar::<f32>();
        assert_eq!(loss(0.0, Recipe::One), loss(0.0, Recipe::Two));
        assert!(loss(0.25, Recipe::One) < loss(0.25, Recipe::Two));
    }
}
