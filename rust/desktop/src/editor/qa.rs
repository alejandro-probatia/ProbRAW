//! Present the same comparison as the CLI, with the desktop's Unicode JSON
//! and the session ranking already computed by qa-rs.
use super::{Editor, Result};
use crate::ffi::QaComparison;
use serde_json::Value;
use std::path::PathBuf;

impl Editor {
    pub fn compare(&self, paths: Vec<String>) -> Result<QaComparison> {
        compare_paths(paths.into_iter().map(PathBuf::from).collect())
    }
}

fn display_error(reason: String) -> String {
    if let Ok(value) = serde_json::from_str::<Value>(&reason)
        && let Some(message) = value["$error"]["message"].as_str()
    {
        return message.to_owned();
    }
    if reason == qa_rs::port::UNHANDLED {
        return "No se puede interpretar el contenido de los reportes QA.".into();
    }
    // The Python dialog displays str(exc), without the exception class.
    reason
        .split_once(": ")
        .map_or(&*reason, |(_, message)| message)
        .to_owned()
}

fn compare_paths(paths: Vec<PathBuf>) -> Result<QaComparison> {
    let report = qa_rs::port::compare_qa_reports(paths).map_err(display_error)?;
    let count = &report["report_count"];
    let mut states = report["status_counts"]
        .as_object()
        .ok_or("Falta el recuento de estados QA")?
        .iter()
        .collect::<Vec<_>>();
    states.sort_unstable_by_key(|(key, _)| key.as_str());
    let counts = states
        .into_iter()
        .map(|(key, n)| format!("{key}={n}"))
        .collect::<Vec<_>>()
        .join(", ");
    let mut summary = format!("Reportes QA comparados: {count}\nEstados: {counts}");
    for (key, caption) in [
        ("best_validation_mean_delta_e2000", "Mejor"),
        ("worst_validation_mean_delta_e2000", "Peor"),
    ] {
        let row = &report[key];
        if let (Some(label), Some(mean)) = (
            row["label"].as_str(),
            row["validation_mean_delta_e2000"].as_f64(),
        ) {
            summary.push_str(&format!("\n{caption} validación: {label} media {mean:.2}"));
        }
    }
    Ok(QaComparison {
        report: qa_rs::port::dump_unicode(&report),
        summary,
        status: format!("Comparados {count} reportes QA"),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn summary_keeps_input_order_for_ties_and_sorts_statuses() {
        let temp = tempfile::tempdir().unwrap();
        let root = temp.path().join("Sesión");
        fs::create_dir(&root).unwrap();
        let paths = ["Única", "Otra", "Sin medida"].map(|s| root.join(format!("{s}.json")));
        for file in &paths[..2] {
            fs::write(
                file,
                r#"{"status":"validated","validation_error_summary":{"mean_delta_e2000":"1.125"}}"#,
            )
            .unwrap();
        }
        fs::write(&paths[2], r#"{"status":"rejected"}"#).unwrap();
        let result = compare_paths(paths.to_vec()).unwrap();
        assert_eq!(result.status, "Comparados 3 reportes QA");
        assert_eq!(
            result.summary,
            "Reportes QA comparados: 3\nEstados: rejected=1, validated=2\nMejor validación: Sesión/Única media 1.12\nPeor validación: Sesión/Otra media 1.12"
        );
        let doc: Value = serde_json::from_str(&result.report).unwrap();
        assert_eq!(doc["baseline_report"], paths[0].to_str().unwrap());
        assert!(result.report.contains("Sesión/Única"));
        assert!(doc["sessions"][2]["validation_mean_delta_e2000"].is_null());
    }

    #[test]
    fn no_ranking_without_validation_means() {
        let temp = tempfile::tempdir().unwrap();
        let a = temp.path().join("a.json");
        let b = temp.path().join("b.json");
        fs::write(&a, r#"{"training_error_summary":{"mean_delta_e2000":0}}"#).unwrap();
        fs::write(&b, r#"{"validation_error_summary":{"max_delta_e2000":4}}"#).unwrap();
        let result = compare_paths(vec![a, b]).unwrap();
        assert_eq!(
            result.summary,
            "Reportes QA comparados: 2\nEstados: unknown=2"
        );
    }

    #[test]
    fn comparison_errors_show_the_message_and_leave_reports_alone() {
        let temp = tempfile::tempdir().unwrap();
        let a = temp.path().join("a.json");
        let b = temp.path().join("b.json");
        fs::write(&a, "{}").unwrap();
        assert_eq!(
            compare_paths(vec![a.clone()]).err().unwrap(),
            "Se necesitan al menos dos reportes QA para comparar sesiones."
        );
        let error = compare_paths(vec![a.clone(), b.clone()]).err().unwrap();
        assert!(error.starts_with("[Errno 2]") && error.contains("b.json"));
        fs::write(&b, "{").unwrap();
        assert_eq!(
            compare_paths(vec![a.clone(), b.clone()]).err().unwrap(),
            "Expecting property name enclosed in double quotes: line 1 column 2 (char 1)"
        );
        assert_eq!(fs::read(&a).unwrap(), b"{}");
        assert_eq!(fs::read(&b).unwrap(), b"{");
    }
}
