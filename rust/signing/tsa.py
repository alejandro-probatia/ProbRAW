"""Loopback RFC 3161 service for synthetic files. No requests leave this host."""

import subprocess
import tempfile
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def openssl(folder, *words, payload=None):
    result = subprocess.run(
        ["openssl", *words],
        cwd=folder,
        capture_output=True,
        input=payload,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=20,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[:520])
    return result.stdout


@contextmanager
def authority(work):
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        root = Path(tmp)
        (root / "tsa.cnf").write_text(
            """[req]
prompt = no
distinguished_name = name
x509_extensions = extensions
[name]
CN = ProbRAW Test Timestamp
O = Test Only
[extensions]
basicConstraints = critical,CA:false
keyUsage = critical,digitalSignature
extendedKeyUsage = critical,timeStamping
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
[tsa]
default_tsa = test
[test]
serial = serial
signer_cert = tsa.pem
signer_key = tsa.key
signer_digest = sha256
default_policy = 1.3.6.1.4.1.32473.1
digests = sha256,sha384,sha512
accuracy = secs:1
ordering = no
tsa_name = yes
ess_cert_id_chain = no
ess_cert_id_alg = sha256
""",
            encoding="ascii",
        )
        (root / "serial").write_bytes(b"01\n")
        openssl(
            root,
            "req",
            "-config",
            "tsa.cnf",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-keyout",
            "tsa.key",
            "-out",
            "tsa.pem",
            "-days",
            "1",
        )

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 32768:
                    return self.send_error(400)
                body = self.rfile.read(size)
                if self.path == "/offline":
                    self.server.failed += 1
                    return self.send_error(503)
                if self.path != "/stamp":
                    return self.send_error(404)
                (root / "req.tsq").write_bytes(body)
                reply = openssl(
                    root, "ts", "-reply", "-config", "tsa.cnf", "-queryfile", "req.tsq"
                )
                self.server.stamps += 1
                self.send_response(200)
                self.send_header("Content-Type", "application/timestamp-reply")
                self.send_header("Content-Length", str(len(reply)))
                self.end_headers()
                self.wfile.write(reply)

            def log_message(self, *_):
                pass

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            server.stamps = server.failed = 0
            server.url = f"http://127.0.0.1:{server.server_port}"
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                yield server
            finally:
                server.shutdown()
                worker.join()
