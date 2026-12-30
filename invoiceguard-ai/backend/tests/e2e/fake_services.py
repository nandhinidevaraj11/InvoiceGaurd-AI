"""LOCAL STAND-INS for Supabase Auth, Supabase Storage and Gemini. For testing only.

They imitate just enough of each HTTP API for the real SDKs to talk to them.
Passing tests against them does not prove the real services accept the same calls.
"""
import base64
import hashlib
import json
import time
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scripts.scenarios import OUT, SCENARIOS

FILES: dict[str, bytes] = {}
USER = {"id": "00000000-0000-0000-0000-000000000001", "aud": "authenticated",
        "email": "clerk@example.com", "app_metadata": {}, "user_metadata": {},
        "created_at": "2026-01-01T00:00:00Z"}


def b64(obj):
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, mime="application/json", status=200):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "*")
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def do_OPTIONS(self):
        self.send(b"")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/auth/v1/user":
            return self.send(USER)
        if path == "/storage/v1/bucket/invoices":
            return self.send({"id": "invoices", "name": "invoices", "public": False, "owner": "",
                              "file_size_limit": None, "allowed_mime_types": None,
                              "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"})
        if path.endswith("/models"):
            return self.send({"models": [{"name": "models/gemini-3.8-flash"}]})
        key = path.split("/invoices/", 1)[-1]
        if key in FILES:
            mime = "application/pdf" if key.endswith("pdf") else "image/jpeg" if key.endswith("jpg") else "image/png"
            return self.send(FILES[key], mime)
        self.send({"message": "not found"}, status=404)

    def do_POST(self):
        path, body = self.path.split("?")[0], self.body()
        if path == "/auth/v1/token":
            expires = int(time.time()) + 3600
            token = f"{b64({'alg': 'HS256'})}.{b64({'sub': USER['id'], 'exp': expires})}.c2ln"
            return self.send({"access_token": token, "refresh_token": "r", "token_type": "bearer",
                              "expires_in": 3600, "expires_at": expires, "user": USER})
        if path.startswith("/storage/v1/object/sign/"):
            return self.send({"signedURL": path.removeprefix("/storage/v1") + "?token=test"})
        if path.startswith("/storage/v1/object/invoices/"):
            message = BytesParser(policy=policy.default).parsebytes(
                b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body)
            data = next(p.get_payload(decode=True) for p in message.iter_parts() if p.get_filename())
            key = path.split("/invoices/", 1)[1]
            FILES[key] = data
            return self.send({"Key": f"invoices/{key}", "Id": key})
        if path.endswith(":generateContent"):
            part = json.loads(body)["contents"][0]["parts"][0]["inlineData"]["data"]
            sent = hashlib.sha256(base64.urlsafe_b64decode(part.replace("+", "-").replace("/", "_"))).digest()
            for name, _, printed in SCENARIOS:
                if hashlib.sha256((OUT / name).read_bytes()).digest() == sent:
                    return self.send({"candidates": [{"content": {"role": "model", "parts": [
                        {"text": json.dumps(printed)}]}}]})
            return self.send({"error": {"code": 400, "message": "unknown file"}}, status=400)
        self.send({"message": "not found"}, status=404)

    def do_DELETE(self):
        for key in json.loads(self.body() or b"{}").get("prefixes", []):
            FILES.pop(key, None)
        self.send([])


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 54321), Handler).serve_forever()
