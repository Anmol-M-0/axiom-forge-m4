//! Programs: nested lists to a typed tree, with every static check of section 4 of the language.

use crate::{
    Outcome, Stop,
    json::Json,
    value::{Sign, Value, fold},
};
use std::collections::HashSet;

const DEPTH: usize = 64;

#[derive(Debug, Clone)]
pub enum Expr {
    Field(String),
    Fact(String),
    Param(String),
    Literal(usize),
    Const(Value),
    Judge,
    Neg(Box<Expr>),
    Abs(Box<Expr>),
    Add(Box<[Expr; 2]>),
    Sub(Box<[Expr; 2]>),
    Mul(Box<[Expr; 2]>),
    Div(Box<[Expr; 2]>),
    Clamp(Box<[Expr; 3]>),
    Amount(Box<Expr>, String),
    Edge(Box<[Expr; 2]>),
    Path(Box<[Expr; 2]>),
}

#[derive(Debug, Clone)]
pub enum Test {
    Compare(Sign, Box<[Expr; 2]>),
    Is(Box<[Expr; 2]>),
    Within(Box<[Expr; 2]>),
    Reaches(Box<[Expr; 2]>),
    And(Vec<Test>),
    Or(Vec<Test>),
    Not(Box<Test>),
}

#[derive(Debug, Clone)]
pub enum Program {
    Pick { largest: bool, values: Vec<Expr>, test: Option<Test>, or_abstain: bool },
    Only { test: Test, or_abstain: bool },
    YesNo(Test),
    Bucket { value: Expr, bands: Vec<(String, Expr)> },
}

fn bad<T>(why: impl Into<String>) -> Result<T, Stop> {
    Err(Stop::new(Outcome::BadProgram, why))
}

/// What a step may use where it stands.
#[derive(Clone, Copy)]
struct Place {
    caller: bool,
    option: bool,
}

pub fn check(p: &Json, caller: bool) -> Result<Program, Stop> {
    let form = p.as_arr().unwrap_or_default();
    let name = form.first().and_then(Json::as_str).unwrap_or_default();
    let of_option = Place { caller, option: true };
    let of_state = Place { caller, option: false };
    let abstain = |j: &Json| match j {
        Json::Null => Ok(false),
        Json::Str(s) if s == "abstain" => Ok(true),
        _ => bad("only \"abstain\" or null can follow the test"),
    };
    match (name, &form[form.len().min(1)..]) {
        ("pick", [way, Json::Arr(values), test, or]) if !values.is_empty() => Ok(Program::Pick {
            largest: match way.as_str() {
                Some("max") => true,
                Some("min") => false,
                _ => return bad("pick max or min"),
            },
            values: values.iter().map(|v| of_option.expr(v, 1)).collect::<Result<_, _>>()?,
            test: if *test == Json::Null { None } else { Some(of_option.test(test, 1)?) },
            or_abstain: abstain(or)?,
        }),
        ("only", [test, or]) => Ok(Program::Only { test: of_option.test(test, 1)?, or_abstain: abstain(or)? }),
        ("yes_no", [test]) => Ok(Program::YesNo(of_state.test(test, 1)?)),
        ("bucket", [value, Json::Arr(list)]) if !list.is_empty() => {
            let value = of_state.expr(value, 1)?;
            let (mut bands, mut seen) = (Vec::new(), HashSet::new());
            for band in list {
                let Some([Json::Str(label), bound]) = band.as_arr() else {
                    return bad("a band is a label and a bound");
                };
                if !seen.insert(fold(label)) {
                    return bad(format!("band label {label} twice"));
                }
                let bound = of_state.expr(bound, 1)?;
                if !matches!(bound, Expr::Const(_) | Expr::Literal(_) | Expr::Param(_)) {
                    return bad("a bound is a const, literal or param");
                }
                bands.push((label.clone(), bound));
            }
            Ok(Program::Bucket { value, bands })
        }
        _ => bad("not one of pick, only, yes_no and bucket with their parts"),
    }
}

fn step(e: &Json, depth: usize) -> Result<(&str, &[Json]), Stop> {
    if depth > DEPTH {
        return bad("nested more than 64 deep");
    }
    match e.as_arr() {
        Some([Json::Str(name), args @ ..]) => Ok((name, args)),
        _ => bad("a step is a list that starts with its name"),
    }
}

impl Place {
    fn two(self, a: &Json, b: &Json, depth: usize) -> Result<Box<[Expr; 2]>, Stop> {
        Ok(Box::new([self.expr(a, depth + 1)?, self.expr(b, depth + 1)?]))
    }

    fn expr(self, e: &Json, depth: usize) -> Result<Expr, Stop> {
        let (name, args) = step(e, depth)?;
        Ok(match (name, args) {
            ("field", [Json::Str(f)]) if self.option => Expr::Field(f.clone()),
            ("judge", []) if self.option => Expr::Judge,
            ("field" | "judge", _) if !self.option => return bad(format!("{name} outside pick and only")),
            ("fact", [Json::Str(f)]) => Expr::Fact(f.clone()),
            ("param", [Json::Str(f)]) => Expr::Param(f.clone()),
            ("literal", [Json::Int(n)]) => match usize::try_from(*n) {
                Ok(n) => Expr::Literal(n),
                Err(_) => return bad("a literal's position is 0 or more"),
            },
            ("const", [_]) if !self.caller => return bad("const from a reader"),
            ("const", [Json::Str(t)]) => match Value::read(t) {
                Value::Num(n) if n.limit.is_none() && n.raw.as_deref().is_some_and(|r| !r.starts_with('=')) => {
                    Expr::Const(Value::Num(n))
                }
                _ => return bad("a const is a plain number, written as text"),
            },
            ("neg", [a]) => Expr::Neg(Box::new(self.expr(a, depth + 1)?)),
            ("abs", [a]) => Expr::Abs(Box::new(self.expr(a, depth + 1)?)),
            ("add", [a, b]) => Expr::Add(self.two(a, b, depth)?),
            ("sub", [a, b]) => Expr::Sub(self.two(a, b, depth)?),
            ("mul", [a, b]) => Expr::Mul(self.two(a, b, depth)?),
            ("div", [a, b]) => Expr::Div(self.two(a, b, depth)?),
            ("clamp", [a, b, c]) => {
                let d = depth + 1;
                Expr::Clamp(Box::new([self.expr(a, d)?, self.expr(b, d)?, self.expr(c, d)?]))
            }
            ("amount", [a, Json::Str(unit)]) => Expr::Amount(Box::new(self.expr(a, depth + 1)?), unit.clone()),
            ("edge", [a, b]) => Expr::Edge(self.two(a, b, depth)?),
            ("path", [a, b]) => Expr::Path(self.two(a, b, depth)?),
            _ => return bad(format!("{name} is not a value step, or its parts are wrong")),
        })
    }

    fn test(self, e: &Json, depth: usize) -> Result<Test, Stop> {
        let (name, args) = step(e, depth)?;
        let all = || args.iter().map(|a| self.test(a, depth + 1)).collect::<Result<Vec<_>, _>>();
        Ok(match (name, args) {
            ("<", [a, b]) => Test::Compare(Sign::Lt, self.two(a, b, depth)?),
            ("<=", [a, b]) => Test::Compare(Sign::Le, self.two(a, b, depth)?),
            (">", [a, b]) => Test::Compare(Sign::Gt, self.two(a, b, depth)?),
            (">=", [a, b]) => Test::Compare(Sign::Ge, self.two(a, b, depth)?),
            ("is", [a, b]) => Test::Is(self.two(a, b, depth)?),
            ("within", [a, b]) => Test::Within(self.two(a, b, depth)?),
            ("reaches", [a, b]) => Test::Reaches(self.two(a, b, depth)?),
            ("and", [_, _, ..]) => Test::And(all()?),
            ("or", [_, _, ..]) => Test::Or(all()?),
            ("not", [a]) => Test::Not(Box::new(self.test(a, depth + 1)?)),
            _ => return bad(format!("{name} is not a test, or its parts are wrong")),
        })
    }
}
