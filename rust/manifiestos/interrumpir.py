"""Exercise a stopped signing process, an occupied manifest and a local TSA."""

import json
import os
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lotes import generate_ed25519_identity, qa, verify
from signing.tsa import authority


def stamp(args, url):
    return [*[a for a in args if a != "--no-c2pa"], "--c2pa-timestamp-url", url]


def interrupted(d, cli, args, native, position=1):
    requested = threading.Event()
    finished = threading.Event()
    posts = []

    with authority(d.parent) as server:
        real = server.RequestHandlerClass.do_POST

        def pause(handler):
            size = int(handler.headers["Content-Length"])
            assert handler.path == "/stamp" and 0 < size <= 32768
            posts.append(size)
            if len(posts) < position:
                return real(handler)
            handler.rfile.read(size)
            requested.set()
            finished.wait(40)

        server.RequestHandlerClass.do_POST = pause
        url = server.url + "/stamp"
        opts = {
            "env": {**native, "C2PA_TIMESTAMP_URL": url},
            "cwd": d,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
        }
        try:
            with subprocess.Popen([cli, *stamp(args, url)], **opts) as first:
                try:
                    for _ in range(300):
                        if requested.wait(0.1):
                            break
                        if first.poll() is not None:
                            raise AssertionError(
                                (first.returncode, first.stderr.read()[-220:])
                            )
                    assert requested.is_set()
                    with subprocess.Popen([cli, *args], **opts) as second:
                        try:
                            try:
                                second.wait(1.5)
                            except subprocess.TimeoutExpired:
                                pass
                            assert second.poll() is None
                            first.kill()
                            first.wait(10)
                            finished.set()
                            output, error = second.communicate(timeout=50)
                            assert second.returncode == 0, (
                                second.returncode,
                                error[-180:],
                            )
                        finally:
                            if second.poll() is None:
                                second.kill()
                finally:
                    if first.poll() is None:
                        first.kill()
        finally:
            finished.set()
    assert len(posts) == position and first.returncode != 0
    return output, first.returncode


def main(cli, out):
    out.mkdir(parents=True)
    report = {"cli": qa.sha(cli)}
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        root = Path(tmp)
        d = root / "data"
        qa.setup(d, "lote", cli)
        env = qa.environment(root, cli)
        native = qa.autonomous(env)
        key, pub = root / "test.key", root / "test.pub"
        generate_ed25519_identity(private_key_path=key, public_key_path=pub)
        args = qa.args("lote", key, pub)
        path = d / "out/batch_manifest.json"
        path.write_bytes(b"documento ajeno")
        old = qa.snapshot(d)
        invalid = qa.call([cli, *args], d, native)
        assert (
            invalid.returncode == 2 and not invalid.stdout and old == qa.snapshot(d)
        ), invalid.returncode
        report["unrelated"] = {
            "exit": 2,
            "error": invalid.stderr.decode().strip(),
            "files": old,
        }
        path.unlink()
        seed = qa.call([cli, *args], d, native)
        assert seed.returncode == 0
        old = qa.snapshot(d)
        latest = old.pop("out/batch_manifest.json")
        output, status = interrupted(d, cli, args, native)
        assert path.read_bytes() == output.removesuffix(os.linesep.encode())
        assert qa.sha(d / "out/batch_manifest_v002.json") == latest
        (entry,) = json.loads(output)["entries"]
        assert Path(entry["output_tiff"]).as_posix() == qa.V2
        current = qa.snapshot(d)
        assert old.items() <= current.items()
        extras = (
            set(current)
            .difference(old)
            .difference(
                {
                    "out/batch_manifest.json",
                    "out/batch_manifest_v002.json",
                    qa.V2,
                    qa.V2 + qa.PROOF,
                    "out/_linear_audit/luz_v002.scene_linear.tiff",
                }
            )
        )
        print("Temporales tras interrumpir", sorted(extras), flush=True)
        report["interrupted"] = {
            "exit": status,
            "requests": 1,
            "next_exit": 0,
            "originals": old,
            "archive": latest,
            "current": current["out/batch_manifest.json"],
            "extra": sorted(extras),
            "verification": verify(d, entry, cli, pub, env, native),
        }
        qa.save(out / "corte.json", report)
        with authority(root) as server:
            url = server.url + "/stamp"
            gate = threading.Barrier(2, timeout=20)

            def send(_):
                gate.wait()
                return qa.call(
                    [cli, *stamp(args, url)], d, {**native, "C2PA_TIMESTAMP_URL": url}
                )

            with ThreadPoolExecutor(2) as pool:
                result = list(pool.map(send, range(2)))
            assert server.stamps == 2 and not server.failed
        targets = {}
        archives = sorted(qa.sha(p) for p in path.parent.glob("batch_manifest*.json"))
        for p in result:
            assert p.returncode == 0, p.stderr[-160:]
            (entry,) = json.loads(p.stdout)["entries"]
            assert entry["c2pa_embedded"]
            name = Path(entry["output_tiff"]).as_posix()
            sha = qa.digest(p.stdout.removesuffix(os.linesep.encode()))
            assert sha in archives
            manifest = next(
                f for f in path.parent.glob("batch_manifest*.json") if qa.sha(f) == sha
            )
            proof = qa.call(
                [cli, "verify-c2pa", name, "--raw", qa.IMAGE, "--manifest", manifest],
                d,
                native,
            )
            assert (
                proof.returncode == 0 and json.loads(proof.stdout)["status"] == "ok"
            ), proof.stderr[-240:]
            targets[name] = {
                "manifest": sha,
                "c2pa": qa.digest(proof.stdout),
                "verification": verify(d, entry, cli, pub, env, native),
            }
        assert set(targets) == {qa.V3, qa.V4} and len(set(archives)) == 4
        assert {latest, report["interrupted"]["current"]} <= set(archives)
        report["signed"] = {
            "requests": server.stamps,
            "targets": targets,
            "manifests": archives,
        }
        qa.save(out / "corte.json", report)
        # Terminate a two-image serial batch at the second timestamp. The
        # first TIFF, its Proof, both audits and an unseeded profile are pending.
        multi = root / "multiple"
        qa.setup(multi, "lote", cli)
        (multi / "out/_profiles/sRGB.icm").unlink()
        (multi / "orig/otra.tiff").write_bytes((multi / qa.IMAGE).read_bytes())
        output, status = interrupted(multi, cli, args, native, 2)
        assert (multi / "out/batch_manifest.json").read_bytes() == output.removesuffix(
            os.linesep.encode()
        )
        rows = json.loads(output)["entries"]
        assert len(rows) == 2
        verified = [verify(multi, item, cli, pub, env, native) for item in rows]
        expected = {
            qa.IMAGE,
            "orig/otra.tiff",
            "recipe.json",
            "out/batch_manifest.json",
            "out/_profiles/sRGB.icm",
        }
        for stem in ("luz", "otra"):
            expected.update(
                (
                    f"out/{stem}.tiff",
                    f"out/{stem}.tiff" + qa.PROOF,
                    f"out/_linear_audit/{stem}.scene_linear.tiff",
                )
            )
        after = qa.snapshot(multi)
        assert set(after) == expected, sorted(set(after).symmetric_difference(expected))
        report["multiple"] = {
            "exit": status,
            "requests": 2,
            "next_exit": 0,
            "verification": verified,
            "files": after,
        }
        qa.save(out / "corte.json", report)
        assert not extras
        print("Interrupciones, reanudaciones y sellos verificados", flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("Sin -O. CLI DESTINO")
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
