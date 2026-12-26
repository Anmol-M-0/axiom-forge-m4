//! The command itself: what it prints and its exit codes.

use foundry_exec::{BYTES, decide};
use std::io::Write;
use std::process::{Command, Output, Stdio};

const YES: &str = r#"{"language":"3.4","program":["yes_no",["is",["literal",0],["literal",0]]],"input":{"literals":["1"],"options":[{"id":"yes"},{"id":"no"}]}}"#;

fn run(args: &[&str], input: &[u8]) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_foundry-exec"))
        .args(args)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let mut stdin = child.stdin.take().unwrap();
    let input = input.to_vec();
    // From another thread, so that neither side waits for the other. The command may stop reading early.
    let writer = std::thread::spawn(move || drop(stdin.write_all(&input)));
    let output = child.wait_with_output().unwrap();
    writer.join().unwrap();
    output
}
fn text(bytes: &[u8]) -> &str {
    std::str::from_utf8(bytes).unwrap()
}

#[test]
fn a_decision_goes_to_standard_output() {
    let path = std::env::temp_dir().join(format!("foundry-exec-{}.json", std::process::id()));
    std::fs::write(&path, YES).unwrap();
    let from_file = run(&["decide", path.to_str().unwrap()], b"");
    std::fs::remove_file(&path).unwrap();
    for output in [from_file, run(&["decide", "-"], YES.as_bytes())] {
        assert_eq!(output.status.code(), Some(0));
        assert_eq!(text(&output.stdout), format!("{}\n", decide(YES.as_bytes()).to_json()));
        assert!(text(&output.stdout).contains(r#""yes""#));
        assert_eq!(text(&output.stderr), "");
    }
}

#[test]
fn a_stop_has_its_own_exit_code_and_a_reason() {
    let output = run(&["decide", "-"], b"{}");
    assert_eq!(output.status.code(), Some(1));
    assert_eq!(text(&output.stdout), format!("{}\n", decide(b"{}").to_json()));
    assert!(!output.stderr.is_empty());
}

#[test]
fn a_request_of_the_largest_size_is_read_whole() {
    let mut request = YES.as_bytes().to_vec();
    request.resize(BYTES, b' ');
    assert_eq!(run(&["decide", "-"], &request).status.code(), Some(0));
    request.push(b' ');
    let output = run(&["decide", "-"], &request);
    assert_eq!(output.status.code(), Some(1));
    assert!(text(&output.stdout).contains("TooLarge"), "{output:?}");
}

#[test]
fn one_result_for_each_line() {
    let output = run(&["lines"], format!("{YES}\n{{}}\n\n{YES}").as_bytes());
    let expected: String =
        [YES, "{}", "", YES].iter().map(|r| decide(r.as_bytes()).to_json().to_string() + "\n").collect();
    assert_eq!((output.status.code(), text(&output.stdout)), (Some(0), &expected[..]));
}

#[test]
fn wrong_use_and_unreadable_files() {
    for args in [&[][..], &["decide"], &["decide", "a", "b"], &["other"], &["decide", "/no/such/file"]] {
        let output = run(args, b"");
        assert_eq!((output.status.code(), text(&output.stdout)), (Some(2), ""));
        assert!(!output.stderr.is_empty());
    }
}
