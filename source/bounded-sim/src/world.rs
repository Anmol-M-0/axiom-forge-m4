//! The world and its exact engine. A table holds a few whole numbers. A step applies one operator to numbers on the
//! table and puts the result beside them. The goal is to get a given number onto the table before the steps run out.
//! The engine computes every result; whoever chooses the steps never does. Anything outside the limits is refused.

/// Every number is from 1 to this.
pub const LARGEST: u32 = 9_999;
pub const START: usize = 3;
pub const STEPS: usize = 3;
/// The most numbers that can be on the table when a step is chosen.
pub const TABLE: usize = START + STEPS - 1;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub enum Op {
    Add,
    Sub,
    Mul,
    Gcd,
    Lcm,
    Phi,
    Tau,
    Sigma,
}
pub const OPS: [Op; 8] = [Op::Add, Op::Sub, Op::Mul, Op::Gcd, Op::Lcm, Op::Phi, Op::Tau, Op::Sigma];

impl Op {
    pub fn unary(self) -> bool {
        matches!(self, Op::Phi | Op::Tau | Op::Sigma)
    }
    /// The exact result, or `None` where there is none in whole numbers above 0.
    fn compute(self, a: u32, b: u32) -> Option<u32> {
        let gcd = |mut a: u32, mut b: u32| {
            while b != 0 {
                (a, b) = (b, a % b);
            }
            a
        };
        let divisors = |n: u32| (1..=n).filter(move |d| n.is_multiple_of(*d));
        match self {
            Op::Add => a.checked_add(b),
            Op::Sub => a.checked_sub(b),
            Op::Mul => a.checked_mul(b),
            Op::Gcd => Some(gcd(a, b)),
            Op::Lcm => (a / gcd(a, b)).checked_mul(b),
            Op::Phi => {
                let (mut n, mut left, mut p) = (a, a, 2);
                while p * p <= left {
                    if left.is_multiple_of(p) {
                        n -= n / p;
                        while left.is_multiple_of(p) {
                            left /= p;
                        }
                    }
                    p += 1;
                }
                Some(if left > 1 { n - n / left } else { n })
            }
            Op::Tau => Some(divisors(a).count() as u32),
            Op::Sigma => Some(divisors(a).sum()),
        }
    }
}

/// One operator applied to the numbers at two places of the table. One-number operators name the same place twice.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct Step {
    pub op: Op,
    pub a: usize,
    pub b: usize,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Refused {
    NoStepsLeft,
    /// No such place, or the places do not suit the operator.
    Malformed,
    /// The result is not a whole number from 1 to `LARGEST`.
    OutOfRange,
    /// The result is on the table already.
    NothingNew,
}

#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct State {
    pub goal: u32,
    /// The numbers on the table, each with the operator that made it.
    pub table: Vec<(u32, Option<Op>)>,
}

impl State {
    pub fn new(numbers: [u32; START], goal: u32) -> Self {
        State { goal, table: numbers.map(|n| (n, None)).to_vec() }
    }
    pub fn steps_left(&self) -> usize {
        START + STEPS - self.table.len()
    }
    pub fn solved(&self) -> bool {
        self.table.iter().any(|(n, _)| *n == self.goal)
    }

    /// The only way to change the world.
    pub fn apply(&self, step: Step) -> Result<State, Refused> {
        if self.steps_left() == 0 {
            return Err(Refused::NoStepsLeft);
        }
        if !well_formed(step, self.table.len()) {
            return Err(Refused::Malformed);
        }
        let result = step.op.compute(self.table[step.a].0, self.table[step.b].0);
        let Some(result) = result.filter(|n| (1..=LARGEST).contains(n)) else { return Err(Refused::OutOfRange) };
        if self.table.iter().any(|(n, _)| *n == result) {
            return Err(Refused::NothingNew);
        }
        let mut next = self.clone();
        next.table.push((result, Some(step.op)));
        Ok(next)
    }

    /// Every well-formed step. Whether the engine will accept one is not known until it is tried.
    pub fn choices(&self) -> Vec<Step> {
        let places = if self.steps_left() == 0 { 0 } else { self.table.len() };
        let mut steps = Vec::new();
        for op in OPS {
            for a in 0..places {
                steps.extend((0..places).map(|b| Step { op, a, b }).filter(|s| well_formed(*s, places)));
            }
        }
        steps
    }
}

fn well_formed(Step { op, a, b }: Step, places: usize) -> bool {
    let order = match op {
        Op::Sub => a != b,
        _ if op.unary() => a == b,
        _ => a <= b, // the order does not matter, so only one is allowed
    };
    order && a < places && b < places
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn results_match_their_definitions() {
        let gcd = |a: u32, b: u32| (1..=a.min(b)).rev().find(|d| a.is_multiple_of(*d) && b.is_multiple_of(*d)).unwrap();
        for a in 1..=130 {
            assert_eq!(Op::Phi.compute(a, a), Some((1..=a).filter(|k| gcd(a, *k) == 1).count() as u32));
            assert_eq!(Op::Tau.compute(a, a), Some((1..=a).filter(|k| a % k == 0).count() as u32));
            assert_eq!(Op::Sigma.compute(a, a), Some((1..=a).filter(|k| a % k == 0).sum()));
            for b in 1..=130 {
                assert_eq!(Op::Gcd.compute(a, b), Some(gcd(a, b)));
                let lcm = (1..).map(|k| a * k).find(|m| m % b == 0);
                assert_eq!(Op::Lcm.compute(a, b), lcm);
                assert_eq!(Op::Sub.compute(a, b), (a >= b).then(|| a - b));
            }
        }
    }

    #[test]
    fn the_engine_refuses_what_is_outside_the_limits() {
        let step = |op, a, b| Step { op, a, b };
        let s = State::new([99, 98, 5], 7);
        assert_eq!(s.apply(step(Op::Sub, 2, 0)), Err(Refused::OutOfRange));
        assert_eq!(s.apply(step(Op::Gcd, 0, 0)), Err(Refused::NothingNew));
        for bad in [step(Op::Add, 0, 3), step(Op::Add, 1, 0), step(Op::Sub, 1, 1), step(Op::Phi, 0, 1)] {
            assert_eq!(s.apply(bad), Err(Refused::Malformed));
            assert!(!s.choices().contains(&bad));
        }
        let s = s.apply(step(Op::Mul, 0, 1)).unwrap(); // 9702
        assert_eq!(s.apply(step(Op::Add, 3, 3)), Err(Refused::OutOfRange));
        assert!(!s.solved());
        let s = s.apply(step(Op::Sub, 0, 1)).unwrap().apply(step(Op::Add, 0, 1)).unwrap(); // 1, then 197
        assert_eq!((s.steps_left(), s.choices().len()), (0, 0));
        assert_eq!(s.apply(step(Op::Add, 0, 2)), Err(Refused::NoStepsLeft));
    }
}
