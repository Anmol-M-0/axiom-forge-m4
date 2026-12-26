use anyhow::{bail, Context, Result};
use serde_json::Value;

use crate::constants::{
    AST_FEATURES, MAX_DIGITS, MAX_NODES, NODE_FEATURES, OPERATORS,
};

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum AstNode {
    Number(u64),
    Operation { op: String, args: Vec<AstNode> },
}

impl AstNode {
    pub fn from_json(value: &Value) -> Result<Self> {
        if let Some(number) = value.as_u64() {
            return Ok(Self::Number(number));
        }
        let values = value.as_array().context("AST node must be an integer or array")?;
        if values.is_empty() {
            bail!("empty AST node");
        }
        let op = values[0].as_str().context("AST operator must be a string")?.to_owned();
        if !OPERATORS.contains(&op.as_str()) {
            bail!("unsupported number-theory operator: {op}");
        }
        let args = values[1..]
            .iter()
            .map(Self::from_json)
            .collect::<Result<Vec<_>>>()?;
        let arity_ok = match op.as_str() {
            "GCD" | "LCM" | "COPRIME" | "DIVIDES" => args.len() == 2,
            "PHI" | "TAU" | "SIGMA" | "OMEGA" | "BIGOMEGA" | "ISPRIME" => args.len() == 1,
            _ => false,
        };
        if !arity_ok {
            bail!("invalid arity for {op}: {}", args.len());
        }
        Ok(Self::Operation { op, args })
    }

    pub fn render(&self) -> String {
        match self {
            AstNode::Number(n) => n.to_string(),
            AstNode::Operation { op, args } => format!(
                "{}({})",
                op,
                args.iter().map(Self::render).collect::<Vec<_>>().join(",")
            ),
        }
    }

    /// Number of operation nodes on the longest root-to-leaf path.
    pub fn operation_depth(&self) -> usize {
        match self {
            AstNode::Number(_) => 0,
            AstNode::Operation { args, .. } => {
                1 + args.iter().map(Self::operation_depth).max().unwrap_or(0)
            }
        }
    }

    pub fn root_operator(&self) -> Option<&str> {
        match self {
            AstNode::Number(_) => None,
            AstNode::Operation { op, .. } => Some(op.as_str()),
        }
    }

    /// Canonical operator-tree template with all numeric leaves abstracted.
    /// This provides a data-free family key for per-template evaluation.
    pub fn template_skeleton(&self) -> String {
        match self {
            AstNode::Number(_) => "N".to_owned(),
            AstNode::Operation { op, args } => format!(
                "{}({})",
                op,
                args.iter().map(Self::template_skeleton).collect::<Vec<_>>().join(",")
            ),
        }
    }
}

pub fn gcd(mut a: u64, mut b: u64) -> u64 {
    while b != 0 {
        let r = a % b;
        a = b;
        b = r;
    }
    a
}

pub fn factorization(mut n: u64) -> Result<Vec<u64>> {
    if n == 0 {
        bail!("prime factorization requires n >= 1");
    }
    let mut factors = Vec::new();
    let mut d = 2u64;
    while d <= n / d {
        while n % d == 0 {
            factors.push(d);
            n /= d;
        }
        d = if d == 2 { 3 } else { d + 2 };
    }
    if n > 1 {
        factors.push(n);
    }
    Ok(factors)
}

pub fn is_prime(n: u64) -> bool {
    if n < 2 { return false; }
    if n == 2 { return true; }
    if n % 2 == 0 { return false; }
    let mut d = 3u64;
    while d <= n / d {
        if n % d == 0 { return false; }
        d += 2;
    }
    true
}

fn tau(n: u64) -> Result<u64> {
    let factors = factorization(n)?;
    let mut result = 1u64;
    let mut i = 0;
    while i < factors.len() {
        let p = factors[i];
        let mut exponent = 0u64;
        while i < factors.len() && factors[i] == p {
            exponent += 1;
            i += 1;
        }
        result = result.checked_mul(exponent + 1).context("tau overflow")?;
    }
    Ok(result)
}

fn phi(n: u64) -> Result<u64> {
    if n == 0 { bail!("phi requires n >= 1"); }
    let factors = factorization(n)?;
    let mut result = n;
    let mut previous = 0;
    for p in factors {
        if p != previous {
            result -= result / p;
            previous = p;
        }
    }
    Ok(result)
}

fn sigma(n: u64) -> Result<u64> {
    if n == 0 { bail!("sigma requires n >= 1"); }
    let mut total = 0u64;
    let mut d = 1u64;
    while d <= n / d {
        if n % d == 0 {
            total = total.checked_add(d).context("sigma overflow")?;
            let other = n / d;
            if other != d {
                total = total.checked_add(other).context("sigma overflow")?;
            }
        }
        d += 1;
    }
    Ok(total)
}

pub fn evaluate(node: &AstNode) -> Result<u64> {
    match node {
        AstNode::Number(n) => Ok(*n),
        AstNode::Operation { op, args } => {
            let values = args.iter().map(evaluate).collect::<Result<Vec<_>>>()?;
            match (op.as_str(), values.as_slice()) {
                ("GCD", [a, b]) => Ok(gcd(*a, *b)),
                ("LCM", [a, b]) => {
                    if *a == 0 || *b == 0 { return Ok(0); }
                    (a / gcd(*a, *b)).checked_mul(*b).context("lcm overflow")
                }
                ("COPRIME", [a, b]) => Ok(u64::from(gcd(*a, *b) == 1)),
                ("DIVIDES", [divisor, value]) => {
                    if *divisor == 0 { bail!("zero is not a divisor"); }
                    Ok(u64::from(value % divisor == 0))
                }
                ("PHI", [n]) => phi(*n),
                ("TAU", [n]) => tau(*n),
                ("SIGMA", [n]) => sigma(*n),
                ("OMEGA", [n]) => Ok(factorization(*n)?.into_iter().collect::<std::collections::BTreeSet<_>>().len() as u64),
                ("BIGOMEGA", [n]) => Ok(factorization(*n)?.len() as u64),
                ("ISPRIME", [n]) => Ok(u64::from(is_prime(*n))),
                _ => bail!("unsupported operator/arity: {op}/{}", values.len()),
            }
        }
    }
}

#[derive(Debug, Clone)]
pub struct EncodedAst {
    /// Model-visible features only. No oracle answer is included in this vector.
    pub features: Vec<f32>,
    /// Exact target computed independently by the deterministic Rust oracle.
    pub root_value: u64,
    /// Exact values for non-root operation nodes, aligned to preorder AST slots.
    pub trace_values: Vec<Option<u64>>,
    pub node_count: usize,
}

fn write_node_features(
    node: &AstNode,
    depth: usize,
    role: usize,
    features: &mut [f32],
    node_count: &mut usize,
) -> Result<()> {
    if *node_count >= MAX_NODES {
        bail!("AST exceeds MAX_NODES={MAX_NODES}");
    }
    let slot = *node_count;
    *node_count += 1;
    let base = slot * NODE_FEATURES;
    match node {
        AstNode::Number(value) => {
            features[base + 10] = 1.0; // leaf flag
            let digits = value.to_string();
            if digits.len() > MAX_DIGITS { bail!("numeric leaf exceeds {MAX_DIGITS} digits"); }
            for (position, ch) in digits.chars().rev().enumerate() {
                let digit = ch.to_digit(10).context("invalid decimal digit")? as usize;
                let digit_base = base + 11 + position * 10;
                features[digit_base + digit] = 1.0;
            }
            let magnitude_index = base + 11 + MAX_DIGITS * 10;
            features[magnitude_index] = ((*value as f64 + 1.0).ln() / (u64::MAX as f64).ln()) as f32;
            features[magnitude_index + 1] = depth.min(16) as f32 / 16.0;
            features[magnitude_index + 2 + role.min(2)] = 1.0;
            features[magnitude_index + 5] = 1.0;
        }
        AstNode::Operation { op, args } => {
            let op_index = OPERATORS.iter().position(|candidate| *candidate == op).context("unknown op")?;
            features[base + op_index] = 1.0;
            let magnitude_index = base + 11 + MAX_DIGITS * 10;
            features[magnitude_index + 1] = depth.min(16) as f32 / 16.0;
            features[magnitude_index + 2 + role.min(2)] = 1.0;
            features[magnitude_index + 5] = 1.0;
            for (index, child) in args.iter().enumerate() {
                write_node_features(child, depth + 1, index + 1, features, node_count)?;
            }
        }
    }
    Ok(())
}

fn write_intermediate_targets(
    node: &AstNode,
    is_root: bool,
    trace_values: &mut [Option<u64>],
    node_count: &mut usize,
) -> Result<()> {
    let slot = *node_count;
    *node_count += 1;
    if let AstNode::Operation { args, .. } = node {
        if !is_root {
            trace_values[slot] = Some(evaluate(node)?);
        }
        for child in args {
            write_intermediate_targets(child, false, trace_values, node_count)?;
        }
    }
    Ok(())
}

/// Construct the model-visible AST representation without computing or exposing targets.
pub fn encode_ast_features(node: &AstNode) -> Result<Vec<f32>> {
    let mut features = vec![0.0f32; AST_FEATURES];
    let mut node_count = 0usize;
    write_node_features(node, 0, 0, &mut features, &mut node_count)?;
    Ok(features)
}

/// Construct training-only supervision using an independent deterministic oracle.
pub fn encode_ast(node: &AstNode) -> Result<EncodedAst> {
    let features = encode_ast_features(node)?;
    let root_value = evaluate(node)?;
    let mut trace_values = vec![None; MAX_NODES];
    let mut visited = 0usize;
    write_intermediate_targets(node, true, &mut trace_values, &mut visited)?;
    if visited > MAX_NODES {
        bail!("AST exceeds MAX_NODES={MAX_NODES}");
    }
    Ok(EncodedAst { features, root_value, trace_values, node_count: visited })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn exact_oracle_primitives() {
        assert_eq!(evaluate(&AstNode::from_json(&json!(["GCD", 84, 126])).unwrap()).unwrap(), 42);
        assert_eq!(evaluate(&AstNode::from_json(&json!(["LCM", 12, 18])).unwrap()).unwrap(), 36);
        assert_eq!(evaluate(&AstNode::from_json(&json!(["PHI", 36])).unwrap()).unwrap(), 12);
        assert_eq!(evaluate(&AstNode::from_json(&json!(["TAU", 36])).unwrap()).unwrap(), 9);
        assert_eq!(evaluate(&AstNode::from_json(&json!(["SIGMA", 6])).unwrap()).unwrap(), 12);
        assert_eq!(evaluate(&AstNode::from_json(&json!(["OMEGA", 72])).unwrap()).unwrap(), 2);
        assert_eq!(evaluate(&AstNode::from_json(&json!(["BIGOMEGA", 72])).unwrap()).unwrap(), 5);
    }

    #[test]
    fn AST_encoding_does_not_need_target_label() {
        let ast = AstNode::from_json(&json!(["PHI", ["GCD", 12, 18]])).unwrap();
        let encoded = encode_ast(&ast).unwrap();
        assert_eq!(encoded.root_value, 2); // phi(gcd(12, 18)) = phi(6) = 2
        assert_eq!(encoded.trace_values[1], Some(6));
        assert_eq!(encoded.node_count, 4);
        assert_eq!(encoded.features.len(), AST_FEATURES);
        assert_eq!(encode_ast_features(&ast).unwrap(), encoded.features);
        // The 12 leaf has separate one-hot features for the units and tens digits.
        let leaf_base = 2 * NODE_FEATURES;
        assert_eq!(encoded.features[leaf_base + 11 + 0 * 10 + 2], 1.0);
        assert_eq!(encoded.features[leaf_base + 11 + 1 * 10 + 1], 1.0);
    }

    #[test]
    fn AST_depth_and_root_operator_match_expression_structure() {
        let ast = AstNode::from_json(&json!(["PHI", ["GCD", ["LCM", 12, 18], 6]])).unwrap();
        assert_eq!(ast.root_operator(), Some("PHI"));
        assert_eq!(ast.operation_depth(), 3);
    }

    #[test]
    fn factorization_of_one_is_empty_and_prime_is_unique() {
        assert!(factorization(1).unwrap().is_empty());
        assert_eq!(factorization(84).unwrap(), vec![2, 2, 3, 7]);
        assert!(is_prime(997));
        assert!(!is_prime(1));
    }
}
