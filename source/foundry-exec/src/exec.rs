//! Carries out a checked program on a checked input. Section 3 of the language.

use crate::program::{Expr, Program, Test};
use crate::value::{Plain, Value, fold, in_ms};
use crate::{
    Decision, Outcome, Stop,
    input::{Choice, Input, on_list},
    num::Frac,
};
use std::cmp::{Ordering, Reverse};
use std::collections::{BinaryHeap, HashMap, HashSet};
use std::rc::Rc;

fn wrong<T>(why: impl Into<String>) -> Result<T, Stop> {
    Err(Stop::new(Outcome::TypeError, why))
}

/// "No path" stands for "unknown" until every part has been looked at; any other error comes first.
fn soft<T>(r: Result<T, Stop>) -> Result<Option<T>, Stop> {
    match r {
        Ok(v) => Ok(Some(v)),
        Err(s) if s.kind == Outcome::NoPath => Ok(None),
        Err(s) => Err(s),
    }
}
fn no_path() -> Stop {
    Stop::new(Outcome::NoPath, "no route")
}

/// Two numbers in the same unit, times in ms.
fn same(x: &Plain, y: &Plain) -> Result<(Plain, Plain), Stop> {
    let (a, b) = (x.base()?, y.base()?);
    if a.unit != b.unit {
        let name = |u: &Option<Rc<str>>| u.as_deref().unwrap_or("no unit").to_owned();
        return wrong(format!("{} against {}", name(&a.unit), name(&b.unit)));
    }
    Ok((a, b))
}

struct Run<'a> {
    input: &'a Input,
    left: u32,
    reach: HashMap<usize, HashSet<usize>>,
    cost: HashMap<usize, HashMap<usize, Frac>>,
}

impl Run<'_> {
    fn tick(&mut self) -> Result<(), Stop> {
        match self.left.checked_sub(1) {
            Some(left) => self.left = left,
            None => return Err(Stop::new(Outcome::OverBudget, "more than the allowed steps")),
        }
        Ok(())
    }

    /// Is there a route? Charged once per goal: one step for every node with a route to it and every link into those.
    fn reaches(&mut self, from: usize, goal: usize) -> Result<bool, Stop> {
        if !self.reach.contains_key(&goal) {
            let (mut found, mut queue) = (HashSet::from([goal]), vec![goal]);
            while let Some(node) = queue.pop() {
                self.tick()?;
                for &(before, _) in &self.input.into[node] {
                    self.tick()?;
                    if found.insert(before) {
                        queue.push(before);
                    }
                }
            }
            self.reach.insert(goal, found);
        }
        Ok(self.reach[&goal].contains(&from))
    }

    /// The cheapest route. Any sum towards the goal that does not fit is an error, wherever it arises.
    fn cheapest(&mut self, from: usize, goal: usize) -> Result<Option<Frac>, Stop> {
        if !self.reaches(from, goal)? {
            return Ok(None);
        }
        if !self.cost.contains_key(&goal) {
            let (mut done, mut heap) = (HashMap::new(), BinaryHeap::from([Reverse((Frac::ZERO, goal))]));
            while let Some(Reverse((cost, node))) = heap.pop() {
                if done.contains_key(&node) {
                    continue;
                }
                done.insert(node, cost);
                for &(before, link) in &self.input.into[node] {
                    heap.push(Reverse((cost.add(link)?, before)));
                }
            }
            self.cost.insert(goal, done);
        }
        Ok(self.cost[&goal].get(&from).copied())
    }

    fn two(&mut self, e: &[Expr; 2], o: Option<&Choice>) -> Result<(Value, Value), Stop> {
        let a = soft(self.expr(&e[0], o))?;
        let b = soft(self.expr(&e[1], o))?;
        a.zip(b).ok_or_else(no_path)
    }
    fn two_plain(&mut self, e: &[Expr; 2], o: Option<&Choice>) -> Result<(Plain, Plain), Stop> {
        let (a, b) = self.two(e, o)?;
        Ok((a.plain()?, b.plain()?))
    }
    fn two_nodes(&mut self, e: &[Expr; 2], o: Option<&Choice>) -> Result<(usize, usize), Stop> {
        let (a, b) = self.two(e, o)?;
        let (a, b) = (a.text()?, b.text()?);
        let find = |name: &str| {
            let node = self.input.nodes.get(name).copied();
            node.ok_or_else(|| Stop::new(Outcome::Missing, format!("node {name}")))
        };
        Ok((find(a)?, find(b)?))
    }

    fn expr(&mut self, e: &Expr, o: Option<&Choice>) -> Result<Value, Stop> {
        self.tick()?;
        let input = self.input;
        let get = |values: Option<&HashMap<String, Value>>, kind: &str, name: &str| {
            let value = values.and_then(|v| v.get(name)).cloned();
            value.ok_or_else(|| Stop::new(Outcome::Missing, format!("{kind} {name}")))
        };
        match e {
            Expr::Field(name) if name == "id" => Ok(Value::Name(o.map_or("", |o| &o.id).into())),
            Expr::Field(name) => get(o.map(|o| &o.fields), "field", name),
            Expr::Fact(name) => get(Some(&input.facts), "fact", name),
            Expr::Param(name) => get(Some(&input.params), "param", name),
            Expr::Literal(n) => {
                input.literals.get(*n).cloned().ok_or_else(|| Stop::new(Outcome::Missing, format!("literal {n}")))
            }
            Expr::Const(v) => Ok(v.clone()),
            Expr::Judge => match o.and_then(|o| o.judge) {
                Some(score) => Ok(Value::Score(score)),
                None => Err(Stop::new(Outcome::Missing, "a judged score")),
            },
            Expr::Neg(a) => self.expr(a, o)?.plain().map(|x| Plain::value(x.v.neg(), x.unit)),
            Expr::Abs(a) => self.expr(a, o)?.plain().map(|x| Plain::value(x.v.abs(), x.unit)),
            Expr::Add(ab) => {
                let (a, b) = self.two_plain(ab, o)?;
                let (a, b) = same(&a, &b)?;
                Ok(Plain::value(a.v.add(b.v)?, a.unit))
            }
            Expr::Sub(ab) => {
                let (a, b) = self.two_plain(ab, o)?;
                let (a, b) = same(&a, &b)?;
                Ok(Plain::value(a.v.sub(b.v)?, a.unit))
            }
            Expr::Mul(ab) => {
                let (a, b) = self.two_plain(ab, o)?;
                if a.unit.is_some() && b.unit.is_some() {
                    return wrong("a unit times a unit");
                }
                Ok(Plain::value(a.v.mul(b.v)?, a.unit.or(b.unit)))
            }
            Expr::Div(ab) => {
                let (a, b) = self.two_plain(ab, o)?;
                let zero = || Stop::new(Outcome::DivByZero, "divided by 0");
                if b.v.is_zero() {
                    return Err(zero());
                }
                if b.unit.is_some() {
                    let (a, b) = same(&a, &b)?;
                    return Ok(Plain::value(a.v.div(b.v).ok_or_else(zero)??, None));
                }
                Ok(Plain::value(a.v.div(b.v).ok_or_else(zero)??, a.unit))
            }
            Expr::Clamp(abc) => {
                let parts = [soft(self.expr(&abc[0], o))?, soft(self.expr(&abc[1], o))?, soft(self.expr(&abc[2], o))?];
                let [Some(x), Some(low), Some(high)] = parts else { return Err(no_path()) };
                let (x, low, high) = (x.plain()?, low.plain()?, high.plain()?);
                let ((_, low), (x, high)) = (same(&x, &low)?, same(&x, &high)?);
                if low.v > high.v {
                    return wrong("the lower end of a clamp is above the upper end");
                }
                Ok(Plain::value(x.v.max(low.v).min(high.v), x.unit))
            }
            Expr::Amount(a, unit) => {
                let x = self.expr(a, o)?.plain()?;
                if let (Some(_), Some(ms)) = (in_ms(x.unit.as_deref()), in_ms(Some(unit))) {
                    let v = x.base()?.v.div(ms).unwrap_or(Ok(Frac::ZERO))?;
                    return Ok(Plain::value(v, None));
                }
                if x.unit.as_deref() != Some(unit) {
                    return wrong(format!("{} is not {unit}", x.unit.as_deref().unwrap_or("no unit")));
                }
                Ok(Plain::value(x.v, None))
            }
            Expr::Edge(ab) => {
                let ends = self.two_nodes(ab, o)?;
                input.links.get(&ends).map(|c| Plain::value(*c, None)).ok_or_else(no_path)
            }
            Expr::Path(ab) => {
                let (from, goal) = self.two_nodes(ab, o)?;
                self.cheapest(from, goal)?.map(|c| Plain::value(c, None)).ok_or_else(no_path)
            }
        }
    }

    fn compare(&self, sign: crate::value::Sign, x: &Value, y: &Value) -> Result<bool, Stop> {
        if let Value::Score(score) = x {
            let y = y.plain()?;
            if y.unit.is_some() {
                return wrong("a judged score compares only with a plain number");
            }
            return Ok(sign.holds(Frac::whole(*score), y.v));
        }
        let x = x.plain()?;
        let y = match y {
            Value::Num(n) if n.limit.is_some_and(|l| l != sign) => {
                return wrong("the limit and the rule have different signs");
            }
            Value::Num(n) => Value::Num(crate::value::Num { limit: None, ..n.clone() }).plain()?,
            _ => y.plain()?,
        };
        let (a, b) = same(&x, &y)?;
        Ok(sign.holds(a.v, b.v))
    }

    /// A text that is compared with a listed name must be on that list, unless it has a list of its own.
    fn vocabulary(&self, e: &Expr, other: &Expr, value: &Value) -> Result<(), Stop> {
        let listed = &self.input.listed;
        let (Expr::Field(name) | Expr::Fact(name) | Expr::Param(name)) = e else { return Ok(()) };
        let held = match other {
            Expr::Literal(_) => true,
            Expr::Field(n) if n == "id" => false,
            Expr::Field(n) | Expr::Fact(n) | Expr::Param(n) => !listed.contains_key(n),
            _ => false,
        };
        if held { on_list(listed, name, value) } else { Ok(()) }
    }

    fn test(&mut self, t: &Test, o: Option<&Choice>) -> Result<bool, Stop> {
        self.tick()?;
        match t {
            Test::Not(a) => self.test(a, o).map(|b| !b),
            Test::And(all) => self.join(all, o, false),
            Test::Or(all) => self.join(all, o, true),
            Test::Compare(sign, ab) => {
                let (a, b) = self.two(ab, o)?;
                self.compare(*sign, &a, &b)
            }
            Test::Within(ab) => {
                let (a, b) = self.two(ab, o)?;
                match &b {
                    Value::Num(n) if n.limit.is_some() => {
                        self.compare(n.limit.unwrap_or(crate::value::Sign::Le), &a, &b)
                    }
                    _ => wrong("no limit given"),
                }
            }
            Test::Is(ab) => {
                let (a, b) = self.two(ab, o)?;
                self.vocabulary(&ab[0], &ab[1], &b)?;
                self.vocabulary(&ab[1], &ab[0], &a)?;
                match (&a, &b) {
                    (Value::Name(_), _) | (_, Value::Name(_)) | (Value::Text(_), Value::Text(_)) => {
                        Ok(fold(a.text()?) == fold(b.text()?))
                    }
                    _ => same(&a.plain()?, &b.plain()?).map(|(a, b)| a.v == b.v),
                }
            }
            Test::Reaches(ab) => {
                let (from, goal) = self.two_nodes(ab, o)?;
                self.reaches(from, goal)
            }
        }
    }

    /// `and` and `or`: every part is looked at. One part equal to `settles` decides; otherwise an unknown part leaves it open.
    fn join(&mut self, parts: &[Test], o: Option<&Choice>, settles: bool) -> Result<bool, Stop> {
        let (mut settled, mut unknown) = (false, false);
        for part in parts {
            match soft(self.test(part, o))? {
                Some(b) => settled |= b == settles,
                None => unknown = true,
            }
        }
        match (settled, unknown) {
            (true, _) => Ok(settles),
            (_, true) => Err(no_path()),
            _ => Ok(!settles),
        }
    }

    /// The label or answer `name` among the options.
    fn named(&self, name: &str) -> Result<Vec<String>, Stop> {
        match self.input.options.iter().find(|o| fold(&o.id) == fold(name)) {
            Some(o) => Ok(vec![o.id.clone()]),
            None => Err(Stop::new(Outcome::Missing, format!("option {name}"))),
        }
    }
}

enum Rank {
    Score(Frac),
    Number(Plain),
}

pub fn run(program: &Program, input: &Input) -> Result<Decision, Stop> {
    let mut run = Run { input, left: input.budget, reach: HashMap::new(), cost: HashMap::new() };
    let mut out = Decision { outcome: Outcome::Ok, picked: vec![], excluded: vec![], warnings: vec![], reason: None };
    if input.nodes_not_listed {
        out.warnings.push("nodes not listed".to_owned());
    }
    let (values, test, or_abstain, largest) = match program {
        Program::Pick { largest, values, test, or_abstain } => (&values[..], test.as_ref(), *or_abstain, *largest),
        Program::Only { test, or_abstain } => (&[][..], Some(test), *or_abstain, true),
        Program::YesNo(test) => {
            let (yes, no) = (run.named("yes")?, run.named("no")?); // both must be offered, whichever is the answer
            out.picked = if run.test(test, None)? { yes } else { no };
            return Ok(out);
        }
        Program::Bucket { value, bands } => {
            out.picked = bucket(&mut run, value, bands)?;
            return Ok(out);
        }
    };

    let mut left: Vec<(&Choice, Vec<Rank>)> = Vec::new();
    for option in &input.options {
        let passed = match test {
            Some(test) => soft(run.test(test, Some(option)))?,
            None => Some(true),
        };
        let mut found = Vec::new();
        if passed == Some(true) {
            for value in values {
                found.push(soft(run.expr(value, Some(option)))?);
            }
        }
        // Every value is looked at before any is judged, so an error in one is not hidden by a missing route in another.
        let rank = |v: Option<Value>| match v {
            None => Ok(None),
            Some(Value::Score(s)) => Ok(Some(Rank::Score(Frac::whole(s)))),
            Some(v) => v.plain().map(|v| Some(Rank::Number(v))),
        };
        let found: Vec<Option<Rank>> = found.into_iter().map(rank).collect::<Result<_, _>>()?;
        let ranks: Option<Vec<Rank>> = found.into_iter().collect();
        match (passed, ranks) {
            (Some(true), Some(list)) => left.push((option, list)),
            (Some(false), _) => out.excluded.push((option.id.clone(), "test")),
            _ => {
                out.excluded.push((option.id.clone(), "NoPath"));
                out.warnings.push(format!("no route: {}", option.id)); // may be a mistyped link
            }
        }
    }
    let Some((_, first)) = left.first() else {
        out.outcome = Outcome::NoneFeasible;
        out.picked = input.abstain.iter().filter(|_| or_abstain).cloned().collect();
        return Ok(out);
    };
    let mut keys: Vec<Vec<Frac>> = Vec::with_capacity(left.len());
    for (_, ranks) in &left {
        let key = ranks.iter().zip(first).map(|(x, y)| match (x, y) {
            (Rank::Number(x), Rank::Number(y)) => same(x, y).map(|(x, _)| x.v),
            (Rank::Score(s), _) => Ok(*s),
            _ => wrong("a number against a judged score"),
        });
        keys.push(key.collect::<Result<_, _>>()?);
    }
    let better = |a: &Vec<Frac>, b: &Vec<Frac>| (a.cmp(b) == Ordering::Greater) == largest && a != b;
    let best = keys.iter().fold(&keys[0], |best, key| if better(key, best) { key } else { best });
    out.picked = left.iter().zip(&keys).filter(|(_, key)| *key == best).map(|((o, _), _)| o.id.clone()).collect();
    if out.picked.len() > 1 {
        out.outcome = Outcome::Tie;
    }
    Ok(out)
}

fn bucket(run: &mut Run<'_>, value: &Expr, bands: &[(String, Expr)]) -> Result<Vec<String>, Stop> {
    let x = run.expr(value, None)?.plain()?;
    if x.unit.is_some() {
        return wrong("a band needs a plain number");
    }
    let bounds = bands.iter().map(|(_, bound)| run.expr(bound, None)?.plain()).collect::<Result<Vec<_>, _>>()?;
    if bounds.iter().any(|b| b.unit.is_some()) {
        return wrong("a band bound with a unit");
    }
    if bounds.windows(2).any(|w| w[0].v >= w[1].v) {
        return Err(Stop::new(Outcome::BadProgram, "bands out of order"));
    }
    match bands.iter().zip(&bounds).rev().find(|(_, bound)| x.v >= bound.v) {
        Some(((label, _), _)) => run.named(label),
        None => Err(Stop::new(Outcome::NoBand, "below the lowest band")),
    }
}
