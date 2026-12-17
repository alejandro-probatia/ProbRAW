//! White-balance policy for both applications. The recipe bridge keeps the beta's
//! recorded spelling and behavior. An advisory must describe the actual decoder.
use recipe_rs::port::native;
use serde_json::Value;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    Fixed,
    Camera,
    Auto,
}

pub fn mode(recipe: &Value) -> Option<Mode> {
    match recipe["white_balance_mode"]
        .as_str()?
        .trim()
        .to_ascii_lowercase()
        .as_str()
    {
        "fixed" => Some(Mode::Fixed),
        "camera_metadata" => Some(Mode::Camera),
        "auto" | "auto_wb" | "libraw_auto" => Some(Mode::Auto),
        _ => None,
    }
}

pub const INVALID: &str = "Introduzca tres o cuatro multiplicadores positivos R, G, B, G";

pub fn valid(values: &[f64]) -> bool {
    (3..=4).contains(&values.len())
        && values.iter().all(|&n| {
            let v = n as f32;
            v.is_finite() && v > 0.
        })
}

pub fn multiplier(value: &Value) -> Option<f64> {
    value
        .as_f64()
        .or_else(|| value.as_str()?.trim().parse().ok())
        .filter(|x| x.is_finite())
}

pub fn fixed_values(recipe: &Value) -> Option<Vec<f64>> {
    let values = recipe["wb_multipliers"].as_array()?.as_slice();
    if !(3..=4).contains(&values.len()) {
        return None;
    }
    let values = values.iter().map(multiplier).collect::<Option<Vec<_>>>()?;
    if !valid(&values) {
        return None;
    }
    Some(values)
}

pub fn guard(recipe: &Value) -> Result<Value, String> {
    if mode(recipe) == Some(Mode::Auto) && recipe["white_balance_mode"] != "auto" {
        // Canonicalize only the input to the warning calculation. The recipe,
        // persisted history and cache key retain the original value.
        let mut effective = recipe.clone();
        effective["white_balance_mode"] = "auto".into();
        native::guard(&effective)
    } else {
        native::guard(recipe)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn decoder_aliases_warn_once_without_rewriting_the_input() {
        let mut recipe = native::defaults();
        for value in [
            "auto",
            "auto_wb",
            "libraw_auto",
            "  aUTo_WB\t",
            " LibRAW_Auto ",
        ] {
            recipe["white_balance_mode"] = json!(value);
            assert_eq!(mode(&recipe), Some(Mode::Auto));
            let original = recipe.clone();
            let result = guard(&recipe).unwrap();
            assert_eq!(
                result,
                json!({"is_scientific_safe":false,"warnings":["balance automatico LibRaw habilitado en profiling_mode"]})
            );
            assert_eq!(recipe, original);
            recipe["profiling_mode"] = json!(false);
            assert_eq!(
                guard(&recipe).unwrap(),
                json!({"is_scientific_safe":true,"warnings":[]})
            );
            recipe["profiling_mode"] = json!(true);
        }
    }

    #[test]
    fn decoder_and_session_read_the_same_channels_without_truncation() {
        let parse = |values| fixed_values(&json!({"wb_multipliers":values}));
        assert_eq!(
            parse(json!([" 1e0 ", 1.125, "0.875"])),
            Some(vec![1., 1.125, 0.875])
        );
        for invalid in [
            json!([1, 1]),
            json!([1, 1, 1, 1, 1]),
            json!([1, 1, 1, "0"]),
            json!(["1e90", 1, 1]),
            json!([1, 1, false]),
            json!([1, 1, "NaN"]),
        ] {
            assert_eq!(parse(invalid), None);
        }
    }

    #[test]
    fn warning_order_and_neutral_modes_are_preserved() {
        let mut recipe = native::defaults();
        for value in ["fixed", "camera_metadata", " FIXED "] {
            recipe["white_balance_mode"] = json!(value);
            assert_eq!(guard(&recipe).unwrap(), native::guard(&recipe).unwrap());
        }
        recipe["denoise"] = json!("on");
        recipe["libraw_auto_bright"] = json!(true);
        recipe["white_balance_mode"] = json!("auto");
        let expected = native::guard(&recipe).unwrap();
        assert_eq!(expected["warnings"].as_array().unwrap().len(), 3);
        recipe["white_balance_mode"] = json!("libraw_auto");
        assert_eq!(guard(&recipe).unwrap(), expected);
    }
}
