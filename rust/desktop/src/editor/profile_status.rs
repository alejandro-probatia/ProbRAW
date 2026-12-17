//! Evaluate the QA reports associated with the selected ICC before activation.
use super::*;

fn numeric(value: &Value, key: &str, fallback: f64) -> Option<f64> {
    let Some(v) = value.get(key) else {
        return Some(fallback);
    };
    v.as_f64()
        .or_else(|| v.as_str()?.parse().ok())
        .filter(|n| n.is_finite())
}

fn passes(summary: &Value, limits: &Value) -> Option<bool> {
    Some(
        numeric(summary, "mean_delta_e2000", 0.)? <= numeric(limits, "mean_delta_e2000_max", 5.)?
            && numeric(summary, "max_delta_e2000", 0.)?
                <= numeric(limits, "max_delta_e2000_max", 10.)?,
    )
}

fn status(report: &Value) -> String {
    let meta = &report["metadata"];
    let candidates = [
        &report["profile_status"],
        &report["session_profile_status"],
        &meta["profile_status"],
        &meta["session_profile_status"],
    ];
    let mut limits = &Value::Null;
    let mut summary = &Value::Null;
    let mut status = String::new();
    for item in candidates {
        if item["training_status"]
            .as_str()
            .is_some_and(|s| s.trim().eq_ignore_ascii_case("rejected"))
        {
            return "rejected".into();
        }
        if limits.as_object().is_none_or(|obj| obj.is_empty()) && item["thresholds"].is_object() {
            limits = &item["thresholds"];
        }
        if summary.is_null() && item["training_error_summary"].is_object() {
            summary = &item["training_error_summary"];
        }
        if !matches!(status.as_str(), "expired" | "rejected" | "validated") {
            let name = item
                .as_str()
                .or_else(|| item["status"].as_str())
                .unwrap_or_default()
                .trim()
                .to_lowercase();
            if !name.is_empty() {
                status = name;
            }
        }
    }
    if summary.is_null() {
        summary = if report["error_summary"].is_object() {
            &report["error_summary"]
        } else {
            &report["profile"]["error_summary"]
        };
    }
    if summary.is_object() && passes(summary, limits) != Some(true) {
        return "rejected".into();
    }
    status
}

impl Editor {
    pub fn camera_profiles(&self) -> String {
        let mut catalog = Vec::new();
        if let Some(session) = &self.session {
            for profile in session.cameras() {
                let Some(path) = profile.path.to_str() else {
                    continue;
                };
                let status = if profile.status == "unknown" {
                    self.profile_status(path).unwrap_or_default()
                } else {
                    profile.status
                };
                catalog.push(json!({"path":path,"id":profile.id,"name":profile.name,"status":status,"source":profile.source}));
            }
        }
        qa_rs::port::dump_unicode(&Value::Array(catalog))
    }
    pub fn profile_status(&self, path: &str) -> Result<String> {
        let path = Path::new(path);
        lcms2::Profile::new_file(path).map_err(|e| e.to_string())?;
        let mut reports = vec![path.with_extension("profile.json")];
        let mut fallback = String::new();
        if let Some(session) = &self.session {
            if let Some((saved, state)) = session.registered_icc(path) {
                reports.extend(saved);
                fallback = state;
            }
            reports.push(
                session
                    .location()
                    .0
                    .join("00_configuraciones/profile_report.json"),
            );
        }
        for file in reports {
            if !file.is_file() {
                continue;
            }
            let Ok(data) = fs::read(&file) else { continue };
            let Ok(report) = serde_json::from_slice::<Value>(&data) else {
                continue;
            };
            if file.file_name().is_some_and(|f| f == "profile_report.json")
                && report["output_icc"]
                    .as_str()
                    .and_then(|s| Path::new(s).canonicalize().ok())
                    != path.canonicalize().ok()
            {
                continue;
            }
            let state = status(&report);
            if matches!(state.as_str(), "validated" | "expired" | "rejected") {
                return Ok(state);
            }
        }
        Ok(fallback)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn training_errors_override_labels_and_adhere_to_saved_limits() {
        assert_eq!(
            status(
                &json!({"profile_status":"validated","profile":{"error_summary":{"max_delta_e2000":11}}})
            ),
            "rejected"
        );
        assert_eq!(
            status(&json!({"metadata":{"session_profile_status":"expired"}})),
            "expired"
        );
        assert_eq!(
            status(
                &json!({"profile_status":{"status":"validated","thresholds":{"mean_delta_e2000_max":6},"training_error_summary":{"mean_delta_e2000":"6"}}})
            ),
            "validated"
        );
        assert_eq!(
            status(
                &json!({"profile_status":"validated","session_profile_status":{"training_status":"rejected"}})
            ),
            "rejected"
        );
        assert_eq!(
            status(&json!({"error_summary":{"mean_delta_e2000":"?"}})),
            "rejected"
        );
    }
}
