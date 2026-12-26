mod net;
mod search;
mod tasks;
mod world;

use anyhow::{Context, Result, bail};
use net::{Net, Training, train};
use search::{Calls, Order, one_attempt, random_attempts, search};
use serde_json::{Value, json};
use std::collections::HashSet;
use tasks::{Kind, Task, make};
use world::State;

const HELP: &str = "bounded-sim: a network chooses each step, an exact engine carries it out and checks it

  bounded-sim tune SEED [TASKS] [EPOCHS]        trains and scores on practised combinations only
  bounded-sim final OUT.json SEED...            trains once per seed, then scores the held-out combinations too
  bounded-sim plain CALLS                       the ways without a network on the held-out ones, with many more calls";

const BUDGETS: [usize; 6] = [3, 10, 30, 100, 300, 1000];
const TRAINING: usize = 60_000;
const EPOCHS: usize = 12;
const SCORED: usize = 1_000;

struct Tasks {
    training: Vec<Task>,
    validation: Vec<Task>,
    /// Practised combinations with numbers and goals that training did not see.
    practised: Vec<Task>,
    held_out: Vec<Task>,
}

/// The tasks do not depend on the training seed, so all networks are trained and scored on the same ones.
fn tasks(training: usize, held_out: bool) -> Tasks {
    let mut taken = HashSet::new();
    let held_out = if held_out { make(Kind::HeldOut, SCORED, 4, &mut taken) } else { Vec::new() };
    let practised = make(Kind::Practised, SCORED, 3, &mut taken);
    let validation = make(Kind::Practised, SCORED, 2, &mut taken);
    Tasks { training: make(Kind::Practised, training, 1, &mut taken), validation, practised, held_out }
}

/// The share of tasks solved within each number of calls, and how long all tasks took together.
fn timed(most: usize, way: impl FnOnce() -> Result<Calls>) -> Result<Value> {
    let clock = std::time::Instant::now();
    let calls = way()?;
    let seconds = clock.elapsed().as_secs_f64();
    let share = |most: usize| calls.iter().flatten().filter(|c| **c <= most).count() as f64 / calls.len() as f64;
    let shares: serde_json::Map<_, _> = BUDGETS
        .iter()
        .chain(&[3_000, 10_000, 30_000, 100_000])
        .filter(|b| **b <= most)
        .map(|b| (b.to_string(), json!(share(*b))))
        .collect();
    Ok(json!({ "solved within calls": shares, "seconds for all tasks": seconds }))
}

fn share(solved: &[bool]) -> Value {
    json!(solved.iter().filter(|s| **s).count() as f64 / solved.len() as f64)
}

fn starts(tasks: &[Task], length: Option<usize>) -> Vec<State> {
    tasks.iter().filter(|t| length.is_none_or(|l| t.steps.len() == l)).map(|t| t.start.clone()).collect()
}

fn baselines(tasks: &[State]) -> Result<Value> {
    let most = BUDGETS[BUDGETS.len() - 1];
    Ok(json!({
        "random, one attempt": share(&one_attempt(tasks, None, 7)?),
        "random attempts": timed(most, || Ok(random_attempts(tasks, most, 7)))?,
        "shortest first": timed(most, || search(tasks, Order::ShortestFirst, most, 7))?,
        "closest first": timed(most, || search(tasks, Order::Closest, most, 7))?,
    }))
}

fn network(tasks: &[State], net: &Net) -> Result<Value> {
    let most = BUDGETS[BUDGETS.len() - 1];
    Ok(json!({
        "network, one attempt": share(&one_attempt(tasks, Some(net), 7)?),
        "network first": timed(most, || search(tasks, Order::Network(net), most, 7))?,
    }))
}

fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    let how = |seed, epochs| Training { epochs, batch: 128, rate: 0.001, seed };
    match args[..] {
        ["tune", seed, ref more @ ..] => {
            let number =
                |i: usize, usual| more.get(i).map_or(Ok(usual), |s: &&str| s.parse().context("a whole number"));
            let t = tasks(number(0, TRAINING)?, false);
            let net = train(&t.training, &t.validation, &how(seed.parse()?, number(1, EPOCHS)?))?;
            let states = starts(&t.validation, None);
            println!("{:#}\n{:#}", baselines(&states)?, network(&states, &net)?);
        }
        ["final", out, ref seeds @ ..] if !seeds.is_empty() => {
            let clock = std::time::Instant::now();
            let t = tasks(TRAINING, true);
            println!("tasks made in {:.0?}", clock.elapsed());
            let sets = [("practised combinations, new numbers", &t.practised), ("held-out combinations", &t.held_out)];
            let mut nets = Vec::new();
            for seed in seeds {
                println!("seed {seed}");
                nets.push((*seed, train(&t.training, &t.validation, &how(seed.parse()?, EPOCHS))?));
            }
            let mut report = serde_json::Map::new();
            for (name, set) in sets {
                for length in [None, Some(2), Some(3)] {
                    let states = starts(set, length);
                    let title = length.map_or(name.to_owned(), |l| format!("{name}, {l} steps"));
                    let mut part = json!({ "tasks": states.len(), "without a network": baselines(&states)? });
                    for (seed, net) in &nets {
                        part[format!("seed {seed}")] = network(&states, net)?;
                    }
                    println!("{title}: {part:#}");
                    report.insert(title, part);
                }
            }
            std::fs::write(out, format!("{:#}\n", Value::from(report)))?;
        }
        ["plain", calls] => {
            let calls = calls.parse()?;
            let states = starts(&tasks(0, true).held_out, None);
            println!("random attempts {:#}", timed(calls, || Ok(random_attempts(&states, calls, 7)))?);
            println!("closest first {:#}", timed(calls, || search(&states, Order::Closest, calls, 7))?);
            println!("shortest first {:#}", timed(calls, || search(&states, Order::ShortestFirst, calls, 7))?);
        }
        _ => bail!("{HELP}"),
    }
    Ok(())
}
