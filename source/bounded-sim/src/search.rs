//! Ways to choose steps. All of them reach the world only through `State::apply`, and every call counts, also one that
//! is refused.

use crate::net::Net;
use crate::world::{State, Step};
use anyhow::Result;
use rand::{Rng, SeedableRng, rngs::StdRng, seq::SliceRandom};
use std::cmp::Ordering;
use std::collections::{BinaryHeap, HashSet};

/// The calls it took to solve each task, or `None` if it was not solved within `most`.
pub type Calls = Vec<Option<usize>>;

/// One attempt from start to finish, without going back. A refused step is struck off and another chosen.
/// With a network the most likely step is taken, without one any step.
pub fn one_attempt(tasks: &[State], net: Option<&Net>, seed: u64) -> Result<Vec<bool>> {
    let mut rng = StdRng::seed_from_u64(seed);
    let mut states: Vec<State> = tasks.to_vec();
    while states.iter().any(|s| !s.solved() && s.steps_left() > 0) {
        let open: Vec<usize> =
            (0..states.len()).filter(|i| !states[*i].solved() && states[*i].steps_left() > 0).collect();
        let mut choices = scores(&open.iter().map(|i| &states[*i]).collect::<Vec<_>>(), net, &mut rng)?;
        for (i, choices) in open.into_iter().zip(&mut choices) {
            choices.sort_by(|x, y| y.1.total_cmp(&x.1));
            // Adding 1 number to another always gives something new or too large, so in this world a step always exists.
            let next = choices.iter().find_map(|(step, _)| states[i].apply(*step).ok());
            states[i] = next.ok_or_else(|| anyhow::anyhow!("no step is possible"))?;
        }
    }
    Ok(states.iter().map(State::solved).collect())
}

fn scores(states: &[&State], net: Option<&Net>, rng: &mut StdRng) -> Result<Vec<Vec<(Step, f32)>>> {
    match net {
        Some(net) => net.choose(states),
        None => Ok(states.iter().map(|s| s.choices().into_iter().map(|c| (c, rng.random())).collect()).collect()),
    }
}

/// Random attempts, one after another, until the calls run out.
pub fn random_attempts(tasks: &[State], most: usize, seed: u64) -> Calls {
    let mut rng = StdRng::seed_from_u64(seed);
    let solve = |start: &State| {
        let (mut state, mut choices) = (start.clone(), start.choices());
        choices.shuffle(&mut rng);
        for call in 1..=most {
            let Some(step) = choices.pop() else { unreachable!("a step always exists") };
            if let Ok(next) = state.apply(step) {
                if next.solved() {
                    return Some(call);
                }
                state = if next.steps_left() > 0 { next } else { start.clone() };
                choices = state.choices();
                choices.shuffle(&mut rng);
            }
        }
        None
    };
    tasks.iter().map(solve).collect()
}

/// What to try next in a search that can go back.
#[derive(Clone, Copy)]
pub enum Order<'a> {
    /// All ways of one step, then all of two, then of three; within these in random order.
    ShortestFirst,
    /// Go on from the state whose newest number is closest to the goal in size.
    Closest,
    /// The way that the network finds most likely.
    Network(&'a Net),
}

struct Try {
    score: f32,
    /// Decides between equal scores.
    lot: u32,
    state: usize,
    step: Step,
}
impl Ord for Try {
    fn cmp(&self, o: &Self) -> Ordering {
        self.score.total_cmp(&o.score).then(self.lot.cmp(&o.lot))
    }
}
impl PartialOrd for Try {
    fn partial_cmp(&self, o: &Self) -> Option<Ordering> {
        Some(self.cmp(o))
    }
}
impl PartialEq for Try {
    fn eq(&self, o: &Self) -> bool {
        self.cmp(o) == Ordering::Equal
    }
}
impl Eq for Try {}

#[derive(Default)]
struct Search {
    states: Vec<(State, f32)>,
    seen: HashSet<Vec<u32>>,
    open: BinaryHeap<Try>,
    calls: usize,
    solved: Option<usize>,
    done: bool,
}

impl Search {
    /// Tries steps until there is a new state to go on from. `false` when the search is over.
    fn go_on(&mut self, most: usize) -> bool {
        while !self.done {
            let Some(next) = self.open.pop().filter(|_| self.calls < most) else { break };
            self.calls += 1;
            let Ok(state) = self.states[next.state].0.apply(next.step) else { continue };
            if state.solved() {
                self.solved = Some(self.calls);
                break;
            }
            let mut numbers: Vec<u32> = state.table.iter().map(|(n, _)| *n).collect();
            numbers.sort_unstable();
            if state.steps_left() > 0 && self.seen.insert(numbers) {
                self.states.push((state, next.score));
                return true;
            }
        }
        self.done = true;
        false
    }
}

pub fn search(tasks: &[State], order: Order<'_>, most: usize, seed: u64) -> Result<Calls> {
    let mut rng = StdRng::seed_from_u64(seed);
    let mut all: Vec<Search> =
        tasks.iter().map(|s| Search { states: vec![(s.clone(), 0.0)], ..Search::default() }).collect();
    loop {
        // The newest state of every search that is still going needs scores for its steps.
        let open: Vec<usize> = (0..all.len()).filter(|i| !all[*i].done).collect();
        if open.is_empty() {
            return Ok(all.into_iter().map(|s| s.solved).collect());
        }
        let newest: Vec<&State> = open.iter().map(|i| &all[*i].states[all[*i].states.len() - 1].0).collect();
        let net = if let Order::Network(net) = order { Some(net) } else { None };
        let scored = scores(&newest, net, &mut rng)?;
        for (i, scored) in open.into_iter().zip(scored) {
            let search = &mut all[i];
            let at = search.states.len() - 1;
            let (state, before) = &search.states[at];
            for (step, chance) in scored {
                let score = match order {
                    Order::ShortestFirst => -(state.table.len() as f32),
                    Order::Closest => {
                        let newest = state.table[state.table.len() - 1].0 as f32;
                        -(newest.ln() - (state.goal as f32).ln()).abs()
                    }
                    Order::Network(_) => before + chance,
                };
                search.open.push(Try { score, lot: rng.random(), state: at, step });
            }
            search.go_on(most);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::tasks::{Kind, make};

    #[test]
    fn enough_calls_solve_everything_and_fewer_never_solve_more() {
        let tasks: Vec<State> =
            make(Kind::Practised, 12, 5, &mut HashSet::new()).into_iter().map(|t| t.start).collect();
        for order in [Order::ShortestFirst, Order::Closest] {
            let calls = search(&tasks, order, 1_000_000, 1).unwrap();
            assert!(calls.iter().all(Option::is_some), "{calls:?}");
            let fewer = search(&tasks, order, 100, 1).unwrap();
            assert!(fewer.iter().flatten().all(|c| *c <= 100));
        }
        let random = random_attempts(&tasks, 200, 1);
        assert!(random.iter().flatten().all(|c| (2..=200).contains(c)));
    }

    #[test]
    fn the_network_only_proposes_steps_that_are_well_formed() {
        let device = burn::prelude::Device::flex();
        let net = Net::init(&device);
        let tasks: Vec<State> = make(Kind::Practised, 4, 6, &mut HashSet::new()).into_iter().map(|t| t.start).collect();
        for (state, choices) in tasks.iter().zip(net.choose(&tasks.iter().collect::<Vec<_>>()).unwrap()) {
            assert_eq!(choices.iter().map(|c| c.0).collect::<Vec<_>>(), state.choices());
            let sum: f32 = choices.iter().map(|c| c.1.exp()).sum();
            assert!((sum - 1.0).abs() < 1e-3, "{sum}");
        }
        assert_eq!(one_attempt(&tasks, Some(&net), 1).unwrap().len(), 4);
        assert_eq!(search(&tasks, Order::Network(&net), 20, 1).unwrap().len(), 4);
    }
}
