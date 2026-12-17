//! Session policy. A good training result cannot override a failed holdout.
//! The independent assessment is retained separately even when it is inconclusive.
use super::*;
use chrono::{Duration, SecondsFormat, Utc};
use serde_json::json;

#[derive(Debug, Copy, Clone)]
pub(super) struct Limits {
    pub mean: f64,
    pub max: f64,
    pub days: Option<i64>,
}

impl Limits {
    pub fn parse(opts: &BTreeMap<&str, PathBuf>) -> Option<Self> {
        let number = |key: &str, default: f64| {
            let x = match opts.get(key) {
                Some(p) => p.to_str()?.parse::<f64>().ok()?,
                None => default,
            };
            x.is_finite().then_some(x)
        };
        Some(Self {
            mean: number("--qa-mean-deltae2000-max", 5.)?,
            max: number("--qa-max-deltae2000-max", 10.)?,
            days: match opts.get("--profile-validity-days") {
                None => None,
                Some(value) => Some(value.to_str()?.parse().ok()?),
            },
        })
    }

    pub fn thresholds(self) -> Value {
        json!({"mean_delta_e2000_max":self.mean, "max_delta_e2000_max":self.max})
    }

    pub fn classify(self, training: &Value, validation: &Value, qa: &Value) -> Option<Value> {
        let now = Utc::now();
        let generated = now.to_rfc3339_opts(SecondsFormat::Secs, false);
        let expiry = match self.days {
            Some(days) => Some(now.checked_add_signed(Duration::try_days(days)?)?),
            None => None,
        };
        let validation_status = validation["qa_report"]["status"].as_str();
        let (mut state, reason) = match validation_status {
            None => ("draft", "validacion_independiente_no_disponible"),
            Some("validated") => ("validated", "validacion_colorimetrica_superada"),
            Some("rejected") => ("rejected", "validacion_colorimetrica_rechazada"),
            _ => ("draft", "validacion_no_concluyente"),
        };
        let mut reasons = vec![reason];
        let passed = training["mean_delta_e2000"].as_f64()? <= self.mean
            && training["max_delta_e2000"].as_f64()? <= self.max;
        if !passed {
            state = "rejected";
            reasons.push("error_entrenamiento_colorimetrico_alto");
        } else if state == "draft" {
            state = "validated";
            reasons.push("qa_entrenamiento_colorimetrico_superada");
        }
        if state == "validated" && expiry.is_some_and(|date| date <= now) {
            state = "expired";
            reasons.push("vigencia_expirada");
        }
        Some(json!({
            "status":state,"generated_at":generated,
            "valid_until":expiry.map(|d|d.to_rfc3339_opts(SecondsFormat::Secs,false)),
            "validation_status":validation_status,"training_status":if passed {"passed"}else{"rejected"},
            "training_error_summary":training,"thresholds":self.thresholds(),
            "qa_report_path":qa,"reasons":reasons
        }))
    }
}

fn description(value: &Value) -> String {
    match value {
        Value::Bool(true) => "True".to_string(),
        Value::Bool(false) => "False".to_string(),
        Value::Array(values) => format!(
            "[{}]",
            values
                .iter()
                .map(|v| match v {
                    Value::String(text) => core_rs::port::quoted(text),
                    Value::Null => "None".to_owned(),
                    _ => description(v),
                })
                .collect::<Vec<_>>()
                .join(", ")
        ),
        Value::String(s) => s.clone(),
        _ => qa_rs::port::dump(value),
    }
}

pub(super) fn changes(original: &Value) -> Option<Vec<Value>> {
    let fields = scientific_fields(original)?;
    fields["changed_fields"].as_array()?.iter().map(|field| {
        let name = field.as_str()?;
        Some(json!({"field":name,"from":description(&original[name]),"to":description(&fields[name])}))
    }).collect()
}

pub(super) fn recommendations(
    chart_type: &str,
    reference: &Value,
    profile: &Value,
    count: usize,
    validation: &Value,
    neutral: &Value,
) -> Vec<Value> {
    let mut info = Vec::new();
    let mut add = |id: &str, severity: &str, message: &str| {
        info.push(json!({"id":id,"severity":severity,"blocking":false,"message":message}));
    };
    if count < 2 {
        add(
            "repeat_chart_capture_recommended",
            "info",
            "El perfil se ha generado con una sola captura de carta. Cuando sea posible, captura otra carta equivalente para validar o promediar la sesion.",
        );
    } else if !validation["validation_result"].is_object() {
        add(
            "independent_validation_recommended",
            "info",
            "Hay suficientes capturas para trabajar, pero no hay validacion independiente utilizable. El estado operativo se decide por la QA contra la referencia colorimetrica de la carta; usa otra captura solo como diagnostico adicional cuando sea posible.",
        );
    }
    let model = profile["argyll_colprof_args"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
        .find(|v| matches!(*v, "-as" | "-ag" | "-am" | "-al" | "-ax"));
    if chart_type == "colorchecker24" && model == Some("-ax") {
        add(
            "colorchecker24_xyz_clut_sparse_risk",
            "warning",
            "Con ColorChecker 24, XYZ cLUT (-ax) puede ser menos robusto si la carta es escasa o irregular. Lab cLUT (-al) es el preset recomendado; matriz (-am) queda como opcion tecnica para RAW lineal cuando se busca maxima simplicidad.",
        );
    }
    let name = ["chart_name", "chart_version", "reference_source"]
        .map(|k| reference[k].as_str().unwrap_or_default())
        .join(" ")
        .to_lowercase();
    if name.contains("colorchecker")
        && ![
            "personalizada",
            "medicion personalizada",
            "medición personalizada",
            "measured",
            "spectro",
        ]
        .iter()
        .any(|m| name.contains(m))
    {
        add(
            "measured_chart_reference_recommended",
            "info",
            "La referencia de carta parece generica. Para trabajos criticos, importa una medicion Lab D50 de la carta fisica usada y registra serie, fecha e instrumento.",
        );
    }
    if neutral["max_ab_residual"].as_f64().is_some_and(|v| v > 3.) {
        add(
            "neutral_axis_review_recommended",
            "warning",
            "La fila neutra muestra deriva a*/b*. Revisa iluminacion, exposicion, balance y encuadre antes de usar el perfil en trabajo critico.",
        );
    }
    info
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn independent_failure_and_expiry_are_blocking() {
        let mut limits = Limits {
            mean: 5.,
            max: 10.,
            days: None,
        };
        let perfect = json!({"mean_delta_e2000":5.,"max_delta_e2000":10.});
        let none = Value::Null;
        let assess = |policy: Limits, status: &str| {
            policy
                .classify(&perfect, &json!({"qa_report":{"status":status}}), &none)
                .unwrap()
        };
        assert_eq!(assess(limits, "rejected")["status"], "rejected");
        assert_eq!(assess(limits, "not_validated")["status"], "validated");
        assert_eq!(
            limits.classify(&perfect, &none, &none).unwrap()["validation_status"],
            none
        );
        limits.days = Some(0);
        assert_eq!(assess(limits, "validated")["status"], "expired");
        limits.max = 9.99;
        assert_eq!(assess(limits, "validated")["status"], "rejected");
    }
}
