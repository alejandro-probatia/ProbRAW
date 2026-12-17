//! ProbRAW raw/pipeline.py and raw/metadata.py. The caller owns ExifTool and LibRaw.
#![forbid(unsafe_code)]

fn strip(value: &str) -> &str {
    value.trim_matches(|c: char| c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c))
}

pub fn canonical_standard_output_space(space: Option<String>) -> Result<Option<String>, String> {
    let Some(space) = space else {
        return Ok(None);
    };
    let key = strip(&space).to_lowercase();
    Ok(match key.as_str() {
        "srgb" | "s_rgb" | "s-rgb" => Some("srgb".into()),
        "adobe_rgb" | "adobergb" | "adobe-rgb" | "adobe_rgb_1998" | "adobe-rgb-1998"
        | "adobe rgb (1998)" => Some("adobe_rgb".into()),
        "prophoto" | "prophoto_rgb" | "prophoto-rgb" | "romm_rgb" | "romm-rgb" => {
            Some("prophoto_rgb".into())
        }
        _ => None,
    })
}

pub fn white_balance(mut values: Vec<f64>) -> Result<Option<Vec<f64>>, String> {
    if values.len() < 3 {
        return Ok(None);
    }
    if values.len() == 3 {
        values.push(values[1]);
    }
    values.truncate(4);
    Ok(Some(values))
}

pub fn embedded_profile(description: String, space: String) -> Result<Vec<Option<String>>, String> {
    let space = strip(&space);
    if !description.is_empty() {
        return Ok(vec![
            Some(description),
            Some("embedded_or_metadata_profile".into()),
        ]);
    }
    Ok(vec![
        None,
        (!space.is_empty()).then(|| format!("metadata_color_space:{space}")),
    ])
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn repeat_green_only_when_missing() {
        assert_eq!(
            white_balance(vec![2., 1., 3.]),
            Ok(Some(vec![2., 1., 3., 1.]))
        );
        assert_eq!(
            white_balance(vec![1., 2., 3., 4., 5.]),
            Ok(Some(vec![1., 2., 3., 4.]))
        );
        assert_eq!(white_balance(vec![2., 1.]), Ok(None));
    }
    #[test]
    fn spaces_and_profiles() {
        assert_eq!(
            canonical_standard_output_space(Some(" ROMM-RGB ".into())),
            Ok(Some("prophoto_rgb".into()))
        );
        assert_eq!(
            canonical_standard_output_space(Some("camera_raw".into())),
            Ok(None)
        );
        assert_eq!(
            embedded_profile("D50".into(), "sRGB".into()),
            Ok(vec![
                Some("D50".into()),
                Some("embedded_or_metadata_profile".into())
            ])
        );
        assert_eq!(
            embedded_profile(String::new(), " \u{1f}".into()),
            Ok(vec![None, None])
        );
    }
}
