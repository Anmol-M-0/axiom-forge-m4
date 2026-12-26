use foundry_exec::{BYTES, Outcome, decide};
use std::io::{self, BufRead, Read, Write};
use std::process::ExitCode;

const HELP: &str = "foundry-exec: exact decisions from a written rule (M4 language 3.4)

  foundry-exec decide FILE     one request; the result goes to standard output, the reason for a stop to standard error
  foundry-exec decide -        the same, from standard input
  foundry-exec lines           one request per line in, one result per line out

Exit code of decide: 0 for Ok, Tie and NoneFeasible, 1 for any other outcome, 2 when the file cannot be read.";

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    let done = match args[..] {
        ["decide", path] => one(path),
        ["lines"] => lines().map(|()| ExitCode::SUCCESS),
        _ => {
            eprintln!("{HELP}");
            return ExitCode::from(2);
        }
    };
    done.unwrap_or_else(|error| {
        eprintln!("foundry-exec: {error}");
        ExitCode::from(2)
    })
}

fn one(path: &str) -> io::Result<ExitCode> {
    // One byte past the limit is enough to know that a request is too large.
    let most = BYTES as u64 + 1;
    let mut request = Vec::new();
    if path == "-" {
        io::stdin().lock().take(most).read_to_end(&mut request)?;
    } else {
        std::fs::File::open(path)?.take(most).read_to_end(&mut request)?;
    }
    let decision = decide(&request);
    println!("{}", decision.to_json());
    if let Some(reason) = &decision.reason {
        eprintln!("{:?}: {reason}", decision.outcome);
    }
    let decided = matches!(decision.outcome, Outcome::Ok | Outcome::Tie | Outcome::NoneFeasible);
    Ok(if decided { ExitCode::SUCCESS } else { ExitCode::from(1) })
}

fn lines() -> io::Result<()> {
    let (mut input, mut out) = (io::stdin().lock(), io::BufWriter::new(io::stdout().lock()));
    let mut line = Vec::new();
    while input.read_until(b'\n', &mut line)? > 0 {
        let request = line.strip_suffix(b"\n").unwrap_or(&line);
        writeln!(out, "{}", decide(request).to_json())?;
        line.clear();
    }
    out.flush()
}
