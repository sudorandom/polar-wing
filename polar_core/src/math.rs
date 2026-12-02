//! Fixed-point Q24.8 trigonometry, angle steering, and deterministic PRNG (zero floats, zero divisions).

pub const FP_SHIFT: i32 = 8;
pub const FP_ONE: i32 = 1 << FP_SHIFT;

/// 256-entry sine table scaled by 256 (`-256..=256`).
/// Angle `0` = right (+X), `64` = down (+Y), `128` = left (-X), `192` = up (-Y).
pub const SIN_LUT: [i16; 256] = [
    0, 6, 13, 19, 25, 31, 38, 44, 50, 56, 62, 68, 74, 80, 86, 92, 98, 104, 109, 115, 121, 126, 132,
    137, 142, 147, 152, 157, 162, 167, 172, 177, 181, 185, 190, 194, 198, 202, 206, 209, 213, 216,
    220, 223, 226, 229, 231, 234, 237, 239, 241, 243, 245, 247, 248, 250, 251, 252, 253, 254, 255,
    255, 256, 256, 256, 256, 256, 255, 255, 254, 253, 252, 251, 250, 248, 247, 245, 243, 241, 239,
    237, 234, 231, 229, 226, 223, 220, 216, 213, 209, 206, 202, 198, 194, 190, 185, 181, 177, 172,
    167, 162, 157, 152, 147, 142, 137, 132, 126, 121, 115, 109, 104, 98, 92, 86, 80, 74, 68, 62,
    56, 50, 44, 38, 31, 25, 19, 13, 6, 0, -6, -13, -19, -25, -31, -38, -44, -50, -56, -62, -68,
    -74, -80, -86, -92, -98, -104, -109, -115, -121, -126, -132, -137, -142, -147, -152, -157,
    -162, -167, -172, -177, -181, -185, -190, -194, -198, -202, -206, -209, -213, -216, -220, -223,
    -226, -229, -231, -234, -237, -239, -241, -243, -245, -247, -248, -250, -251, -252, -253, -254,
    -255, -255, -256, -256, -256, -256, -256, -255, -255, -254, -253, -252, -251, -250, -248, -247,
    -245, -243, -241, -239, -237, -234, -231, -229, -226, -223, -220, -216, -213, -209, -206, -202,
    -198, -194, -190, -185, -181, -177, -172, -167, -162, -157, -152, -147, -142, -137, -132, -126,
    -121, -115, -109, -104, -98, -92, -86, -80, -74, -68, -62, -56, -50, -44, -38, -31, -25, -19,
    -13, -6,
];

/// 33-entry octant `atan(i / 32)` mapped to `0..=32` (out of 256 for a full circle).
const ATAN_OCTANT: [u8; 33] = [
    0, 1, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 25, 26, 27,
    28, 29, 29, 30, 31, 31, 32,
];

#[inline]
pub const fn sin256(angle: u8) -> i32 {
    SIN_LUT[angle as usize] as i32
}

#[inline]
pub const fn cos256(angle: u8) -> i32 {
    SIN_LUT[angle.wrapping_add(64) as usize] as i32
}

/// Velocity vector `(vx_fp, vy_fp)` from `angle` (`0..=255`) and `speed_fp` (Q24.8).
#[inline]
pub const fn vec_from_angle(angle: u8, speed_fp: i32) -> (i32, i32) {
    let vx = (cos256(angle) * speed_fp) >> FP_SHIFT;
    let vy = (sin256(angle) * speed_fp) >> FP_SHIFT;
    (vx, vy)
}

/// Zero-division floor((num * 32) / den) for 0 <= num <= den (5 Thumb shift-subtract steps).
#[inline]
fn ratio_0_to_32(num: u32, den: u32) -> usize {
    if den == 0 || num == 0 {
        return 0;
    }
    if num >= den {
        return 32;
    }
    let mut rem = num;
    let mut q = 0usize;
    let mut bit = 16usize;
    while bit > 0 {
        rem <<= 1;
        if rem >= den {
            rem -= den;
            q |= bit;
        }
        bit >>= 1;
    }
    q
}

/// Fast zero-division integer `atan2(dy, dx)` returning `0..=255` (`0` = +X, `64` = +Y, `128` = -X, `192` = -Y).
pub fn atan2_u8(dx: i32, dy: i32) -> u8 {
    if dx == 0 && dy == 0 {
        return 64;
    }
    let ax = dx.unsigned_abs();
    let ay = dy.unsigned_abs();
    let oct_angle = if ax >= ay {
        ATAN_OCTANT[ratio_0_to_32(ay, ax)]
    } else {
        64 - ATAN_OCTANT[ratio_0_to_32(ax, ay)]
    };

    match (dx >= 0, dy >= 0) {
        (true, true) => oct_angle,
        (false, true) => 128u8.wrapping_sub(oct_angle),
        (false, false) => 128u8.wrapping_add(oct_angle),
        (true, false) => 256u16.wrapping_sub(oct_angle as u16) as u8,
    }
}

/// Shortest signed angular delta from `from` to `to` (`-128..=127`).
#[inline]
pub const fn angle_diff(from: u8, to: u8) -> i8 {
    to.wrapping_sub(from) as i8
}

/// Fast deterministic 32-bit xorshift PRNG.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct XorShift32 {
    state: u32,
}

impl XorShift32 {
    pub const fn new(seed: u32) -> Self {
        Self {
            state: if seed == 0 { 0xA3C5_9AC3 } else { seed },
        }
    }

    #[inline]
    pub fn next_u32(&mut self) -> u32 {
        let mut x = self.state;
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        self.state = x;
        x
    }

    #[inline]
    pub fn range_i32(&mut self, lo: i32, hi: i32) -> i32 {
        if hi <= lo {
            return lo;
        }
        let span = (hi - lo) as u32;
        lo + (self.next_u32() % span) as i32
    }
}
