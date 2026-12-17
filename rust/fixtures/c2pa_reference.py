"""Executable snapshot of ProbRAW verification. Refresh with c2pa_inputs.py --write.

Only file resolution, file hashes and the C2PA reader are injected. Paths in
the external manifest were resolved by the caller, so their comparison here
is intentionally platform independent.
"""
import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

from probraw.provenance.c2pa import _json_sha256, C2PAClient, C2PAVerificationError

# begin constants
RAW_LINK_ASSERTION_LABEL = "org.probatia.probraw.raw-link.v1"

LEGACY_RAW_LINK_ASSERTION_LABELS = {
    "org.probatia.nexoraw.raw-link.v1",
    "org.probatia.nexoraw.raw-link",
    "org.probatia.iccraw.raw-link.v1",
    "org.probatia.iccraw.raw-link",
}
# end constants


def verify(
    store: dict[str, Any], raw_sha: str, output_sha: str, external: dict[str, Any],
    state: str, read_error: str, asset: str,
) -> dict[str, Any]:
    """Verify a manifest already read with the SDK; never infer presence on error."""
    try:
        return _evaluate(store, raw_sha, output_sha, external, state, read_error, asset)
    except C2PAVerificationError as exc:
        raise ValueError(str(exc)) from exc


def _evaluate(store, raw_sha, output_sha, external, state, read_error, asset):
    class Path(str):
        def resolve(self):
            if "\0" in self:
                return Mock(side_effect=ValueError("embedded null byte"))()
            return str(self)

        def exists(self):
            return not ((state == "missing_asset" and self == asset)
                        or (state == "missing_source" and self == asset + ".raw"))

    def sha256_file(path):
        return output_sha if path == asset else raw_sha

    read_store = Mock(side_effect=OSError(read_error)) if state == "reader_error" else lambda _: store
    client = SimpleNamespace(read_manifest_store=read_store)
    manifest = None
    if state != "absent":
        read = Mock(side_effect=OSError(read_error)) if state == "error" else Mock(return_value=json.dumps(external))
        manifest = SimpleNamespace(exists=lambda: state != "missing", read_text=read)

    # begin functions
    def _active_manifest(manifest_store: dict[str, Any]) -> dict[str, Any]:
        active_id = manifest_store.get("active_manifest")
        manifests = manifest_store.get("manifests")
        if isinstance(manifests, dict) and isinstance(active_id, str) and active_id in manifests:
            active = manifests[active_id]
            if isinstance(active, dict):
                return active
        if isinstance(manifests, dict):
            for value in manifests.values():
                if isinstance(value, dict):
                    return value
        if "assertions" in manifest_store:
            return manifest_store
        raise C2PAVerificationError("No se encontro manifiesto activo C2PA")

    def _nested_get(payload: dict[str, Any], keys: tuple[str, ...]) -> Any:
        current: Any = payload
        for key in keys:
            if not isinstance(current, dict):
                return None
            current = current.get(key)
        return current

    def _verify_render_settings_hash(raw_link: dict[str, Any]) -> dict[str, Any]:
        render_settings = raw_link.get("render_settings") if isinstance(raw_link, dict) else None
        if not isinstance(render_settings, dict):
            return {"ok": False, "reason": "render_settings_missing"}
        declared = render_settings.get("settings_sha256") or _nested_get(raw_link, ("probraw", "render_settings_sha256"))
        if not declared:
            return {"ok": False, "reason": "render_settings_sha256_missing"}
        payload = dict(render_settings)
        payload.pop("settings_sha256", None)
        actual = _json_sha256(payload)
        return {
            "ok": declared == actual,
            "declared_sha256": declared,
            "actual_sha256": actual,
        }

    def _verify_external_manifest(
        *,
        signed_tiff: Path,
        source_raw_sha: str,
        external_manifest_path: Path | None,
    ) -> dict[str, Any]:
        if external_manifest_path is None:
            return {"checked": False, "ok": False, "reason": "external_manifest_not_provided"}
        if not external_manifest_path.exists():
            return {"checked": True, "ok": False, "reason": "external_manifest_missing"}
        try:
            payload = json.loads(external_manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return {"checked": True, "ok": False, "reason": f"external_manifest_unreadable: {exc}"}
        entries = payload.get("entries") if isinstance(payload, dict) else None
        if not isinstance(entries, list):
            return {"checked": True, "ok": False, "reason": "external_manifest_without_entries"}

        signed_resolved = signed_tiff.resolve()
        selected: dict[str, Any] | None = None
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            out = entry.get("output_tiff")
            if isinstance(out, str):
                try:
                    if Path(out).resolve() == signed_resolved:
                        selected = entry
                        break
                except Exception:
                    pass
            if entry.get("source_sha256") == source_raw_sha:
                selected = entry
        if selected is None:
            return {"checked": True, "ok": False, "reason": "external_manifest_entry_not_found"}

        actual_output_sha = sha256_file(signed_tiff)
        declared_output_sha = selected.get("output_sha256")
        return {
            "checked": True,
            "ok": declared_output_sha == actual_output_sha,
            "declared_output_sha256": declared_output_sha,
            "actual_output_sha256": actual_output_sha,
            "source_sha256": selected.get("source_sha256"),
        }

    def _evaluate_c2pa_validation_status(status: Any) -> dict[str, Any]:
        if not status:
            return {
                "technical_signature_ok": True,
                "trust_model": "c2pa_trusted_or_no_warnings",
                "untrusted_signing_credential_only": False,
                "fatal_codes": [],
            }
        items = status if isinstance(status, list) else [status]
        codes = [str(item.get("code") if isinstance(item, dict) else item) for item in items]
        fatal = [code for code in codes if code != "signingCredential.untrusted"]
        local_only = bool(codes) and not fatal
        return {
            "technical_signature_ok": local_only,
            "trust_model": "local_self_issued_or_untrusted_c2pa_signer" if local_only else "c2pa_validation_failed",
            "untrusted_signing_credential_only": local_only,
            "fatal_codes": fatal,
        }

    def extract_raw_link_assertion(manifest_store: dict[str, Any]) -> dict[str, Any]:
        active = _active_manifest(manifest_store)
        assertions = active.get("assertions") if isinstance(active, dict) else None
        if not isinstance(assertions, list):
            raise C2PAVerificationError("El manifiesto C2PA no contiene aserciones legibles")
        for assertion in assertions:
            if not isinstance(assertion, dict):
                continue
            data = assertion.get("data")
            label = str(assertion.get("label") or "")
            parsed_data: Any = data
            if isinstance(data, str):
                try:
                    parsed_data = json.loads(data)
                except json.JSONDecodeError:
                    parsed_data = data
            raw_link_labels = {
                RAW_LINK_ASSERTION_LABEL,
                "org.probatia.probraw.raw-link",
                *LEGACY_RAW_LINK_ASSERTION_LABELS,
            }
            if label in raw_link_labels or (
                isinstance(parsed_data, dict) and parsed_data.get("schema") in raw_link_labels
            ):
                if isinstance(data, dict):
                    return data
                if isinstance(parsed_data, dict):
                    return parsed_data
                raise C2PAVerificationError(f"Asercion {RAW_LINK_ASSERTION_LABEL} sin datos JSON")
        raise C2PAVerificationError(f"No se encontro asercion {RAW_LINK_ASSERTION_LABEL}")

    def verify_c2pa_raw_link(
        *,
        signed_tiff: Path,
        source_raw: Path,
        external_manifest_path: Path | None = None,
        client: C2PAClient | None = None,
    ) -> dict[str, Any]:
        signed_tiff = Path(signed_tiff)
        source_raw = Path(source_raw)
        if not signed_tiff.exists():
            raise FileNotFoundError(f"No existe TIFF firmado: {signed_tiff}")
        if not source_raw.exists():
            raise FileNotFoundError(f"No existe RAW fuente: {source_raw}")

        c2pa_client = client or C2PAPythonClient()
        try:
            manifest_store = c2pa_client.read_manifest_store(signed_tiff)
        except Exception as exc:
            raise C2PAVerificationError(f"No se pudo leer/validar manifiesto C2PA: {exc}") from exc

        raw_link = extract_raw_link_assertion(manifest_store)
        declared_raw_sha = _nested_get(raw_link, ("raw_identity", "sha256"))
        actual_raw_sha = sha256_file(source_raw)
        raw_matches = declared_raw_sha == actual_raw_sha
        render_settings_check = _verify_render_settings_hash(raw_link)

        external = _verify_external_manifest(
            signed_tiff=signed_tiff,
            source_raw_sha=actual_raw_sha,
            external_manifest_path=external_manifest_path,
        )
        validation_status = manifest_store.get("validation_status") or []
        active_manifest = _active_manifest(manifest_store)
        if not validation_status and isinstance(active_manifest, dict):
            validation_status = active_manifest.get("validation_status") or []
        validation_eval = _evaluate_c2pa_validation_status(validation_status)
        c2pa_valid = bool(validation_eval["technical_signature_ok"])

        status = "ok" if raw_matches and external["ok"] and c2pa_valid and render_settings_check["ok"] else "failed"
        return {
            "status": status,
            "c2pa_manifest_present": True,
            "c2pa_validation_status": validation_status,
            "c2pa_signature_valid": c2pa_valid,
            "c2pa_trust_status": validation_eval,
            "raw_sha256_declared": declared_raw_sha,
            "raw_sha256_actual": actual_raw_sha,
            "raw_matches_c2pa_assertion": raw_matches,
            "render_settings_hash": render_settings_check,
            "external_manifest": external,
            "raw_link_assertion": raw_link,
        }
    # end functions

    return verify_c2pa_raw_link(
        signed_tiff=asset, source_raw=asset + ".raw", external_manifest_path=manifest, client=client,
    )

