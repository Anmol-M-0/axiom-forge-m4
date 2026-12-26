//! Tasks, and the split between the combinations of operators that are practised and those that are held out.

use crate::world::{LARGEST, OPS, Op, START, STEPS, State, Step};
use rand::{Rng, SeedableRng, rngs::StdRng, seq::IndexedRandom};
use std::collections::HashSet;

/// Is `second` working on a result of `first` held out? 16 of the 64 combinations are: each operator loses two of
/// the eight operators it can feed and two of the eight that can feed it, so all are practised on both sides.
pub fn held_out(first: Op, second: Op) -> bool {
    let gap = (second as usize + OPS.len() - first as usize) % OPS.len();
    gap == 3 || gap == 6
}

/// Does this step use a held-out combination?
pub fn uses_held_out(state: &State, step: Step) -> bool {
    [step.a, step.b].iter().any(|i| state.table[*i].1.is_some_and(|first| held_out(first, step.op)))
}

#[derive(Debug, Clone)]
pub struct Task {
    pub start: State,
    /// The steps that made the goal. No shorter way exists.
    pub steps: Vec<Step>,
}

/// Is there a way to the goal in at most `steps` steps, using held-out combinations only if `all`?
pub fn solvable(state: &State, steps: usize, all: bool) -> bool {
    state.solved()
        || steps > 0
            && state.choices().into_iter().any(|step| {
                (all || !uses_held_out(state, step))
                    && state.apply(step).is_ok_and(|next| solvable(&next, steps - 1, all))
            })
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    /// Made without a held-out combination. The only kind used for training.
    Practised,
    /// Cannot be solved within the limits without a held-out combination.
    HeldOut,
}

/// One random task of `length` steps, each of which feeds a later one or the goal; `None` when the draw is no good.
fn draw(rng: &mut StdRng, kind: Kind, length: usize) -> Option<Task> {
    let mut numbers = [0; START];
    numbers.fill_with(|| rng.random_range(2..=99));
    if numbers.iter().collect::<HashSet<_>>().len() < START {
        return None;
    }
    let start = State::new(numbers, LARGEST + 1); // a goal that is never met, while the task is being made
    let (mut state, mut steps, mut used) = (start.clone(), Vec::new(), HashSet::new());
    let mut any_held_out = false;
    for _ in 0..length {
        // The operator first, so that those with fewer choices of numbers are as common.
        let op = *OPS.choose(rng)?;
        let choices: Vec<Step> = state.choices().into_iter().filter(|s| s.op == op).collect();
        let step = *choices.choose(rng)?;
        any_held_out |= uses_held_out(&state, step);
        state = state.apply(step).ok()?;
        used.extend([step.a, step.b]);
        steps.push(step);
    }
    let idle = (START..START + length - 1).any(|i| !used.contains(&i));
    if idle || any_held_out != (kind == Kind::HeldOut) {
        return None;
    }
    let start = State { goal: state.table.last()?.0, ..start };
    let fine = !solvable(&start, length - 1, true) && (kind == Kind::Practised || !solvable(&start, STEPS, false));
    fine.then_some(Task { start, steps })
}

/// `count` different tasks, half with two steps and half with three. None has a start that is in `taken`.
pub fn make(kind: Kind, count: usize, seed: u64, taken: &mut HashSet<State>) -> Vec<Task> {
    let mut rng = StdRng::seed_from_u64(seed);
    let mut tasks = Vec::with_capacity(count);
    while tasks.len() < count {
        let length = 2 + tasks.len() % 2;
        if let Some(task) = draw(&mut rng, kind, length) {
            let mut key = task.start.clone();
            key.table.sort();
            if taken.insert(key) {
                tasks.push(task);
            }
        }
    }
    tasks
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_split_keeps_every_operator_in_practice() {
        for op in OPS {
            assert_eq!(OPS.iter().filter(|o| held_out(op, **o)).count(), 2);
            assert_eq!(OPS.iter().filter(|o| held_out(**o, op)).count(), 2);
        }
    }

    #[test]
    fn tasks_are_what_they_claim_to_be() {
        let mut taken = HashSet::new();
        let practised = make(Kind::Practised, 60, 1, &mut taken);
        let new = make(Kind::HeldOut, 30, 2, &mut taken);
        assert_eq!(taken.len(), 90);
        for (task, kind) in practised.iter().map(|t| (t, false)).chain(new.iter().map(|t| (t, true))) {
            let (mut state, mut any) = (task.start.clone(), false);
            for step in &task.steps {
                assert!(!state.solved());
                any |= uses_held_out(&state, *step);
                state = state.apply(*step).unwrap();
            }
            assert!(state.solved());
            assert_eq!(any, kind);
            assert!(!solvable(&task.start, task.steps.len() - 1, true), "a shorter way exists");
            assert_eq!(solvable(&task.start, STEPS, false), !kind);
        }
    }
}
