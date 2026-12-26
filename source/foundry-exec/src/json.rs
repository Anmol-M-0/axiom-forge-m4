//! A strict JSON reader: no key twice, no text that is not Unicode, limited nesting. Section 5 of the language.

use std::collections::HashSet;

#[derive(Debug, Clone, PartialEq)]
pub enum Json {
    Null,
    Bool(bool),
    /// A whole number of at most 18 digits.
    Int(i64),
    /// Any other number. The language has no use for it, so only its presence is kept.
    OtherNumber,
    Str(String),
    Arr(Vec<Json>),
    Obj(Vec<(String, Json)>),
}

impl Json {
    pub fn get(&self, key: &str) -> Option<&Json> {
        match self {
            Json::Obj(pairs) => pairs.iter().find(|(k, _)| k == key).map(|(_, v)| v),
            _ => None,
        }
    }
    pub fn as_str(&self) -> Option<&str> {
        if let Json::Str(s) = self { Some(s) } else { None }
    }
    pub fn as_arr(&self) -> Option<&[Json]> {
        if let Json::Arr(a) = self { Some(a) } else { None }
    }
}

/// Reads one JSON document. `nest` is the deepest nesting of lists and objects allowed.
pub fn parse(bytes: &[u8], nest: usize) -> Result<Json, String> {
    let text = std::str::from_utf8(bytes).map_err(|_| "not UTF-8".to_owned())?;
    let mut p = Parser { text, at: 0, nest };
    let value = p.value(0)?;
    p.space();
    if p.at != text.len() {
        return p.fail("text after the document");
    }
    Ok(value)
}

struct Parser<'a> {
    text: &'a str,
    at: usize,
    nest: usize,
}

impl Parser<'_> {
    fn fail<T>(&self, why: &str) -> Result<T, String> {
        Err(format!("not JSON: {why} at byte {}", self.at))
    }
    fn peek(&self) -> Option<u8> {
        self.text.as_bytes().get(self.at).copied()
    }
    fn space(&mut self) {
        while matches!(self.peek(), Some(b' ' | b'\t' | b'\r' | b'\n')) {
            self.at += 1;
        }
    }
    fn eat(&mut self, token: &str) -> bool {
        let found = self.text.as_bytes()[self.at..].starts_with(token.as_bytes());
        if found {
            self.at += token.len();
        }
        found
    }

    fn value(&mut self, depth: usize) -> Result<Json, String> {
        self.space();
        match self.peek() {
            Some(b'"') => Ok(Json::Str(self.string()?)),
            Some(b'[') => {
                let mut items = Vec::new();
                self.series(depth, ']', |p| {
                    items.push(p.value(depth + 1)?);
                    Ok(())
                })?;
                Ok(Json::Arr(items))
            }
            Some(b'{') => {
                let mut pairs = Vec::new();
                self.series(depth, '}', |p| {
                    p.space();
                    let key = p.string()?;
                    p.space();
                    if !p.eat(":") {
                        return p.fail("':' expected");
                    }
                    pairs.push((key, p.value(depth + 1)?));
                    Ok(())
                })?;
                let names: HashSet<&str> = pairs.iter().map(|(k, _)| k.as_str()).collect();
                if names.len() < pairs.len() {
                    return self.fail("a key twice");
                }
                Ok(Json::Obj(pairs))
            }
            Some(b'-' | b'0'..=b'9') => self.number(),
            _ if self.eat("null") => Ok(Json::Null),
            _ if self.eat("true") => Ok(Json::Bool(true)),
            _ if self.eat("false") => Ok(Json::Bool(false)),
            _ => self.fail("a value expected"),
        }
    }

    /// The items of a list or object, separated by commas. `self.at` stands on the opening bracket.
    fn series(
        &mut self,
        depth: usize,
        close: char,
        mut item: impl FnMut(&mut Self) -> Result<(), String>,
    ) -> Result<(), String> {
        if depth >= self.nest {
            return self.fail("nested too deeply");
        }
        self.at += 1;
        let close = close.to_string();
        self.space();
        if self.eat(&close) {
            return Ok(());
        }
        loop {
            item(self)?;
            self.space();
            if self.eat(&close) {
                return Ok(());
            }
            if !self.eat(",") {
                return self.fail("',' or the end of the list expected");
            }
        }
    }

    fn digits(&mut self) -> usize {
        let from = self.at;
        while matches!(self.peek(), Some(b'0'..=b'9')) {
            self.at += 1;
        }
        self.at - from
    }

    fn number(&mut self) -> Result<Json, String> {
        let from = self.at;
        self.eat("-");
        let zero = self.peek() == Some(b'0');
        let whole = self.digits();
        if whole == 0 || zero && whole > 1 {
            return self.fail("a number");
        }
        let end = self.at;
        if self.eat(".") && self.digits() == 0 {
            return self.fail("digits after the point");
        }
        if self.eat("e") || self.eat("E") {
            let _ = self.eat("+") || self.eat("-");
            if self.digits() == 0 {
                return self.fail("digits in the exponent");
            }
        }
        if self.at == end && whole <= 18 {
            return self.text[from..end].parse().map(Json::Int).or_else(|_| self.fail("a number"));
        }
        Ok(Json::OtherNumber)
    }

    fn string(&mut self) -> Result<String, String> {
        if !self.eat("\"") {
            return self.fail("a text expected");
        }
        let mut out = String::new();
        loop {
            let Some(c) = self.text[self.at..].chars().next() else {
                return self.fail("a text without an end");
            };
            self.at += c.len_utf8();
            match c {
                '"' => return Ok(out),
                '\\' => out.push(self.escape()?),
                c if c < ' ' => return self.fail("a control character in a text"),
                c => out.push(c),
            }
        }
    }

    fn escape(&mut self) -> Result<char, String> {
        let Some(c) = self.peek() else { return self.fail("an escape") };
        self.at += 1;
        Ok(match c {
            b'"' => '"',
            b'\\' => '\\',
            b'/' => '/',
            b'b' => '\u{8}',
            b'f' => '\u{c}',
            b'n' => '\n',
            b'r' => '\r',
            b't' => '\t',
            b'u' => {
                let first = self.hex4()?;
                let mut units = vec![first];
                if (0xD800..0xDC00).contains(&first) && self.eat("\\u") {
                    units.push(self.hex4()?);
                }
                let mut chars = char::decode_utf16(units);
                match (chars.next(), chars.next()) {
                    (Some(Ok(c)), None) => c,
                    _ => return self.fail("half of a surrogate pair"),
                }
            }
            _ => return self.fail("an unknown escape"),
        })
    }

    fn hex4(&mut self) -> Result<u16, String> {
        let hex = self.text.as_bytes().get(self.at..self.at + 4);
        let Some(hex) = hex.filter(|h| h.iter().all(u8::is_ascii_hexdigit)) else {
            return self.fail("four hexadecimal digits expected");
        };
        self.at += 4;
        Ok(hex.iter().fold(0, |n, h| n * 16 + (*h as char).to_digit(16).unwrap_or(0) as u16))
    }
}

/// Writes a text as canonical JSON: only `"`, `\` and characters below U+0020 are escaped.
pub fn write_str(out: &mut String, text: &str) {
    out.push('"');
    for c in text.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            '\u{8}' => out.push_str("\\b"),
            '\u{c}' => out.push_str("\\f"),
            c if c < ' ' => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
}
