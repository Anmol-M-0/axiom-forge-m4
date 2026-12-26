//! Exact fractions. Every result has a top and bottom of at most 2^127-1; the work in between never needs more
//! than 256 bits (section 2 of the language has the bound).

use std::cmp::Ordering;

const MAX: u128 = i128::MAX as u128;

/// The result, in lowest terms, is outside the range.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Overflow;

/// An unsigned 256-bit whole number, for the work between two fractions.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
struct Wide {
    hi: u128,
    lo: u128,
}

impl Wide {
    fn from(n: u128) -> Self {
        Wide { hi: 0, lo: n }
    }
    fn mul(a: u128, b: u128) -> Self {
        const LOW: u128 = u64::MAX as u128;
        let (a1, a0, b1, b0) = (a >> 64, a & LOW, b >> 64, b & LOW);
        let low = a0 * b0;
        let mid = a1 * b0 + (low >> 64);
        let mid2 = a0 * b1 + (mid & LOW);
        Wide { hi: a1 * b1 + (mid >> 64) + (mid2 >> 64), lo: (mid2 << 64) | (low & LOW) }
    }
    fn add(self, o: Self) -> Self {
        let (lo, carry) = self.lo.overflowing_add(o.lo);
        Wide { hi: self.hi + o.hi + u128::from(carry), lo }
    }
    fn sub(self, o: Self) -> Self {
        let (lo, borrow) = self.lo.overflowing_sub(o.lo);
        Wide { hi: self.hi - o.hi - u128::from(borrow), lo }
    }
    /// Quotient and remainder. `d` is from 1 to 2^127, so a remainder can be doubled.
    fn div_rem(self, d: u128) -> (Self, u128) {
        if self.hi == 0 {
            return (Wide::from(self.lo / d), self.lo % d);
        }
        let (mut quotient, mut rest) = (Wide { hi: self.hi / d, lo: 0 }, self.hi % d);
        for bit in (0..128).rev() {
            rest = (rest << 1) | ((self.lo >> bit) & 1);
            if rest >= d {
                rest -= d;
                quotient.lo |= 1 << bit;
            }
        }
        (quotient, rest)
    }
    fn times10_plus(self, digit: u128) -> Self {
        let low = Wide::mul(self.lo, 10);
        Wide { hi: self.hi * 10 + low.hi, lo: low.lo }.add(Wide::from(digit))
    }
    fn fit(self) -> Result<i128, Overflow> {
        if self.hi == 0 && self.lo <= MAX { Ok(self.lo as i128) } else { Err(Overflow) }
    }
}

fn gcd(mut a: u128, mut b: u128) -> u128 {
    while b != 0 {
        (a, b) = (b, a % b);
    }
    a
}

/// A fraction in lowest terms, with a bottom above 0.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Frac {
    n: i128,
    d: i128,
}

fn signed(negative: bool, n: Wide, d: Wide) -> Result<Frac, Overflow> {
    let n = n.fit()?;
    Ok(Frac { n: if negative { -n } else { n }, d: d.fit()? })
}

impl Frac {
    pub const ZERO: Frac = Frac { n: 0, d: 1 };

    pub fn whole(n: i64) -> Self {
        Frac { n: i128::from(n), d: 1 }
    }
    pub fn is_zero(self) -> bool {
        self.n == 0
    }
    pub fn is_negative(self) -> bool {
        self.n < 0
    }
    pub fn neg(self) -> Self {
        Frac { n: -self.n, d: self.d }
    }
    pub fn abs(self) -> Self {
        Frac { n: self.n.abs(), d: self.d }
    }
    fn top(self) -> u128 {
        self.n.unsigned_abs()
    }
    fn bottom(self) -> u128 {
        self.d.unsigned_abs()
    }

    pub fn add(self, o: Self) -> Result<Self, Overflow> {
        let g = gcd(self.bottom(), o.bottom());
        let (d1, d2) = (self.bottom() / g, o.bottom() / g);
        let (a, b) = (Wide::mul(self.top(), d2), Wide::mul(o.top(), d1));
        let (negative, sum) = if self.is_negative() == o.is_negative() {
            (self.is_negative(), a.add(b))
        } else if a >= b {
            (self.is_negative(), a.sub(b))
        } else {
            (o.is_negative(), b.sub(a))
        };
        // Only a factor of g can still be common to top and bottom.
        let shared = gcd(sum.div_rem(g).1, g);
        signed(negative, sum.div_rem(shared).0, Wide::mul(d1, o.bottom() / shared))
    }
    pub fn sub(self, o: Self) -> Result<Self, Overflow> {
        self.add(o.neg())
    }
    pub fn mul(self, o: Self) -> Result<Self, Overflow> {
        let (g1, g2) = (gcd(self.top(), o.bottom()), gcd(o.top(), self.bottom()));
        signed(
            self.is_negative() != o.is_negative(),
            Wide::mul(self.top() / g1, o.top() / g2),
            Wide::mul(self.bottom() / g2, o.bottom() / g1),
        )
    }
    /// `None` when `o` is 0.
    pub fn div(self, o: Self) -> Option<Result<Self, Overflow>> {
        let flipped = Frac { n: if o.n < 0 { -o.d } else { o.d }, d: o.n.abs() };
        (o.n != 0).then(|| self.mul(flipped))
    }

    /// Reads digits with an optional point, such as `12.50`, without sign or commas. `Err` when more than 76 digits
    /// are left after the zeros at the end of the decimal part, or when the fraction does not fit.
    pub fn from_digits(whole: &str, decimals: &str) -> Result<Self, Overflow> {
        let decimals = decimals.trim_end_matches('0');
        if whole.len() + decimals.len() > 76 {
            return Err(Overflow);
        }
        let mut n =
            whole.bytes().chain(decimals.bytes()).fold(Wide::from(0), |n, b| n.times10_plus(u128::from(b - b'0')));
        let mut d = Wide::from(1);
        for prime in [2, 5] {
            for _ in 0..decimals.len() {
                match n.div_rem(prime) {
                    (q, 0) => n = q,
                    _ => d = Wide { hi: d.hi * prime + Wide::mul(d.lo, prime).hi, lo: Wide::mul(d.lo, prime).lo },
                }
            }
        }
        signed(false, n, d)
    }
}

impl Ord for Frac {
    fn cmp(&self, o: &Self) -> Ordering {
        match (self.is_negative(), o.is_negative()) {
            (false, true) => Ordering::Greater,
            (true, false) => Ordering::Less,
            (negative, _) => {
                let order = Wide::mul(self.top(), o.bottom()).cmp(&Wide::mul(o.top(), self.bottom()));
                if negative { order.reverse() } else { order }
            }
        }
    }
}
impl PartialOrd for Frac {
    fn partial_cmp(&self, o: &Self) -> Option<Ordering> {
        Some(self.cmp(o))
    }
}
impl std::fmt::Display for Frac {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        if self.d == 1 { write!(f, "{}", self.n) } else { write!(f, "{}/{}", self.n, self.d) }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const TOP: i128 = i128::MAX;
    fn f(n: i128, d: i128) -> Frac {
        Frac { n, d }
    }

    #[test]
    fn at_the_edges() {
        let (one, top) = (f(1, 1), f(TOP, 1));
        assert_eq!(top.add(one), Err(Overflow));
        assert_eq!(top.neg().sub(one), Err(Overflow));
        assert_eq!(top.sub(top), Ok(Frac::ZERO));
        assert_eq!(top.mul(f(1, TOP)), Ok(one));
        assert_eq!(top.mul(top), Err(Overflow));
        assert_eq!(f(1, TOP).mul(f(1, 2)), Err(Overflow));
        assert_eq!(f(1, TOP).add(f(1, TOP - 1)), Err(Overflow));
        assert_eq!(f(TOP, 2).add(f(TOP, 2)), Ok(top));
        assert_eq!(f(TOP - 1, TOP).add(f(1, TOP)), Ok(one));
        assert_eq!(top.div(top.neg()), Some(Ok(f(-1, 1))));
        assert_eq!(one.div(top.neg()), Some(Ok(f(-1, TOP))));
        assert_eq!(one.div(Frac::ZERO), None);
        assert_eq!(f(1, TOP).cmp(&f(1, TOP - 1)), Ordering::Less);
        assert_eq!(f(-1, TOP).cmp(&f(-1, TOP - 1)), Ordering::Greater);
        assert_eq!(f(TOP - 1, TOP).cmp(&f(TOP - 2, TOP - 1)), Ordering::Greater);
    }

    /// Long division against its own definition, over patterns of bits that carry and borrow.
    #[test]
    fn wide_division() {
        let mut seed = 1u128;
        let mut next = || {
            seed = seed.wrapping_mul(0x2360_ED05_1FC6_5DA4_4385_DF64_9FCC_F645).wrapping_add(0x5851_F42D_4C95_7F2D);
            let bits = (seed >> 100) as u32 % 127;
            if (seed >> 90) & 1 == 0 { (seed ^ (seed << 64)) >> (bits + 1) } else { (1 << 127) >> bits }
        };
        for _ in 0..20_000 {
            let (a, b, d) = (next(), next(), next().max(1));
            let product = Wide::mul(a, b);
            assert_eq!(product.div_rem(b.max(1)), if b == 0 { (Wide::from(0), 0) } else { (Wide::from(a), 0) });
            let (q, r) = product.div_rem(d);
            assert!(r < d);
            // q * d + r == a * b
            let high = Wide::mul(q.hi, d);
            assert_eq!(high.hi, 0);
            assert_eq!(Wide::mul(q.lo, d).add(Wide { hi: high.lo, lo: 0 }).add(Wide::from(r)), product);
            let sum = product.add(Wide::from(d));
            assert_eq!(sum.sub(product), Wide::from(d));
        }
    }

    #[test]
    fn a_bottom_past_128_bits_never_looks_small() {
        // 1 over a power of ten, or over a power of two or five, with every number of decimals.
        for places in 39..=76 {
            assert_eq!(Frac::from_digits("0", &format!("{}1", "0".repeat(places - 1))), Err(Overflow), "{places}");
            assert_eq!(Frac::from_digits("0", &format!("{}2", "0".repeat(places - 1))), Err(Overflow), "{places}");
            assert_eq!(Frac::from_digits("0", &format!("{}5", "0".repeat(places - 1))), Err(Overflow), "{places}");
        }
    }

    #[test]
    fn long_decimals() {
        let one = Ok(f(1, 1));
        assert_eq!(Frac::from_digits("1", &"0".repeat(100)), one);
        let ten38 = 10i128.pow(38);
        assert_eq!(Frac::from_digits("0", &"9".repeat(38)), Ok(f(ten38 - 1, ten38)));
        assert_eq!(Frac::from_digits("0", &"9".repeat(39)), Err(Overflow));
        // 5^75 / 10^75 has 76 digits with the 0 in front, more than 128 bits, and is 1 / 2^75.
        let half = "26469779601696885595885078146238811314105987548828125";
        assert_eq!(Frac::from_digits("0", &format!("{half:0>75}")), Ok(f(1, 1 << 75)));
        assert_eq!(
            Frac::from_digits("0", &format!("{:0>76}", "132348898008484427979425390731194056570529937744140625")),
            Err(Overflow)
        );
    }
}
