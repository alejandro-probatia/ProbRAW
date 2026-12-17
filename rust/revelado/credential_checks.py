"""Strict comparisons shared by the live probes and the archived evidence."""

ALGORITHMS = {
    "ps256": "PS-256",
    "ps384": "ps384",
    "ps512": "Ps-512",
    "es256": "ES-256",
    "es384": "Es384",
    "es512": "es-512",
    "ed25519": "Ed-25519",
}
C2PA_OK = set(ALGORITHMS) | {"bad_manifest", "missing_manifest"}
C2PA_ERRORS = set(
    "wrong_curve rsa_for_ec ec_for_rsa bad_cert no_password cert_dir key_dir empty_certificate empty_key empty_alg invalid_utf8 legacy_secret no_url".split()
)
PROOF_OK = set(
    "local different_public password_ok empty_private empty_public empty_name empty_id empty_pass empty_session env legacy".split()
)
LOCAL = (
    "local",
    "private_only",
    "public_only",
    "wrong_local_type",
    "local_bad_public",
    "local_bad_private",
)
PROOF_ERRORS = set(LOCAL[1:]) | set(
    "missing_key missing_public rsa rsa_public not_pem invalid_utf8 directory public_directory password_plain password_missing password_bad".split()
)


def check(name, row, signed):
    assert row["originals_unchanged"] and row["delegations"] == 0
    if not signed:
        assert row["identity_unchanged"]
    ok, errors = (C2PA_OK, C2PA_ERRORS) if signed else (PROOF_OK, PROOF_ERRORS)
    assert name in ok | errors
    left, right = row["python"], row["rust"]
    assert left["exit"] == right["exit"] == (0 if name in ok else 2)
    assert left["outputs"].keys() == right["outputs"].keys()
    different = {k for k in ("exit", "stdout", "stderr") if left[k] != right[k]}
    different.update(
        k for k in left["outputs"] if left["outputs"][k] != right["outputs"][k]
    )
    assert different == set(row["differences"])
    if signed:
        assert left["stamps"] == right["stamps"] == int(name in ok)
    if name in errors:
        assert not different and left == right
        early = {
            "private_only",
            "public_only",
            "wrong_local_type",
            "local_bad_public",
            "empty_certificate",
            "empty_key",
        }
        assert len(left["outputs"]) == (0 if name in early else 5)
        return
    assert len(left["outputs"]) == 8
    if signed:
        assert left["tested"]["image"] == right["tested"]["image"]
        for item in (left, right):
            t = item["tested"]
            assert t["image"]["bits"] == 16 and t["image"]["icc"]
            assert t["algorithm"].lower() == (name if name in ALGORITHMS else "ps256")
            assert t["status"] == "signed" and t["ingredients"] == 1
            assert all(
                t[x]
                for x in (
                    "timestamp",
                    "link_matches",
                    "actions_match",
                    "proof_regenerated",
                    "untrusted_only",
                )
            )
            assert {k: v["exit"] for k, v in t["checks"].items()} == {
                "proof": 0,
                "c2pa": 0,
            }
    else:
        assert row["same_instant_identical"] and row["same_instant"] == right
        assert set(row["verification"]) == {"python", "rust"}
        for verdict in row["verification"].values():
            assert verdict["exit"] == (2 if name == "different_public" else 0)
