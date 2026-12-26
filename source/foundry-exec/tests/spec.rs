//! Every case of the language's specification. `tests/spec/` holds copies of the files in `docs/spec/`.

#[allow(dead_code)]
#[path = "../src/json.rs"]
mod json;

use foundry_exec::{LANGUAGE, decide};
use json::{Json, parse, write_str};

fn load(text: &str, key: &str) -> Vec<Json> {
    let file = parse(text.as_bytes(), 200).unwrap();
    assert_eq!(file.get("language").and_then(Json::as_str), Some(LANGUAGE));
    file.get(key).and_then(Json::as_arr).unwrap().to_vec()
}

fn write(out: &mut String, j: &Json) {
    let series = |out: &mut String, i: usize| out.push_str(if i > 0 { "," } else { "" });
    match j {
        Json::Null => out.push_str("null"),
        Json::Bool(b) => out.push_str(&b.to_string()),
        Json::Int(n) => out.push_str(&n.to_string()),
        Json::OtherNumber => out.push_str("0.5"),
        Json::Str(s) => write_str(out, s),
        Json::Arr(items) => {
            out.push('[');
            for (i, item) in items.iter().enumerate() {
                series(out, i);
                write(out, item);
            }
            out.push(']');
        }
        Json::Obj(pairs) => {
            out.push('{');
            for (i, (key, value)) in pairs.iter().enumerate() {
                series(out, i);
                write_str(out, key);
                out.push(':');
                write(out, value);
            }
            out.push('}');
        }
    }
}

/// What differs from the expected result, if anything.
fn differs(case: &Json, request: &[u8]) -> Option<String> {
    let name = case.get("name").and_then(Json::as_str).unwrap();
    let decision = decide(request);
    let raw = decision.to_json();
    let result = parse(raw.as_bytes(), 10).unwrap();
    let Some(Json::Obj(expected)) = case.get("expect") else { panic!("{name}: nothing expected") };
    let same = |(key, value): &(String, Json)| match key.as_str() {
        "raw" => value.as_str() == Some(&raw),
        // The order of the excluded options is part of the result, so pairs are compared as they stand.
        key => result.get(key) == Some(value),
    };
    (!expected.iter().all(same)).then(|| format!("{name}: {raw} {:?}", decision.reason))
}

#[test]
fn cases() {
    let cases = load(include_str!("spec/cases.json"), "cases");
    assert!(cases.len() >= 490);
    let wrong: Vec<String> = cases
        .iter()
        .filter_map(|case| {
            let mut request = format!("{{\"language\":\"{LANGUAGE}\",\"program\":");
            write(&mut request, case.get("program").unwrap());
            request.push_str(",\"input\":");
            write(&mut request, case.get("input").unwrap());
            request.push('}');
            differs(case, request.as_bytes())
        })
        .collect();
    assert!(wrong.is_empty(), "{} differ:\n{}", wrong.len(), wrong.join("\n"));
}

#[test]
fn requests() {
    let requests = load(include_str!("spec/requests.json"), "requests");
    assert!(requests.len() >= 69);
    let wrong: Vec<String> = requests
        .iter()
        .filter_map(|r| {
            let text = |key| r.get(key).and_then(Json::as_str);
            let request = match (text("text"), text("hex")) {
                (Some(text), _) => text.as_bytes().to_vec(),
                (_, Some(hex)) => {
                    (0..hex.len()).step_by(2).map(|i| u8::from_str_radix(&hex[i..i + 2], 16).unwrap()).collect()
                }
                _ => panic!("a request without text"),
            };
            differs(r, &request)
        })
        .collect();
    assert!(wrong.is_empty(), "{} differ:\n{}", wrong.len(), wrong.join("\n"));
}

/// When this package sits next to the specification, the copies must be the same files.
#[test]
fn copies_are_current() {
    let docs = concat!(env!("CARGO_MANIFEST_DIR"), "/../llm-foundry-M4-design/docs/spec/");
    for (name, copy) in
        [("cases.json", include_str!("spec/cases.json")), ("requests.json", include_str!("spec/requests.json"))]
    {
        if let Ok(original) = std::fs::read_to_string(format!("{docs}{name}")) {
            assert!(original == copy, "tests/spec/{name} is out of date");
        }
    }
}
