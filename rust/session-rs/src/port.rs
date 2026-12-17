//! Session metadata and the stored development queue use separate defaults.
//! Inputs are strings from a v1 session. The caller supplies the UTC clock.
#![forbid(unsafe_code)]
use serde_json::{Value, json};

fn fallback(text: String, default: &str) -> String {
    if text.is_empty() {
        default.to_owned()
    } else {
        text
    }
}

pub fn queue_entry(
    source: String,
    profile: String,
    status: String,
    output: String,
    message: String,
) -> Result<Value, String> {
    let source =
        source.trim_matches(|c: char| c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c));
    if source.is_empty() {
        return Ok(json!({}));
    }
    Ok(json!({"source":source,"development_profile_id":profile,
        "status":fallback(status,"pending"),"output_tiff":output,"message":message}))
}

pub fn metadata(
    name: String,
    illumination: String,
    capture: String,
    created: String,
    updated: String,
    root_name: String,
    utc: String,
) -> Result<Value, String> {
    let root = fallback(root_name, "session");
    Ok(
        json!({"name":fallback(name,&root),"illumination_notes":illumination,"capture_notes":capture,
        "created_at":fallback(created,&utc),"updated_at":fallback(updated,&utc)}),
    )
}
