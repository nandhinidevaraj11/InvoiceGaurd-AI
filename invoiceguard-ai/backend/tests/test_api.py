import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google import genai
from google.genai import types
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from app.core import security
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.main import app
from app.services import invoices
from app.services.extraction import GeminiExtractor
from scripts.scenarios import NORMAL

PDF = b"%PDF-1.4 synthetic "
REASON = "Checked against the purchase order"


def upload(client, content=b"a", name="a.pdf"):
    return client.post("/api/invoices/upload", files={"file": (name, PDF + content)})


def add(client, extractor, content, **changes):
    created = upload(client, content)
    assert created.status_code == 201, created.text
    extractor.next = {**NORMAL, **changes}
    done = client.post(f"/api/invoices/{created.json()['id']}/extract")
    assert done.status_code == 200, done.text
    return done.json()


def review(client, inv, action="approve", reason=""):
    return client.post(f"/api/invoices/{inv['id']}/review",
                       json={"action": action, "reason": reason, "version": inv["version"]})


def rules(inv):
    return {r["rule_code"] for r in inv["results"] if r["status"] != "pass"}


@pytest.mark.parametrize("name,content,code", [
    ("a.exe", b"%PDF-1", 415), ("a.pdf", b"not a pdf", 415), ("a.pdf", b"", 400),
    ("a.pdf", b"%PDF-" + b"0" * (10 * 1024 * 1024), 413)])
def test_invalid_uploads(client, storage, name, content, code):
    assert client.post("/api/invoices/upload", files={"file": (name, content)}).status_code == code
    assert not storage.files


def test_upload_extract_approve_pay(client, extractor):
    inv = add(client, extractor, b"1")
    assert (inv["verification_status"], inv["approval_status"]) == ("pass", "pending")
    assert inv["grand_total"] == "12980.00" and len(inv["line_items"]) == 2
    approved = review(client, inv).json()
    assert approved["approval_status"] == "approved"
    paid = client.post(f"/api/invoices/{inv['id']}/payment-status", json={
        "payment_status": "paid", "reason": "Paid in ledger", "version": approved["version"]})
    assert paid.json()["payment_status"] == "paid"
    actions = [h["action"] for h in client.get(f"/api/invoices/{inv['id']}/history").json()]
    assert actions == ["marked_paid", "approve", "extracted", "uploaded"]
    again = add(client, extractor, b"2")
    assert "DUPLICATE_EXACT" in rules(again)
    assert any("PAID" in r["message"] for r in again["results"])
    assert again["approval_status"] == "pending"  # flagged, never auto-rejected
    blocked = review(client, again, reason=REASON)
    assert blocked.status_code == 409, blocked.text
    stats = client.get("/api/dashboard/stats").json()
    assert (stats["total"], stats["approved"], stats["potential_duplicates"]) == (2, 1, 1)


def test_potential_duplicate_and_same_file(client, extractor):
    add(client, extractor, b"1")
    assert "DUPLICATE_POTENTIAL" in rules(add(client, extractor, b"2", invoice_number="1NV-2026-O101"))
    assert "DUPLICATE_EXACT" in rules(add(client, extractor, b"1", invoice_number="ZZ-9",
                                          vendor_name="Other", vendor_tax_id=None))


def test_override_needs_reason(client, extractor):
    inv = add(client, extractor, b"1", grand_total="9999.00")
    assert review(client, inv).status_code == 422
    assert review(client, inv, reason=REASON).json()["approval_status"] == "approved"


def test_edit_reverifies_and_approved_is_locked(client, extractor):
    inv = add(client, extractor, b"1", grand_total="9999.00")
    body = {k: inv[k] for k in NORMAL if k not in ("field_confidence", "unreadable_fields")}
    body.update(grand_total="12980.00", version=inv["version"])
    fixed = client.put(f"/api/invoices/{inv['id']}", json=body).json()
    assert fixed["verification_status"] == "pass"
    assert client.put(f"/api/invoices/{inv['id']}", json=body).status_code == 409  # stale
    approved = review(client, fixed).json()
    body.update(version=approved["version"], po_number="X")
    assert client.put(f"/api/invoices/{inv['id']}", json=body).status_code == 409
    assert client.post(f"/api/invoices/{inv['id']}/extract").status_code == 409


def test_ai_failure_then_retry(client, extractor):
    inv = upload(client).json()
    assert client.post(f"/api/invoices/{inv['id']}/extract").status_code == 502
    assert client.get(f"/api/invoices/{inv['id']}").json()["processing_status"] == "failed"
    extractor.next = NORMAL
    assert client.post(f"/api/invoices/{inv['id']}/extract").status_code == 200


def test_search_verify_url_and_invalid_input(client, extractor):
    inv = add(client, extractor, b"1")
    assert client.get("/api/invoices?q=marigold").json()["total"] == 1
    assert client.get("/api/invoices?q=%25nothing").json()["total"] == 0
    assert client.get("/api/invoices?approval_status=approved").json()["total"] == 0
    assert client.post(f"/api/invoices/{inv['id']}/verify").status_code == 200
    assert "token=" in client.get(f"/api/invoices/{inv['id']}/file-url").json()["url"]
    assert client.get("/api/invoices/not-a-uuid").status_code == 422
    assert client.get("/api/invoices/00000000-0000-0000-0000-000000000000").status_code == 404
    assert review(client, inv, "reject").status_code == 422


def test_concurrent_approvals_only_one_wins(client, extractor, sessions):
    pair = [add(client, extractor, c) for c in (b"1", b"2")]
    barrier = threading.Barrier(2)

    def approve(inv):
        with sessions() as db:
            barrier.wait()
            try:
                invoices.review(db, inv["id"], "approve", REASON, inv["version"], "c")
                return "approved"
            except AppError as exc:
                return exc.status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(map(str, pool.map(approve, pair))) == ["409", "approved"]


def test_concurrent_extraction_cannot_miss_duplicate(client, storage, sessions):
    ids = [upload(client, c).json()["id"] for c in (b"1", b"2")]
    barrier = threading.Barrier(2)

    class Together:
        def extract(self, data, mime):
            barrier.wait()
            from app.services.extraction import GeminiInvoice, to_extraction
            return to_extraction(GeminiInvoice(**NORMAL))

    def work(invoice_id):
        with sessions() as db:
            invoices.extract(db, storage, Together(), invoice_id, "c")

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(work, ids))
    found = [rules(client.get(f"/api/invoices/{i}").json()) for i in ids]
    assert any("DUPLICATE_EXACT" in r for r in found)


def test_database_constraint_holds_without_the_app(client, extractor, engine):
    for content in (b"1", b"2"):
        add(client, extractor, content)
    with pytest.raises(IntegrityError), engine.begin() as db:
        db.execute(text("update invoices set approval_status='approved'"))


def test_browser_roles_are_denied(engine):
    for role in ("anon", "authenticated"):
        with pytest.raises(ProgrammingError), engine.begin() as db:
            db.execute(text(f"set local role {role}"))
            db.execute(text("select * from invoices"))


def test_authentication(monkeypatch):
    settings = Settings(supabase_url="https://x.supabase.co", supabase_secret_key="sb_secret_test",
                        allowed_clerk_emails="clerk@example.com")
    app.dependency_overrides = {get_settings: lambda: settings}
    fake = SimpleNamespace(auth=SimpleNamespace(get_user=lambda token: SimpleNamespace(
        user=SimpleNamespace(email=f"{token}@example.com"))))
    monkeypatch.setattr(security, "supabase_client", lambda s: fake)
    http = TestClient(app)
    try:
        assert http.get("/api/invoices").status_code == 401
        for path in ("/api/dashboard/stats", "/api/invoices"):
            response = http.get(path, headers={"Authorization": "Bearer intruder"})
            assert response.status_code == 403
    finally:
        app.dependency_overrides = {}


def test_real_gemini_sdk_against_local_fake_server(monkeypatch):
    """Checks our request and response handling. It does NOT test Google's service."""
    seen = {}

    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            seen["path"] = self.path
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            body = json.dumps({"candidates": [{"content": {"parts": [
                {"text": json.dumps(NORMAL)}], "role": "model"}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    real = genai.Client
    monkeypatch.setattr(genai, "Client", lambda api_key, http_options: real(
        api_key=api_key, http_options=types.HttpOptions(
            base_url=f"http://127.0.0.1:{server.server_port}")))
    try:
        result = GeminiExtractor(Settings(gemini_api_key="k", gemini_model="my-model")) \
            .extract(b"%PDF-1.4", "application/pdf")
    finally:
        server.shutdown()
    assert "my-model:generateContent" in seen["path"]
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"
    assert str(result.data.grand_total) == "12980.00"
