//! The network. It sees the table and the goal and gives every possible step a score. It never sees a result before
//! the engine has computed it.

use crate::tasks::Task;
use crate::world::{LARGEST, OPS, START, STEPS, State, Step, TABLE};
use anyhow::Result;
use burn::{
    nn::{Linear, LinearConfig, Relu},
    optim::{AdamConfig, GradientsParams},
    prelude::*,
    tensor::{TensorData, activation::log_softmax},
};
use rand::{SeedableRng, rngs::StdRng, seq::SliceRandom};

const NUMBER: usize = 96;
const HIDDEN: usize = 256;
const MODULI: [u32; 4] = [4, 3, 5, 7];
/// Four digits, remainders, size.
const FEATURES: usize = 4 * 10 + 19 + 1;
const PAIRS: usize = TABLE * TABLE;
const SCORES: usize = PAIRS * OPS.len();

/// How a number looks to the network.
fn features(n: u32, out: &mut Vec<f32>) {
    let from = out.len();
    out.resize(from + FEATURES, 0.0);
    let out = &mut out[from..];
    for place in 0..4 {
        out[place * 10 + (n / 10u32.pow(place as u32) % 10) as usize] = 1.0;
    }
    let mut at = 40;
    for m in MODULI {
        out[at + (n % m) as usize] = 1.0;
        at += m as usize;
    }
    out[at] = (n as f32).ln() / (LARGEST as f32).ln();
}

#[derive(Module, Debug)]
pub struct Net {
    /// The same for every number on the table, whatever its place.
    number: Linear,
    goal: Linear,
    /// Two numbers, the goal, the whole table and the steps left; one score for each operator.
    pair_1: Linear,
    pair_2: Linear,
    scores: Linear,
    relu: Relu,
}

impl Net {
    pub fn init(device: &Device) -> Self {
        Net {
            number: LinearConfig::new(FEATURES, NUMBER).init(device),
            goal: LinearConfig::new(FEATURES, NUMBER).init(device),
            pair_1: LinearConfig::new(4 * NUMBER + STEPS, HIDDEN).init(device),
            pair_2: LinearConfig::new(HIDDEN, HIDDEN).init(device),
            scores: LinearConfig::new(HIDDEN, OPS.len()).init(device),
            relu: Relu::new(),
        }
    }

    /// The log of the chance of each step; steps that are not well formed get none.
    fn forward(&self, states: &[&State], device: &Device) -> Tensor<2> {
        let n = states.len();
        let (mut numbers, mut goals, mut left) = (Vec::new(), Vec::new(), Vec::new());
        let mut mask = vec![-1e9f32; n * SCORES];
        // Only pairs of numbers that are there are scored: which state, which two numbers. Row 0 stands for the others.
        let (mut whose, mut first, mut second) = (Vec::new(), Vec::new(), Vec::new());
        let mut pair_at = vec![0i32; n * PAIRS];
        let mut all = vec![0.0f32; n * TABLE];
        for (row, state) in states.iter().enumerate() {
            let places = if state.steps_left() == 0 { 0 } else { state.table.len() };
            for (place, (number, _)) in state.table.iter().take(TABLE).enumerate() {
                features(*number, &mut numbers);
                all[row * TABLE + place] = 1.0;
            }
            numbers.resize((row + 1) * TABLE * FEATURES, 0.0);
            for (a, b) in (0..places).flat_map(|a| (0..places).map(move |b| (a, b))) {
                whose.push(row as i32);
                first.push((row * TABLE + a) as i32);
                second.push((row * TABLE + b) as i32);
                pair_at[row * PAIRS + a * TABLE + b] = whose.len() as i32;
            }
            features(state.goal, &mut goals);
            left.extend((1..=STEPS).map(|s| if s == state.steps_left() { 1.0f32 } else { 0.0 }));
            for step in state.choices() {
                mask[row * SCORES + index(step)] = 0.0;
            }
        }
        let tensor = |data: Vec<f32>, shape: [usize; 2]| Tensor::<2>::from_data(TensorData::new(data, shape), device);
        let rows = |from: &Tensor<2>, rows: Vec<i32>| {
            let shape = [rows.len()];
            from.clone().select(0, Tensor::<1, Int>::from_data(TensorData::new(rows, shape), device))
        };
        let table = self.relu.forward(self.number.forward(tensor(numbers, [n * TABLE, FEATURES])));
        let table = table * tensor(all, [n * TABLE, 1]);
        let goal = self.relu.forward(self.goal.forward(tensor(goals, [n, FEATURES])));
        let sum = table.clone().reshape([n, TABLE, NUMBER]).sum_dim(1).reshape([n, NUMBER]);
        let state = Tensor::cat(vec![goal, sum, tensor(left, [n, STEPS])], 1);
        let x = Tensor::cat(vec![rows(&table, first), rows(&table, second), rows(&state, whose)], 1);
        let x = self.relu.forward(self.pair_1.forward(x));
        let x = self.scores.forward(self.relu.forward(self.pair_2.forward(x)));
        let x = rows(&Tensor::cat(vec![Tensor::zeros([1, OPS.len()], device), x], 0), pair_at);
        log_softmax(x.reshape([n, SCORES]) + tensor(mask, [n, SCORES]), 1)
    }

    /// For each state its steps, each with the log of its chance.
    pub fn choose(&self, states: &[&State]) -> Result<Vec<Vec<(Step, f32)>>> {
        let mut all = Vec::with_capacity(states.len());
        for part in states.chunks(256) {
            let scores = self.forward(part, &Device::flex()).into_data().try_to_vec::<f32>()?;
            for (state, scores) in part.iter().zip(scores.chunks(SCORES)) {
                all.push(state.choices().into_iter().map(|step| (step, scores[index(step)])).collect());
            }
        }
        Ok(all)
    }
}

fn index(step: Step) -> usize {
    (step.a * TABLE + step.b) * OPS.len() + step.op as usize
}

/// Every state on the way to the goal, with the step that was taken.
fn lessons(tasks: &[Task]) -> Vec<(State, usize)> {
    let mut out = Vec::new();
    for task in tasks {
        let mut state = task.start.clone();
        for step in &task.steps {
            out.push((state.clone(), index(*step)));
            state = state.apply(*step).expect("a task can be carried out");
        }
        debug_assert!(state.table.len() <= START + STEPS);
    }
    out
}

pub struct Training {
    pub epochs: usize,
    pub batch: usize,
    pub rate: f64,
    pub seed: u64,
}

/// Learns from worked tasks. Keeps the epoch with the lowest loss on the validation tasks, which are practised ones too.
pub fn train(tasks: &[Task], validation: &[Task], how: &Training) -> Result<Net> {
    let device = Device::flex().autodiff();
    device.seed(how.seed);
    let mut rng = StdRng::seed_from_u64(how.seed);
    let (mut lessons_, checks) = (lessons(tasks), lessons(validation));
    let mut net = Net::init(&device);
    let mut adam = AdamConfig::new().init();
    let loss = |net: &Net, batch: &[(State, usize)], device: &Device| {
        let states: Vec<&State> = batch.iter().map(|(s, _)| s).collect();
        let taken: Vec<i32> = batch.iter().map(|(_, i)| *i as i32).collect();
        let taken = Tensor::<2, Int>::from_data(TensorData::new(taken, [batch.len(), 1]), device);
        net.forward(&states, device).gather(1, taken).mean().neg()
    };
    let batches = lessons_.len().div_ceil(how.batch) * how.epochs;
    let (mut best, mut kept, mut done) = (f64::INFINITY, None, 0usize);
    for epoch in 1..=how.epochs {
        let clock = std::time::Instant::now();
        lessons_.shuffle(&mut rng);
        let mut total = 0.0;
        for batch in lessons_.chunks(how.batch) {
            let cost = loss(&net, batch, &device);
            total += f64::from(cost.clone().into_scalar::<f32>()) * batch.len() as f64;
            let gradients = GradientsParams::from_grads(cost.backward(), &net);
            let rate = how.rate * (1.0 - done as f64 / batches as f64);
            net = adam.step(rate, net, gradients);
            done += 1;
        }
        let trained = net.valid();
        let mut check = 0.0;
        for batch in checks.chunks(256) {
            check += f64::from(loss(&trained, batch, &Device::flex()).into_scalar::<f32>()) * batch.len() as f64;
        }
        let (total, check) = (total / lessons_.len() as f64, check / checks.len() as f64);
        println!("  epoch {epoch:2}: training {total:.4}, validation {check:.4}, {:.0?}", clock.elapsed());
        if check < best {
            (best, kept) = (check, Some(trained));
        }
    }
    kept.ok_or_else(|| anyhow::anyhow!("nothing was learned"))
}
