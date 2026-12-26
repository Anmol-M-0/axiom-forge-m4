//! The input: limits first, then every check of sections 1 and 3 of the language, in the stated order.

use crate::{
    BUDGET, Outcome, Stop,
    json::Json,
    num::Frac,
    value::{Value, fold},
};
use std::collections::{HashMap, HashSet};

pub const TEXT: usize = 4096;
pub const STEPS: usize = 10_000;
pub const NAMES: usize = 1_000;
pub const OPTIONS: usize = 10_000;
pub const NODES: usize = 10_000;
pub const LINKS: usize = 100_000;
pub const FIELDS: usize = 100_000;
pub const TEXTS: usize = 100_000;

fn large(ok: bool, what: &str) -> Result<(), Stop> {
    if ok { Ok(()) } else { Err(Stop::new(Outcome::TooLarge, what)) }
}
fn shape(ok: bool, what: &str) -> Result<(), Stop> {
    if ok { Ok(()) } else { Err(Stop::new(Outcome::BadInput, what)) }
}
fn twice<T>(what: &str) -> Result<T, Stop> {
    Err(Stop::new(Outcome::Duplicate, what))
}
fn missing<T>(what: impl Into<String>) -> Result<T, Stop> {
    Err(Stop::new(Outcome::Missing, what))
}

fn texts(j: &Json) -> Result<(), Stop> {
    let fits = |s: &str| large(s.len() <= TEXT, "a text of more than 4,096 bytes");
    match j {
        Json::Str(s) => fits(s),
        Json::Arr(items) => items.iter().try_for_each(texts),
        Json::Obj(pairs) => pairs.iter().try_for_each(|(k, v)| fits(k).and_then(|()| texts(v))),
        _ => Ok(()),
    }
}
fn lists(j: &Json) -> usize {
    j.as_arr().map_or(0, |a| 1 + a.iter().map(lists).sum::<usize>())
}

/// Counts and text lengths, before anything else looks at the program or the input. A part of the wrong shape is
/// left for the later checks.
pub fn small(program: &Json, input: &Json) -> Result<(), Stop> {
    if program.as_arr().is_some() {
        large(lists(program) <= STEPS, "a program of more than 10,000 steps")?;
        texts(program)?;
    }
    if !matches!(input, Json::Obj(_)) {
        return Ok(());
    }
    let part = |key: &str| input.get(key).and_then(Json::as_arr).unwrap_or_default();
    let limits = [
        ("facts", NAMES),
        ("params", NAMES),
        ("literals", NAMES),
        ("values", NAMES),
        ("nodes", NODES),
        ("links", LINKS),
        ("options", OPTIONS),
    ];
    for (key, most) in limits {
        large(part(key).len() <= most, key)?;
    }
    let fields = |o: &Json| o.get("fields").and_then(Json::as_arr).map_or(0, <[Json]>::len);
    large(part("options").iter().all(|o| fields(o) <= NAMES), "the fields of one option")?;
    large(part("options").iter().map(fields).sum::<usize>() <= FIELDS, "the fields of all options")?;
    let listed = |x: &Json| match x.as_arr() {
        Some([_, Json::Arr(texts)]) => texts.len(),
        _ => 0,
    };
    large(part("values").iter().map(listed).sum::<usize>() <= TEXTS, "the listed values")?;
    texts(input)
}

pub type Values = HashMap<String, Value>;

pub struct Choice {
    pub id: String,
    pub fields: Values,
    pub judge: Option<i64>,
}

pub struct Input {
    pub facts: Values,
    pub params: Values,
    pub literals: Vec<Value>,
    pub nodes: HashMap<String, usize>,
    pub links: HashMap<(usize, usize), Frac>,
    /// For each node, the links that lead into it: where from, and the cost.
    pub into: Vec<Vec<(usize, Frac)>>,
    pub options: Vec<Choice>,
    pub abstain: Option<String>,
    pub nodes_not_listed: bool,
    pub listed: HashMap<String, HashSet<String>>,
    pub budget: u32,
}

/// `[name, value]` or `[name, value, "name"]`. Names that differ only in case or spaces count as the same.
fn pairs(list: Option<&Json>, taken: Option<&str>) -> Result<Values, Stop> {
    let Some(list) = list else { return Ok(Values::new()) };
    shape(list.as_arr().is_some(), "a list of names with their values")?;
    let (mut out, mut seen) = (Values::new(), taken.map(str::to_owned).into_iter().collect::<HashSet<_>>());
    for pair in list.as_arr().unwrap_or_default() {
        let (name, value) = match pair.as_arr() {
            Some([Json::Str(name), Json::Str(v)]) => (name, Value::read(v)),
            Some([Json::Str(name), Json::Str(v), Json::Str(mark)]) if mark == "name" => (name, Value::name(v)),
            _ => return Err(Stop::new(Outcome::BadInput, "a name and a value, both texts")),
        };
        if !seen.insert(fold(name)) {
            return twice(name);
        }
        out.insert(name.clone(), value);
    }
    Ok(out)
}

/// A list of texts; nothing given is an empty list.
fn strings<'a>(list: Option<&'a Json>, what: &str) -> Result<Vec<&'a str>, Stop> {
    let Some(list) = list else { return Ok(Vec::new()) };
    let texts = list.as_arr().and_then(|a| a.iter().map(Json::as_str).collect());
    texts.ok_or_else(|| Stop::new(Outcome::BadInput, what))
}

#[derive(Default)]
struct Nodes {
    by_name: HashMap<String, usize>,
    spelled: HashMap<String, String>,
}

impl Nodes {
    fn add(&mut self, name: &str) -> Result<usize, Stop> {
        if self.spelled.entry(fold(name)).or_insert_with(|| name.to_owned()) != name {
            return twice(name);
        }
        let next = self.by_name.len();
        Ok(*self.by_name.entry(name.to_owned()).or_insert(next))
    }
}

pub fn read(input: &Json) -> Result<Input, Stop> {
    const KEYS: [&str; 9] = ["facts", "params", "literals", "nodes", "links", "options", "values", "origin", "budget"];
    let Json::Obj(parts) = input else { return Err(Stop::new(Outcome::BadInput, "the input is not an object")) };
    shape(parts.iter().all(|(k, _)| KEYS.contains(&k.as_str())), "an unknown key in the input")?;
    let budget = match input.get("budget") {
        None => BUDGET,
        Some(Json::Int(n)) if (1..=i64::from(BUDGET)).contains(n) => *n as u32,
        _ => return Err(Stop::new(Outcome::BadInput, "a budget is a whole number from 1 to 100,000")),
    };
    let facts = pairs(input.get("facts"), None)?;
    let params = pairs(input.get("params"), None)?;
    let literals = strings(input.get("literals"), "literals are texts")?;

    let given = input.get("nodes").is_some();
    let mut nodes = Nodes::default();
    for name in strings(input.get("nodes"), "nodes are texts")? {
        if nodes.spelled.contains_key(&fold(name)) {
            return twice(name);
        }
        nodes.add(name)?;
    }
    let mut links = HashMap::new();
    let list = input.get("links").map_or(Some(&[][..]), Json::as_arr);
    shape(list.is_some(), "links are a list")?;
    for link in list.unwrap_or_default() {
        let Some([Json::Str(from), Json::Str(to), Json::Str(cost)]) = link.as_arr() else {
            return Err(Stop::new(Outcome::BadInput, "a link is three texts: from, to and cost"));
        };
        let mut ends = [0; 2];
        for (end, name) in ends.iter_mut().zip([from, to]) {
            if given && !nodes.by_name.contains_key(name) {
                return missing(format!("node {name} is not listed")); // a listed set of nodes is final
            }
            *end = nodes.add(name)?;
        }
        let cost = Value::read(cost).plain()?;
        if cost.unit.is_some() {
            return Err(Stop::new(Outcome::TypeError, format!("the cost of {from} -> {to} has a unit")));
        }
        if cost.v.is_negative() {
            return Err(Stop::new(Outcome::NegativeCost, format!("{from} -> {to}")));
        }
        if links.insert((ends[0], ends[1]), cost.v).is_some() {
            return twice(&format!("{from} -> {to}"));
        }
    }
    let mut into = vec![Vec::new(); nodes.by_name.len()];
    for (&(from, to), &cost) in &links {
        into[to].push((from, cost));
    }

    let (mut options, mut abstain, mut two_abstain) = (Vec::new(), None, false);
    let list = input.get("options").map_or(Some(&[][..]), Json::as_arr);
    shape(list.is_some(), "options are a list")?;
    let mut ids = HashSet::new();
    for option in list.unwrap_or_default() {
        let known = |(k, _): &(String, Json)| ["id", "fields", "judge", "abstain"].contains(&k.as_str());
        let id = option.get("id").and_then(Json::as_str);
        let (Json::Obj(parts), Some(id)) = (option, id) else {
            return Err(Stop::new(Outcome::BadInput, "an option is an object with an id"));
        };
        shape(parts.iter().all(known), "an unknown key in an option")?;
        let stands_aside = match option.get("abstain") {
            None => false,
            Some(Json::Bool(b)) => *b,
            _ => return Err(Stop::new(Outcome::BadInput, "abstain is true or false")),
        };
        let judge = match option.get("judge") {
            None => None,
            Some(Json::Int(n)) if (0..=1_000_000).contains(n) => Some(*n),
            _ => return Err(Stop::new(Outcome::BadInput, "a judged score is a whole number from 0 to 1,000,000")),
        };
        if !ids.insert(fold(id)) {
            return twice(id);
        }
        let fields = pairs(option.get("fields"), Some("id"))?;
        if stands_aside {
            two_abstain |= abstain.replace(id.to_owned()).is_some();
        } else {
            options.push(Choice { id: id.to_owned(), fields, judge });
        }
    }
    if two_abstain {
        return twice("abstain option");
    }
    if options.is_empty() {
        return missing("options");
    }

    let mut listed: HashMap<String, HashSet<String>> = HashMap::new();
    let list = input.get("values").map_or(Some(&[][..]), Json::as_arr);
    shape(list.is_some(), "values are a list")?;
    let mut seen = HashSet::from(["id".to_owned()]);
    for entry in list.unwrap_or_default() {
        const WHAT: &str = "a name and the list of its texts";
        let Some([Json::Str(name), texts @ Json::Arr(_)]) = entry.as_arr() else {
            return Err(Stop::new(Outcome::BadInput, WHAT));
        };
        let texts = strings(Some(texts), WHAT)?;
        if !seen.insert(fold(name)) {
            return twice(&format!("values of {name}"));
        }
        let allowed: HashSet<String> = texts.iter().map(|t| fold(t)).collect();
        if allowed.len() < texts.len() {
            return twice(&format!("a value of {name}"));
        }
        listed.insert(name.clone(), allowed);
        let mut held = [&facts, &params]
            .into_iter()
            .chain(options.iter().map(|o| &o.fields))
            .filter_map(|v| v.get(name))
            .peekable();
        if held.peek().is_none() {
            return missing(format!("nothing is called {name}")); // a misspelled name here would check nothing
        }
        held.try_for_each(|v| on_list(&listed, name, v))?;
    }
    Ok(Input {
        facts,
        params,
        literals: literals.into_iter().map(Value::read).collect(),
        nodes: nodes.by_name,
        nodes_not_listed: !links.is_empty() && !given,
        links,
        into,
        options,
        abstain,
        listed,
        budget,
    })
}

/// A listed set of values is final, like a listed set of nodes.
pub fn on_list(listed: &HashMap<String, HashSet<String>>, name: &str, value: &Value) -> Result<(), Stop> {
    let Some(allowed) = listed.get(name) else { return Ok(()) };
    let text = value.text()?;
    if allowed.contains(&fold(text)) { Ok(()) } else { missing(format!("{text} is not a listed value of {name}")) }
}
