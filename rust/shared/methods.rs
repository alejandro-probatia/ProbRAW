//! LibRaw's user_qual codes in ABI order. The two optional packs are
//! independent, and many current LibRaw builds include neither one.
pub const METHODS: [&str; 13] = [
    "linear",
    "vng",
    "ppg",
    "ahd",
    "dcb",
    "modified_ahd",
    "afd",
    "vcd",
    "vcd_modified_ahd",
    "lmmse",
    "amaze",
    "dht",
    "aahd",
];
pub fn supported(index: usize, flags: &serde_json::Value) -> bool {
    match index {
        5..=9 => flags["DEMOSAIC_PACK_GPL2"] == true,
        10 => flags["DEMOSAIC_PACK_GPL3"] == true,
        0..=4 | 11 | 12 => true,
        _ => false,
    }
}
