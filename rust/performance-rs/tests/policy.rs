use performance_rs::port::{environment, policy, signature};
use serde_json::{Value, json};

fn hardware(count: i64, gib: i64) -> Value {
    json!({"cpu_count":count,"affinity_count":count,"total_memory_bytes":gib << 30,
        "architecture":"64bit","machine":"x86_64","cpu_model":"Synthetic CPU","processor":"test"})
}

#[test]
fn balanced_and_conservative() {
    let p = policy(&hardware(12, 32), "balanced", &json!({}));
    assert_eq!(p["native_threads"], 8);
    assert_eq!(p["opencv_threads"], 8);
    assert_eq!(p["batch_native_threads"], 4);
    assert_eq!(p["batch_worker_cap"], 3);
    assert_eq!(p["interactive_worker_cap"], 10);
    assert_eq!(
        policy(&hardware(4, 8), "safe", &json!({}))["native_threads"],
        2
    );
    assert_eq!(
        policy(&hardware(4, 64), "high", &json!({}))["native_threads"],
        4
    );
}

#[test]
fn thread_overrides_and_unknown_memory() {
    let mut h = hardware(24, 0);
    h["total_memory_bytes"] = Value::Null;
    h["affinity_count"] = json!(20);
    let p = policy(
        &h,
        "",
        &json!({
            "PROBRAW_PERFORMANCE_MODE":"fast","PROBRAW_NATIVE_THREADS":"3",
            "PROBRAW_BLAS_THREADS":"-2","PROBRAW_OPENCV_THREADS":"oops"
        }),
    );
    assert_eq!(p["mode"], "aggressive");
    assert_eq!(p["usable_cpus"], 20);
    assert_eq!(p["blas_threads"], 1);
    assert_eq!(p["opencv_threads"], 3);
    assert!(p["memory_gib"].is_null());
    assert_eq!(environment(&p)["OMP_NUM_THREADS"], "3");
}

#[test]
fn fingerprint_rounds_half_to_even_and_uses_affinity() {
    let hash = |bytes| {
        signature(
            32,
            12,
            bytes,
            "64bit".into(),
            "arm64".into(),
            "ú".into(),
            "test".into(),
        )
        .unwrap()
    };
    assert_eq!(hash(6 << 30), hash(13 << 29));
    assert_eq!(hash(8 << 30), hash(15 << 29));
    assert_ne!(hash(6 << 30), hash(8 << 30));
    assert_eq!(hash(0), hash(-1));
}
