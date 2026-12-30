"""Five synthetic invoices: what is printed on each, and a generator for the files."""
import io
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parents[2] / "documentation" / "test_invoices"


def line(description, quantity, unit_price, rate, tax, total):
    return dict(description=description, quantity=quantity, unit_price=unit_price,
                tax_rate=rate, tax_amount=tax, line_total=total)


def invoice(**values):
    base = dict.fromkeys(
        "vendor_name vendor_address vendor_tax_id invoice_number invoice_date due_date currency "
        "po_number subtotal tax_total discount grand_total amount_paid amount_due".split())
    return {**base, "line_items": [], "field_confidence": [], "unreadable_fields": [], **values}


NORMAL = invoice(
    vendor_name="Marigold Office Supplies Pvt Ltd", vendor_address="14 Sample Street, Testville",
    vendor_tax_id="TEST-GST-0001", invoice_number="INV-2026-0101", invoice_date="2026-12-01",
    due_date="2026-12-31", currency="INR", po_number="PO-4471", subtotal="11000.00",
    tax_total="1980.00", discount="0.00", grand_total="12980.00", amount_due="12980.00",
    line_items=[line("A4 paper, box", "20", "250.00", "18", "900.00", "5000.00"),
                line("Printer toner", "4", "1500.00", "18", "1080.00", "6000.00")])

SCENARIOS = [
    ("1_normal.pdf", "Correct invoice", NORMAL),
    ("2_wrong_total.pdf", "Grand total overstated by 450.00", invoice(
        vendor_name="Blue Harbour Cleaning Services", vendor_address="2 Demo Quay, Testville",
        vendor_tax_id="TEST-GST-0002", invoice_number="BH-774", invoice_date="2026-12-05",
        due_date="2027-01-04", currency="INR", subtotal="5500.00", tax_total="990.00",
        grand_total="6940.00", amount_due="6940.00",
        line_items=[line("Office deep clean", "10", "400.00", "18", "720.00", "4000.00"),
                    line("Window cleaning", "5", "300.00", "18", "270.00", "1500.00")])),
    ("3_missing_number.pdf", "No invoice number or tax ID", invoice(
        vendor_name="Greenfield Landscaping", vendor_address="9 Example Road, Testville",
        invoice_date="2026-12-10", due_date="2027-01-09", currency="INR", subtotal="3000.00",
        tax_total="540.00", grand_total="3540.00", amount_due="3540.00",
        line_items=[line("Park maintenance", "6", "500.00", "18", "540.00", "3000.00")])),
    ("4_duplicate_rescan.png", "Invoice 1 sent again as an image",
     {**NORMAL, "invoice_number": "INV 2026 0101"}),
    ("5_poor_scan.jpg", "Blurred, skewed scan with a blot over the invoice date", invoice(
        vendor_name="Sunrise Electricals", vendor_address="31 Trial Lane, Testville",
        vendor_tax_id="TEST-GST-0005", invoice_number="SE/0932", due_date="2027-01-11",
        currency="INR", subtotal="2400.00", tax_total="432.00", grand_total="2832.00",
        amount_due="2832.00", unreadable_fields=["invoice_date"],
        line_items=[line("LED tube fitting", "8", "300.00", "18", "432.00", "2400.00")])),
]


def text_lines(data):
    labels = [("Invoice number", "invoice_number"), ("Invoice date", "invoice_date"),
              ("Due date", "due_date"), ("Purchase order", "po_number"), ("Currency", "currency")]
    out = ["TAX INVOICE (SYNTHETIC TEST DATA)", "", data["vendor_name"], data["vendor_address"]]
    if data["vendor_tax_id"]:
        out.append(f"Tax ID: {data['vendor_tax_id']}")
    out.append("")
    shown = {"invoice_date": "2026-12-12"} if "invoice_date" in data["unreadable_fields"] else {}
    for label, key in labels:
        value = shown.get(key, data[key])
        if value:
            out.append(f"{label}: {value}")
    out += ["", "Description          Qty   Unit price   Tax %   Tax       Net total"]
    for item in data["line_items"]:
        out.append(f"{item['description']:<20} {item['quantity']:>3}   {item['unit_price']:>10}"
                   f"   {item['tax_rate']:>5}   {item['tax_amount']:>7}   {item['line_total']:>9}")
    out.append("")
    for label, key in [("Subtotal", "subtotal"), ("Discount", "discount"), ("Tax total", "tax_total"),
                       ("Grand total", "grand_total"), ("Amount due", "amount_due")]:
        if data[key]:
            out.append(f"{label}: {data[key]}")
    return out


def _image(data):
    image = Image.new("L", (1240, 1754), 255)
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
    for i, text in enumerate(text_lines(data)):
        draw.text((70, 90 + i * 40), text, font=font, fill=0)
        if text.startswith("Invoice date") and "invoice_date" in data["unreadable_fields"]:
            draw.ellipse((270, 82 + i * 40, 440, 122 + i * 40), fill=40)
    return image


def generate(folder: Path = OUT):
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(7)
    for name, _, data in SCENARIOS:
        path = folder / name
        if name.endswith(".pdf"):
            page = canvas.Canvas(str(path), pagesize=A4)
            page.setFont("Courier", 9)
            for i, text in enumerate(text_lines(data)):
                page.drawString(40, 800 - i * 18, text)
            page.save()
        elif name.endswith(".png"):
            _image(data).save(path)
        else:
            image = _image(data).rotate(2.3, fillcolor=235).filter(ImageFilter.GaussianBlur(1.3))
            pixels = image.load()
            for _n in range(60000):
                pixels[rng.randrange(1240), rng.randrange(1754)] = rng.randrange(80, 230)
            image.resize((930, 1315)).save(path, quality=38)


if __name__ == "__main__":
    generate()
    print(f"Wrote {len(SCENARIOS)} files to {OUT}")
