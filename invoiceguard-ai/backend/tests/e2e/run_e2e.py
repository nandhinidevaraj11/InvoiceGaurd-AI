"""Browser test of the whole app. Run from backend/:  python -m tests.e2e.run_e2e

Needs: a throwaway PostgreSQL database (TEST_DATABASE_URL), `npm install` in frontend/,
and `pip install playwright && playwright install chromium`. Tables are dropped.
"""
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from sqlalchemy import create_engine, text

from scripts.scenarios import OUT, generate

ROOT = Path(__file__).resolve().parents[3]
DB = os.getenv("TEST_DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/ig_test")
FAKE = "http://127.0.0.1:54321"
SHOTS = Path(os.getenv("E2E_SHOTS", "/tmp/ig-shots"))


def wait(url):
    for _ in range(100):
        try:
            urllib.request.urlopen(url, timeout=1)
            return
        except urllib.error.HTTPError:
            return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError(f"{url} did not start")


def main():
    generate()
    SHOTS.mkdir(exist_ok=True)
    if create_engine(DB).url.host not in ("localhost", "127.0.0.1"):
        sys.exit("Refusing to run: this test drops tables, so TEST_DATABASE_URL must be local.")
    with create_engine(DB).begin() as db:
        db.execute(text("""do $$ begin
          if not exists (select 1 from pg_roles where rolname='anon') then create role anon; end if;
          if not exists (select 1 from pg_roles where rolname='authenticated') then create role authenticated; end if;
        end $$"""))
        db.execute(text("drop table if exists invoice_line_items, invoice_verification_results, "
                        "invoice_review_history, invoices cascade"))
        db.exec_driver_sql((ROOT / "database" / "schema.sql").read_text())
    env = {**os.environ, "DATABASE_URL": DB, "SUPABASE_URL": FAKE,
           "SUPABASE_SECRET_KEY": "sb_secret_test", "GEMINI_API_KEY": "test-key",
           "GOOGLE_GEMINI_BASE_URL": FAKE, "ALLOWED_CLERK_EMAILS": "clerk@example.com",
           "CORS_ORIGINS": "http://127.0.0.1:4173"}
    web = {**os.environ, "VITE_API_URL": "http://127.0.0.1:8000", "VITE_SUPABASE_URL": FAKE,
           "VITE_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test"}
    subprocess.run(["npm", "run", "build"], cwd=ROOT / "frontend", env=web, check=True,
                   stdout=subprocess.DEVNULL)
    servers = [
        subprocess.Popen([sys.executable, "-m", "tests.e2e.fake_services"], cwd=ROOT / "backend"),
        subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000"],
                         cwd=ROOT / "backend", env=env, stdout=subprocess.DEVNULL),
        subprocess.Popen(["npx", "vite", "preview", "--host", "127.0.0.1", "--port", "4173",
                          "--strictPort"], cwd=ROOT / "frontend", stdout=subprocess.DEVNULL),
    ]
    try:
        for url in (FAKE, "http://127.0.0.1:8000/health", "http://127.0.0.1:4173"):
            wait(url)
        journey()
    finally:
        for server in servers:
            server.terminate()


def journey():
    app = "http://127.0.0.1:4173"
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def step(message):
            print("PASS", message, flush=True)

        def upload(name):
            page.get_by_role("link", name="Upload", exact=True).click()
            page.locator("input[type=file]").set_input_files(OUT / name)
            page.wait_for_url("**/invoices/*")
            expect(page.get_by_role("heading", name="Checks")).to_be_visible()

        page.goto(app)
        page.get_by_label("Email").fill("clerk@example.com")
        page.get_by_label("Password").fill("test-password")
        page.get_by_role("button", name="Sign in").click()
        expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
        step("sign in")

        upload("1_normal.pdf")
        expect(page.get_by_text("All checks passed")).to_be_visible()
        page.get_by_role("button", name="Approve").click()
        expect(page.get_by_text("Approved", exact=True).first).to_be_visible()
        step("upload, extract, verify and approve a correct invoice")

        upload("4_duplicate_rescan.png")
        expect(page.get_by_text("Possible duplicate. Check before paying.")).to_be_visible()
        page.screenshot(path=SHOTS / "duplicate.png")
        page.get_by_role("button", name="Approve").click()
        expect(page.get_by_text("Give a reason of at least")).to_be_visible()
        page.get_by_label("Reason").fill("Trying to override the duplicate")
        page.get_by_role("button", name="Approve").click()
        expect(page.get_by_text("cannot be approved twice")).to_be_visible()
        page.get_by_role("button", name="Reject").click()
        expect(page.get_by_text("Rejected", exact=True).first).to_be_visible()
        step("duplicate flagged, double approval blocked, rejected by clerk")

        upload("2_wrong_total.pdf")
        expect(page.get_by_text("Grand total is 6940.00")).to_be_visible()
        page.get_by_role("button", name="Edit details").click()
        page.get_by_label("Grand total").fill("6490.00")
        page.get_by_label("Amount due").fill("6490.00")
        page.get_by_role("button", name="Save and recheck").click()
        expect(page.get_by_text("All checks passed")).to_be_visible()
        step("wrong total detected, corrected and rechecked")

        upload("3_missing_number.pdf")
        expect(page.get_by_text("Invoice number is missing.")).to_be_visible()
        upload("5_poor_scan.jpg")
        expect(page.get_by_text("could not be read reliably")).to_be_visible()
        step("missing and unreadable fields shown")

        page.get_by_role("link", name="Invoices", exact=True).click()
        page.get_by_label("Search").fill("marigold")
        expect(page.get_by_text("2 invoices")).to_be_visible()
        page.get_by_role("link", name="Dashboard").click()
        expect(page.get_by_text("Recent activity")).to_be_visible()
        expect(page.get_by_text("Total invoices")).to_be_visible()
        page.screenshot(path=SHOTS / "dashboard.png")
        step("search and dashboard")

        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("link", name="Invoices", exact=True).click()
        page.get_by_role("link", name="Blue Harbour Cleaning Services").click()
        expect(page.get_by_role("heading", name="Checks")).to_be_visible()
        width = page.evaluate("document.documentElement.scrollWidth")
        page.screenshot(path=SHOTS / "mobile.png", full_page=True)
        assert width <= 390, f"mobile page scrolls sideways: {width}px"
        step("mobile layout without sideways scrolling")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
