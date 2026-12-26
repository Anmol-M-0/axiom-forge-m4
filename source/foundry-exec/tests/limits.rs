//! Requests at every size limit and one past it, and the most work a request can ask for.

use foundry_exec::{BUDGET, BYTES, Decision, Outcome, decide};
use std::fmt::Display;
use std::time::Instant;

const TRUE: &str = r#"["is",["literal",0],["literal",0]]"#;
const YN: &str = r#"{"id":"yes"},{"id":"no"}"#;

fn list<T: Display>(items: impl IntoIterator<Item = T>) -> String {
    let items: Vec<String> = items.into_iter().map(|i| i.to_string()).collect();
    format!("[{}]", items.join(","))
}
fn request(program: &str, input: &str) -> String {
    format!(r#"{{"language":"3.4","program":{program},"input":{{{input}}}}}"#)
}
/// A yes/no question that is true, with one more part in the input.
fn yes(part: &str) -> String {
    request(&format!(r#"["yes_no",{TRUE}]"#), &format!(r#""literals":["1"],"options":[{YN}],{part}"#))
}
fn pairs(n: usize) -> String {
    list((0..n).map(|i| format!(r#"["f{i}","1"]"#)))
}
fn check(what: &str, n: usize, make: impl Fn(usize) -> String) {
    let at = decide(make(n).as_bytes());
    assert_eq!((at.outcome, &at.picked[..]), (Outcome::Ok, &["yes".to_owned()][..]), "{what} at the limit: {at:?}");
    let past = decide(make(n + 1).as_bytes());
    assert_eq!(past.outcome, Outcome::TooLarge, "{what} past the limit: {past:?}");
}

#[test]
fn counts() {
    check("facts", 1000, |n| yes(&format!(r#""facts":{}"#, pairs(n))));
    check("params", 1000, |n| yes(&format!(r#""params":{}"#, pairs(n))));
    check("literals", 1000, |n| {
        let literals = list((0..n).map(|_| r#""1""#));
        request(&format!(r#"["yes_no",{TRUE}]"#), &format!(r#""literals":{literals},"options":[{YN}]"#))
    });
    check("listed names", 1000, |n| {
        let values = list((0..n).map(|i| format!(r#"["f{i}",["1"]]"#)));
        yes(&format!(r#""facts":{},"values":{values}"#, pairs(1000)))
    });
    check("nodes", 10_000, |n| yes(&format!(r#""nodes":{}"#, list((0..n).map(|i| format!(r#""{i}""#))))));
    check("links", 100_000, |n| {
        yes(&format!(r#""links":{}"#, list((0..n).map(|i| format!(r#"["{}","{}","1"]"#, i / 400, i % 400)))))
    });
}

#[test]
fn options_and_fields() {
    let with =
        |more: &str| request(&format!(r#"["yes_no",{TRUE}]"#), &format!(r#""literals":["1"],"options":[{YN},{more}]"#));
    let option = |id: usize, fields: usize| format!(r#"{{"id":"{id}","fields":{}}}"#, pairs(fields));
    check("options", 10_000, |n| with(&(0..n - 2).map(|i| option(i, 0)).collect::<Vec<_>>().join(",")));
    check("fields of one option", 1000, |n| with(&option(0, n)));
    check("fields together", 100_000, |n| {
        let mut options: Vec<String> = (0..99).map(|i| option(i, 1000)).collect();
        options.extend([option(99, 999), option(100, n - 99_999)]);
        with(&options.join(","))
    });
    check("listed texts", 100_000, |n| {
        let texts = |n: usize| list((0..n).map(|i| format!(r#""{i}""#)));
        let values = format!(r#"[["f0",{}],["f1",{}]]"#, texts(50_000), texts(n - 50_000));
        yes(&format!(r#""facts":{},"values":{values}"#, pairs(2)))
    });
}

#[test]
fn sizes() {
    check("bytes of a text", 4096, |n| yes(&format!(r#""params":[["p","é{}"]]"#, "x".repeat(n - 2))));
    check("bytes of a key", 4096, |n| yes(&format!(r#""facts":[["{}","1"]]"#, "x".repeat(n))));
    check("steps", 10_000, |n| {
        let (each, more) = ((n - 2) / 3, (n - 2) % 3);
        let long = format!(r#"["is",{}["literal",0]{},["literal",0]]"#, r#"["abs","#.repeat(more), "]".repeat(more));
        let tests = [&vec![TRUE; each - 1].join(","), ",", &long].concat();
        request(&format!(r#"["yes_no",["and",{tests}]]"#), &format!(r#""literals":["1"],"options":[{YN}]"#))
    });
    let plain = yes(r#""facts":[]"#);
    check("bytes", BYTES, |n| format!("{plain}{}", " ".repeat(n - plain.len())));
}

/// A debug build is slow, so the time is only held to a limit with `--release`.
fn quick(what: &str, request: &str) -> Decision {
    let start = Instant::now();
    let decision = decide(request.as_bytes());
    let took = start.elapsed();
    println!("{what}: {took:?}, {:?}, {} KiB", decision.outcome, request.len() / 1024);
    assert!(cfg!(debug_assertions) || took.as_secs() < 5, "{what} took {took:?}");
    decision
}

#[test]
fn the_most_work() {
    let deep = "[".repeat(BYTES);
    assert_eq!(quick("only brackets", &deep).outcome, Outcome::BadInput);
    let objects = "{\"\":".repeat(BYTES / 4);
    assert_eq!(quick("only objects", &objects).outcome, Outcome::BadInput);

    // The longest numbers, and links that are all used: each cost has 38 digits, so every sum needs the wide arithmetic.
    let cost = |i: usize| format!("0.{:037}", 3 * i + 1);
    let links = list((0..40_000).map(|i| format!(r#"["{}","{}","{}"]"#, i / 200, i % 200, cost(i))));
    let route = r#"["yes_no",[">=",["path",["literal",0],["literal",1]],["literal",2]]]"#;
    let input = format!(r#""literals":["1","199","0"],"options":[{YN}],"links":{links}"#);
    assert_eq!(quick("a network of long costs", &request(route, &input)).outcome, Outcome::Ok);

    // Every step of the budget on sums of the longest fractions with the same bottom.
    let sum = (0..60).fold(r#"["field","a"]"#.to_owned(), |e, i| {
        format!(r#"["{}",["field","b"],{e}]"#, if i % 2 == 0 { "add" } else { "sub" })
    });
    let options = list(
        (0..1000)
            .map(|i| format!(r#"{{"id":"{i}","fields":[["a","0.{:038}"],["b","0.9{:037}"]]}}"#, 2 * i + 1, 4 * i + 7)),
    );
    let pick = format!(r#"["pick","max",[{sum}],null,null]"#);
    let decision = quick("long sums", &request(&pick, &format!(r#""options":{options}"#)));
    assert_eq!(decision.outcome, Outcome::OverBudget, "{decision:?}");

    // The longest texts, compared with each other until the budget is used up.
    let long = "aB ".repeat(1365);
    let same = [r#"["is",["literal",0],["literal",1]]"#; 3300].join(",");
    let options = list((0..100).map(|i| format!(r#"{{"id":"{i}"}}"#)));
    let input = format!(r#""literals":["{long}","{long}"],"options":{options}"#);
    let all = quick("long texts", &request(&format!(r#"["only",["and",{same}],null]"#), &input));
    assert_eq!(all.outcome, Outcome::OverBudget);

    // Many options, each compared with a listed field.
    let text = "ab ".repeat(100);
    let options = list((0..10_000).map(|i| format!(r#"{{"id":"{i}","fields":[["w","{text}"]]}}"#)));
    let test = r#"["is",["field","w"],["literal",0]]"#;
    let input = format!(r#""literals":["{text}"],"values":[["w",["{text}"]]],"options":{options}"#);
    let all = quick("ten thousand options", &request(&format!(r#"["only",{test},null]"#), &input));
    assert_eq!((all.outcome, all.picked.len()), (Outcome::Tie, 10_000));
    let both = format!(r#"["only",["and",{}],null]"#, [test; 8].join(","));
    assert_eq!(quick("past the budget", &request(&both, &input)).outcome, Outcome::OverBudget);
}

/// The budget counts one step for each part of the program, each node with a route to a goal and each link into it.
#[test]
fn budget() {
    let ask = |budget: u32| {
        let program = r#"["yes_no",["reaches",["literal",0],["literal",1]]]"#;
        let input = format!(
            r#""literals":["a","c"],"nodes":["a","b","c","d"],"links":[["a","b","1"],["b","c","1"],["c","d","1"]],"budget":{budget},"options":[{YN}]"#
        );
        decide(request(program, &input).as_bytes()).outcome
    };
    assert_eq!((ask(8), ask(7), ask(BUDGET)), (Outcome::Ok, Outcome::OverBudget, Outcome::Ok));
}
