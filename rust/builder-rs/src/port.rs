//! Identity of ArgyllCMS profiles and cache entries in probraw.profile.builder.
#![forbid(unsafe_code)]
use serde_json::json;
use sha2::{Digest, Sha256};
use std::fmt::Write;

fn space(c: char) -> bool {
    c.is_whitespace() || ('\u{001c}'..='\u{001f}').contains(&c)
}

/// Precedence matches _build_profile_with_argyll and _argyll_profile_model.
pub fn colprof_args(args: &[String], environment: &str) -> Vec<String> {
    if !args.is_empty() {
        return args.to_owned();
    }
    let env = environment
        .split(space)
        .filter(|s| !s.is_empty())
        .map(str::to_owned)
        .collect::<Vec<_>>();
    if env.is_empty() {
        ["-qm", "-al", "-u", "-R"].map(str::to_owned).to_vec()
    } else {
        env
    }
}

pub fn profile_model(args: Vec<String>, environment: String) -> Result<Vec<String>, String> {
    for flag in colprof_args(&args, &environment) {
        let model = match flag.as_str() {
            "-as" => "argyll_shaper_matrix",
            "-ag" => "argyll_gamma_matrix",
            "-am" => "argyll_matrix",
            "-al" => "argyll_lab_clut",
            "-ax" => "argyll_xyz_clut",
            _ => continue,
        };
        return Ok(vec![model.into(), flag]);
    }
    Ok(vec!["argyll_custom".into(), String::new()])
}

pub fn cache_enabled(value: String) -> Result<bool, String> {
    Ok(!matches!(
        value.trim_matches(space).to_lowercase().as_str(),
        "0" | "false" | "no" | "off"
    ))
}

pub fn cache_key(
    fingerprint: String,
    args: Vec<String>,
    measured: Vec<f64>,
    lab: Vec<f64>,
    ids: Vec<String>,
    description: String,
) -> Result<String, String> {
    for n in [measured.len(), lab.len()] {
        if !n.is_multiple_of(3) {
            return Err(format!(
                "ValueError: cannot reshape array of size {n} into shape (3)"
            ));
        }
    }
    // This map has no nested objects. Keep its keys in Python sort_keys order.
    let payload = json!({"args":args,"description":description,
                       "measured_shape":[measured.len()/3,3],"patch_ids":ids,
                       "reference_shape":[lab.len()/3,3],"schema":"colprof-cache-v3-xyz-rgb","tool":fingerprint});
    let mut ascii = String::new();
    for unit in payload.to_string().encode_utf16() {
        if unit < 127 {
            ascii.push(unit as u8 as char)
        } else {
            let _ = write!(ascii, "\\u{unit:04x}");
        }
    }
    let mut digest = Sha256::new();
    digest.update(ascii.as_bytes());
    for value in measured.into_iter().chain(lab) {
        digest.update(value.to_ne_bytes());
    }
    Ok(format!("{:x}", digest.finalize()))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn flags_respect_precedence_and_order() {
        assert_eq!(
            profile_model(vec!["-q".into(), "-ag".into(), "-ax".into()], "-am".into()).unwrap(),
            ["argyll_gamma_matrix", "-ag"]
        );
        assert_eq!(
            profile_model(vec![], "".into()).unwrap(),
            ["argyll_lab_clut", "-al"]
        );
        assert!(!cache_enabled(" Off ".into()).unwrap());
    }
    #[test]
    fn bytes_and_order_belong_to_the_cache_key() {
        let key = |a: f64, b: f64| {
            cache_key(
                "tool".into(),
                vec![],
                vec![a, b, 0.],
                vec![1.; 3],
                vec!["P01".into()],
                "ñ".into(),
            )
            .unwrap()
        };
        assert_ne!(key(1., 0.), key(0., 1.));
        assert_ne!(key(0., 0.), key(0., -0.));
    }
}
