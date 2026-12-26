//! M4 stage 1: the exact checker and executor for the rule language of `M4-LANGUAGE.md`, version 3.4.
//! No model and no dependencies. Input it cannot use stops the program with a reason; it never guesses.

mod exec;
mod input;
mod json;
mod num;
mod program;
mod value;

use json::Json;

pub const LANGUAGE: &str = "3.4";
/// The largest request, in bytes.
pub const BYTES: usize = 4 << 20;
/// The deepest nesting of lists and objects in a request.
pub const NEST: usize = 100;
/// The most steps a run may take. A request can lower this, not raise it.
pub const BUDGET: u32 = 100_000;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Outcome {
    Ok,
    Tie,
    NoneFeasible,
    Missing,
    Duplicate,
    TypeError,
    DivByZero,
    NoPath,
    NoBand,
    NegativeCost,
    Overflow,
    OverBudget,
    TooLarge,
    BadProgram,
    BadInput,
}

/// Why a program stopped without a decision.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Stop {
    pub kind: Outcome,
    pub why: String,
}

impl Stop {
    pub fn new(kind: Outcome, why: impl Into<String>) -> Self {
        Stop { kind, why: why.into() }
    }
}
impl From<num::Overflow> for Stop {
    fn from(_: num::Overflow) -> Self {
        Stop::new(Outcome::Overflow, "a result that does not fit")
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Decision {
    pub outcome: Outcome,
    /// Ids of the chosen options, in the order of the options.
    pub picked: Vec<String>,
    /// Ids of the options ruled out, each with `test` or `NoPath`.
    pub excluded: Vec<(String, &'static str)>,
    pub warnings: Vec<String>,
    /// For people. Its wording is not part of the language.
    pub reason: Option<String>,
}

impl From<Stop> for Decision {
    fn from(stop: Stop) -> Self {
        Decision { outcome: stop.kind, picked: vec![], excluded: vec![], warnings: vec![], reason: Some(stop.why) }
    }
}

impl Decision {
    /// The result as canonical JSON: the same bytes from every implementation. `reason` is left out.
    pub fn to_json(&self) -> String {
        fn list(out: &mut String, items: &[String]) {
            for (i, item) in items.iter().enumerate() {
                out.push_str(if i > 0 { "," } else { "" });
                json::write_str(out, item);
            }
        }
        let mut out = format!("{{\"language\":\"{LANGUAGE}\",\"outcome\":\"{:?}\",\"picked\":[", self.outcome);
        list(&mut out, &self.picked);
        out.push_str("],\"excluded\":{");
        for (i, (id, why)) in self.excluded.iter().enumerate() {
            out.push_str(if i > 0 { "," } else { "" });
            json::write_str(&mut out, id);
            out.push_str(&format!(":\"{why}\""));
        }
        out.push_str("},\"warnings\":[");
        list(&mut out, &self.warnings);
        out.push_str("]}");
        out
    }
}

/// Runs a program on an input, both already read from JSON.
fn run(program: &Json, input: &Json) -> Decision {
    let go = || {
        let caller = match input.get("origin") {
            None => false,
            Some(Json::Str(s)) if s == "reader" => false,
            Some(Json::Str(s)) if s == "caller" => true,
            _ => return Err(Stop::new(Outcome::BadProgram, "the origin is caller or reader")),
        };
        input::small(program, input)?;
        let program = program::check(program, caller)?;
        exec::run(&program, &input::read(input)?)
    };
    go().unwrap_or_else(Decision::from)
}

/// Answers one request: `{"language": "3.4", "program": ..., "input": ...}` as UTF-8 JSON.
pub fn decide(request: &[u8]) -> Decision {
    let go = || {
        if request.len() > BYTES {
            return Err(Stop::new(Outcome::TooLarge, "a request of more than 4 MiB"));
        }
        let request = json::parse(request, NEST).map_err(|why| Stop::new(Outcome::BadInput, why))?;
        let parts = (request.get("language"), request.get("program"), request.get("input"));
        match (&request, parts) {
            (Json::Obj(pairs), (Some(language), Some(program), Some(input))) if pairs.len() == 3 => {
                if language.as_str() != Some(LANGUAGE) {
                    return Err(Stop::new(Outcome::BadProgram, "written for another version of the language"));
                }
                Ok(run(program, input))
            }
            _ => Err(Stop::new(Outcome::BadInput, "a request has exactly language, program and input")),
        }
    };
    go().unwrap_or_else(Decision::from)
}
