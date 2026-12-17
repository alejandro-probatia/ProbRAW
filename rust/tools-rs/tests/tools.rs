use serde_json::json;
use tools_rs::port::{profile_match, report, split_xdg};

fn words(words: &[&str]) -> Vec<String> {
    words.iter().map(|word| word.to_string()).collect()
}

#[test]
fn missing_profiles_and_tools_are_reported_in_reference_order() {
    let empty = report(
        vec![],
        vec![],
        vec![],
        vec![],
        vec![],
        vec![],
        vec![],
        vec![],
    )
    .unwrap();
    assert_eq!(empty["status"], "missing_required");
    assert_eq!(
        empty["missing_required"],
        json!([
            "argyll-colprof",
            "argyll-xicclu",
            "argyll-cctiff",
            "exiftool",
            "standard-profile-srgb",
            "standard-profile-adobe_rgb",
            "standard-profile-prophoto_rgb"
        ])
    );
    assert!(empty["tools"][0]["version_command"].is_null());
    assert!(empty["standard_profiles"]["profiles"][0]["sha256"].is_null());
    assert_eq!(empty["python_runtime"]["amaze_supported"], false);
}

#[test]
fn available_but_unreadable_versions_are_not_required_failures() {
    let r = report(
        words(&["a", "", "c", "d", "e"]),
        words(&["\r\n \t first \t \rnext", "", "", "", "v2"]),
        words(&["", "", "denied"]),
        words(&["s", "a", "p"]),
        words(&["hash"]),
        words(&["1", "2", "3"]),
        words(&["DEMOSAIC_PACK_GPL3"]),
        vec![true],
    )
    .unwrap();
    assert_eq!(r["status"], "ok");
    assert_eq!(r["tools"][0]["version"], "first");
    assert_eq!(r["tools"][1]["selected_command"], "icclu");
    assert_eq!(r["tools"][1]["message"], "no se pudo leer version: denied");
    assert_eq!(r["tools"][2]["version"], "unknown");
    assert_eq!(r["tools"][3]["version_command"], json!(["e", "-ver"]));
    assert_eq!(r["standard_profiles"]["profiles"][0]["sha256"], "hash");
    assert_eq!(r["python_runtime"]["amaze_supported"], true);
}

#[test]
fn compatible_distinct_from_preferred() {
    let flags = |description: &str| profile_match(description.to_string()).unwrap();
    assert!(flags("Compatible with Adobe RGB (1998)")[2]);
    assert!(flags("Clay RGB 1998")[3]);
    assert!(!flags("Linear ROMM RGB")[4]);
    assert!(flags("ROMM-RGB")[4]);
    assert_eq!(
        split_xdg(r"C:\color::/var:/opt:D:/icc".into()).unwrap(),
        words(&[r"C:\color", "", "/var", "/opt", "D:/icc"])
    );
}
