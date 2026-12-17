"""Transport session fields without touching any real session or global preferences."""
from types import SimpleNamespace
from unittest.mock import patch
from probraw import session


def queue_entry(source: str, profile: str, status: str, output: str, message: str) -> dict:
    entries = session._normalize_queue([dict(source=source, development_profile_id=profile,
                                             output_tiff=output, status=status, message=message)])
    return entries[0] if entries else {}


def metadata(name: str, illumination: str, capture: str, created: str,
             updated: str, root_name: str, utc: str) -> dict:
    with patch.object(session, "_utc_now_iso", lambda: utc):
        return session._normalize_metadata(dict(name=name, illumination_notes=illumination,
                                                capture_notes=capture, created_at=created,
                                                updated_at=updated), SimpleNamespace(name=root_name))
