//! Fixed, versioned representation dimensions for the M1b AST experiment.

pub const OPERATORS: [&str; 10] = [
    "GCD", "LCM", "COPRIME", "DIVIDES", "PHI", "TAU", "SIGMA", "OMEGA",
    "BIGOMEGA", "ISPRIME",
];

pub const MAX_NODES: usize = 15;
pub const MAX_DIGITS: usize = 20; // full u64 decimal range
pub const OUTPUT_STEPS: usize = MAX_DIGITS + 1; // digits followed by EOS
pub const DIGIT_CLASSES: usize = 12; // 0..9, EOS=10, PAD=11
pub const PREFIX_CLASSES: usize = 13; // 0..9, EOS=10, PAD=11, BOS=12
pub const EOS_ID: i32 = 10;
pub const PAD_ID: i32 = 11;
pub const BOS_ID: i32 = 12;

// Per AST node: 10 operator flags, leaf flag, 20 positions x 10-way digit one-hot,
// log magnitude, depth, three child-role flags, active flag.
pub const DIGIT_FEATURES: usize = 10;
pub const NODE_FEATURES: usize = 10 + 1 + MAX_DIGITS * DIGIT_FEATURES + 1 + 1 + 3 + 1;
pub const AST_FEATURES: usize = MAX_NODES * NODE_FEATURES;
pub const PREFIX_FEATURES: usize = OUTPUT_STEPS * PREFIX_CLASSES;
pub const TRACE_TARGETS: usize = MAX_NODES * MAX_DIGITS;
pub const TRACE_LOGITS: usize = TRACE_TARGETS * DIGIT_CLASSES;

pub const HIDDEN_SIZE: usize = 256;
pub const DECODER_HIDDEN_SIZE: usize = 192;
