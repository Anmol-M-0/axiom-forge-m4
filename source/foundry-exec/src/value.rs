//! Text to values: numbers with units and scales, limits, names. Section 2 of the language.

use crate::{Outcome, Stop, num::Frac};
use std::rc::Rc;

pub const SPACE: [char; 4] = [' ', '\t', '\r', '\n'];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Sign {
    Lt,
    Le,
    Gt,
    Ge,
}

impl Sign {
    pub fn holds(self, a: Frac, b: Frac) -> bool {
        match self {
            Sign::Lt => a < b,
            Sign::Le => a <= b,
            Sign::Gt => a > b,
            Sign::Ge => a >= b,
        }
    }
}

#[derive(Debug, Clone)]
pub struct Num {
    /// `None`: too large to store. An error only if the rule uses it.
    pub v: Option<Frac>,
    pub unit: Option<Rc<str>>,
    /// A limit such as `<= 10`, which can be compared but not calculated with.
    pub limit: Option<Sign>,
    /// The text it came from, so that it can serve as a name. A computed number has none.
    pub raw: Option<Rc<str>>,
}

#[derive(Debug, Clone)]
pub enum Value {
    Num(Num),
    Text(Rc<str>),
    Name(Rc<str>),
    Score(i64),
}

/// A number the rule may calculate with.
#[derive(Debug, Clone)]
pub struct Plain {
    pub v: Frac,
    pub unit: Option<Rc<str>>,
}

/// How many ms one unit is.
pub fn in_ms(unit: Option<&str>) -> Option<Frac> {
    Some(Frac::whole(match unit? {
        "ms" => 1,
        "s" => 1_000,
        "min" => 60_000,
        "h" => 3_600_000,
        _ => return None,
    }))
}

impl Plain {
    /// Times in ms, everything else as it is.
    pub fn base(&self) -> Result<Plain, Stop> {
        match in_ms(self.unit.as_deref()) {
            Some(ms) => Ok(Plain { v: self.v.mul(ms)?, unit: Some("ms".into()) }),
            None => Ok(self.clone()),
        }
    }
    pub fn value(v: Frac, unit: Option<Rc<str>>) -> Value {
        Value::Num(Num { v: Some(v), unit, limit: None, raw: None })
    }
}

impl Value {
    pub fn name(text: &str) -> Value {
        Value::Name(text.trim_matches(SPACE).into())
    }
    /// The name a value stands for.
    pub fn text(&self) -> Result<&Rc<str>, Stop> {
        match self {
            Value::Text(t) | Value::Name(t) | Value::Num(Num { raw: Some(t), .. }) => Ok(t),
            _ => Err(Stop::new(Outcome::TypeError, "needs a name")),
        }
    }
    /// Refuses texts, names, scores and limits, then numbers that are too large.
    pub fn plain(&self) -> Result<Plain, Stop> {
        match self {
            Value::Num(Num { limit: Some(_), .. }) => Err(Stop::new(Outcome::TypeError, "a limit used as a value")),
            Value::Num(n) => match n.v {
                Some(v) => Ok(Plain { v, unit: n.unit.clone() }),
                None => Err(Stop::new(Outcome::Overflow, "a number that is too large to store")),
            },
            _ => Err(Stop::new(Outcome::TypeError, "needs a number")),
        }
    }
    pub fn read(text: &str) -> Value {
        let text = text.trim_matches(SPACE);
        match number(text) {
            Some(n) => Value::Num(n),
            None => Value::Text(text.into()),
        }
    }
}

/// Extra spaces and the case of A-Z do not matter. Only ASCII, so that every implementation agrees.
pub fn fold(text: &str) -> String {
    let words: Vec<&str> = text.split(SPACE).filter(|w| !w.is_empty()).collect();
    words.join(" ").to_ascii_lowercase()
}

/// Digits at the start of `s`, with commas between groups of three and an optional decimal part: whole, decimals, the rest.
fn digits(s: &str) -> Option<(String, &str, &str)> {
    let run = |s: &str| s.bytes().take_while(u8::is_ascii_digit).count();
    let n = run(s);
    if n == 0 || n > 1 && s.starts_with('0') {
        return None; // 007 is a text
    }
    let (first, mut rest) = s.split_at(n);
    let mut whole = first.to_owned();
    if n <= 3 && first != "0" {
        while rest.starts_with(',') && run(&rest[1..]) >= 3 {
            whole.push_str(&rest[1..4]);
            rest = &rest[4..];
        }
    }
    let decimals = rest.strip_prefix('.').map_or(0, run);
    if decimals == 0 {
        return Some((whole, "", rest));
    }
    Some((whole, &rest[1..=decimals], &rest[1 + decimals..]))
}

fn number(text: &str) -> Option<Num> {
    let signs =
        [("<=", Some(Sign::Le)), (">=", Some(Sign::Ge)), ("<", Some(Sign::Lt)), (">", Some(Sign::Gt)), ("=", None)];
    let (limit, s) = signs.iter().find_map(|(t, sign)| Some((*sign, text.strip_prefix(t)?))).unwrap_or((None, text));
    let s = s.trim_start_matches(SPACE);
    let currency = ["$", "€", "£"].into_iter().find(|c| s.starts_with(c));
    let s = &s[currency.map_or(0, str::len)..];
    let (negative, s) = s.strip_prefix('-').map_or((false, s), |s| (true, s));
    let (whole, decimals, rest) = digits(s)?;
    let word = rest.trim_start_matches(SPACE);
    let mut scale = None;
    let unit: Option<Rc<str>> = if rest.is_empty() {
        currency.map(Into::into)
    } else if currency.is_some() {
        return None;
    } else if let Some(s) = word.strip_prefix('/') {
        let (w, d, end) = digits(s.trim_start_matches(SPACE))?;
        if !end.is_empty() {
            return None;
        }
        let size = Frac::from_digits(&w, d);
        if size.is_ok_and(Frac::is_zero) {
            return None; // a scale of 0 is not a scale
        }
        scale = Some(size);
        size.ok().map(|size| format!("/{size}").into())
    } else if matches!(word, "%" | "ms" | "s" | "min" | "h")
        || word.len() < rest.len() && !word.is_empty() && word.bytes().all(|b| b.is_ascii_alphabetic())
    {
        Some(word.into()) // other units need a space: 7c is a code
    } else {
        return None;
    };
    let short = text.chars().count() <= 200 && scale.is_none_or(|s| s.is_ok());
    let v = Frac::from_digits(&whole, decimals).ok().filter(|_| short);
    Some(Num { v: v.map(|v| if negative { v.neg() } else { v }), unit, limit, raw: Some(text.into()) })
}
