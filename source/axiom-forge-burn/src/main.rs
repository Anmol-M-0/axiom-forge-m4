mod ast;
mod constants;
mod data;
mod eval;
mod model;
mod shared;
mod train;

use anyhow::{bail, Context, Result};
use burn::prelude::*;
use std::{collections::BTreeMap, env, fs, path::Path};

use crate::{ast::{evaluate, encode_ast_features, AstNode}, data::{load_balanced_diagnostic, load_split_map, validate_dataset}, eval::{evaluate_split, predict_features, teacher_forced_metrics, training_majority_answer}, model::{Arm, Model}, train::{train, Recipe, TrainConfig}};

fn usage() {
    eprintln!(
        "Axiom Forge 0.3.0 (Burn 0.22.1)\n\n\
         Commands:\n\
           axiom-forge validate <dataset-dir>\n\
           axiom-forge train <dataset-dir> <out-dir> [seed] [epochs] [batch-size] [trace-weight]\n\
           axiom-forge evaluate <dataset-dir> <checkpoint-base-path> <out-dir>\n\
           axiom-forge predict <checkpoint-base-path> '[\"PHI\",[\"GCD\",12,18]]'\n\n\
         Options, anywhere after the command:\n\
           --arm slots|shared   the encoder: weights for each tree position (default), or for each operator\n\
           --recipe 1|2         train: 2 (default) also teaches the empty positions of intermediate values; 1 is the first frozen M1b\n\
           --validation-only    train: leave the test and OOD splits unscored, for smoke tests and tuning\n\n\
         The first Burn recipe uses Flex CPU for reproducibility."
    );
}

fn print_json(value: &serde_json::Value) -> Result<()> {
    println!("{}", serde_json::to_string_pretty(value)?);
    Ok(())
}

fn add_balanced_split(dataset_dir: &Path, splits: &mut BTreeMap<String, Vec<data::Example>>) -> Result<()> {
    let balanced = load_balanced_diagnostic(dataset_dir)?;
    if !balanced.is_empty() {
        splits.insert("ood_composition_balanced_diagnostic".to_owned(), balanced);
    }
    Ok(())
}

fn run_train(args: &[String], arm: Arm, recipe: Recipe, validation_only: bool) -> Result<()> {
    if args.len() < 4 { bail!("train requires <dataset-dir> <out-dir>"); }
    let dataset_dir = Path::new(&args[2]);
    let out_dir = Path::new(&args[3]);
    let mut cfg = TrainConfig { arm, recipe, ..TrainConfig::default() };
    if let Some(value) = args.get(4) { cfg.seed = value.parse().context("invalid seed")?; }
    if let Some(value) = args.get(5) { cfg.epochs = value.parse().context("invalid epochs")?; }
    if let Some(value) = args.get(6) { cfg.batch_size = value.parse().context("invalid batch size")?; }
    if let Some(value) = args.get(7) { cfg.trace_weight = value.parse().context("invalid trace weight")?; }

    let mut splits = load_split_map(dataset_dir)?;
    if validation_only {
        splits.retain(|name, _| name == "train" || name == "validation");
    } else {
        add_balanced_split(dataset_dir, &mut splits)?;
    }
    let train_rows = splits.get("train").context("train split missing")?;
    let validation_rows = splits.get("validation").context("validation split missing")?;
    let validation_report = validate_dataset(dataset_dir)?;
    fs::create_dir_all(out_dir)?;
    fs::write(out_dir.join("input_validation.json"), serde_json::to_vec_pretty(&validation_report)?)?;
    println!("dataset validation: PASS; rows={}", validation_report["records"]);
    train(train_rows, validation_rows, &splits, dataset_dir, out_dir, cfg)
}

fn run_evaluate(args: &[String], arm: Arm) -> Result<()> {
    if args.len() < 5 { bail!("evaluate requires <dataset-dir> <checkpoint-base-path> <out-dir>"); }
    let dataset_dir = Path::new(&args[2]);
    let checkpoint = Path::new(&args[3]);
    let out_dir = Path::new(&args[4]);
    fs::create_dir_all(out_dir)?;
    let device = Device::flex();
    let model = Model::load(arm, checkpoint, &device)?;
    let mut splits = load_split_map(dataset_dir)?;
    add_balanced_split(dataset_dir, &mut splits)?;
    let training_majority = training_majority_answer(splits.get("train").context("train split missing")?)?;
    let mut results = serde_json::Map::new();
    for (name, rows) in &splits {
        if name == "train" { continue; }
        results.insert(name.clone(), serde_json::to_value(evaluate_split(&model, rows, training_majority, &device)?)?);
    }
    if let Some(rows) = splits.get("validation") {
        results.insert("validation_teacher_forced".to_owned(), serde_json::to_value(teacher_forced_metrics(&model, rows, 64, &device)?)?);
    }
    let report = serde_json::Value::Object(results);
    fs::write(out_dir.join("evaluation.json"), serde_json::to_vec_pretty(&report)?)?;
    print_json(&report)
}

fn run_predict(args: &[String], arm: Arm) -> Result<()> {
    if args.len() < 4 { bail!("predict requires <checkpoint-base-path> <ast-json>"); }
    let checkpoint = Path::new(&args[2]);
    let ast_json: serde_json::Value = serde_json::from_str(&args[3]).context("parsing AST JSON")?;
    let ast = AstNode::from_json(&ast_json)?;
    // Only the feature-only encoder reaches the neural network. The oracle is
    // executed separately and only used after generation for deterministic checking.
    let features = encode_ast_features(&ast)?;
    let exact = evaluate(&ast)?;
    let device = Device::flex();
    let model = Model::load(arm, checkpoint, &device)?;
    let prediction = predict_features(&model, &features, &device)?;
    let predicted = prediction["predicted_integer"].as_u64();
    let report = serde_json::json!({
        "expression": ast.render(),
        "model": prediction,
        "oracle_answer": exact,
        "oracle_match": predicted == Some(exact),
        "verification": "independent exact Rust number-theory oracle comparison; not a formal proof certificate"
    });
    print_json(&report)
}

fn main() -> Result<()> {
    let mut args: Vec<String> = env::args().collect();
    let mut arm = Arm::Slots;
    if let Some(at) = args.iter().position(|arg| arg == "--arm") {
        arm = match args.get(at + 1).map(String::as_str) {
            Some("slots") => Arm::Slots,
            Some("shared") => Arm::Shared,
            _ => bail!("--arm takes slots or shared"),
        };
        args.drain(at..at + 2);
    }
    let mut recipe = None;
    if let Some(at) = args.iter().position(|arg| arg == "--recipe") {
        recipe = match args.get(at + 1).map(String::as_str) {
            Some("1") => Some(Recipe::One),
            Some("2") => Some(Recipe::Two),
            _ => bail!("--recipe takes 1 or 2"),
        };
        args.drain(at..at + 2);
    }
    let all = args.len();
    args.retain(|arg| arg != "--validation-only");
    let validation_only = args.len() < all;
    if let Some(unknown) = args.iter().find(|arg| arg.starts_with("--") && *arg != "--help") {
        bail!("unknown option: {unknown}"); // a misspelled --validation-only must not open the sealed splits
    }
    if args.len() < 2 { usage(); return Ok(()); }
    match args[1].as_str() {
        "validate" => {
            if args.len() < 3 { bail!("validate requires <dataset-dir>"); }
            let report = validate_dataset(Path::new(&args[2]))?;
            print_json(&report)
        }
        "train" => run_train(&args, arm, recipe.unwrap_or(Recipe::Two), validation_only),
        _ if recipe.is_some() => bail!("--recipe goes with train"),
        _ if validation_only => bail!("--validation-only goes with train"),
        "evaluate" => run_evaluate(&args, arm),
        "predict" => run_predict(&args, arm),
        "help" | "--help" | "-h" => { usage(); Ok(()) }
        command => { usage(); bail!("unknown command: {command}"); }
    }
}
