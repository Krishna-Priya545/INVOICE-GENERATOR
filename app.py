import base64
import requests
import os
import re
import smtplib
import sqlite3
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

from flask import Flask, jsonify, redirect, render_template, request, send_file, url_for
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from werkzeug.utils import secure_filename

DB_PATH = BASE_DIR / "invoices.db"
GENERATED_DIR = BASE_DIR / "generated_invoices"
BRANDING_DIR = BASE_DIR / "static" / "uploads" / "branding"

GENERATED_DIR.mkdir(parents=True, exist_ok=True)
BRANDING_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

TEMPLATES = {
    "standard": {
        "key": "standard",
        "name": "Standard",
        "bg": "#eff6ff",
        "label": "#1d4ed8",
        "font": "#0f172a",
    },
    "spreadsheet": {
        "key": "spreadsheet",
        "name": "Spreadsheet",
        "bg": "#f1f5f9",
        "label": "#0f172a",
        "font": "#0f172a",
    },
    "continental": {
        "key": "continental",
        "name": "Continental",
        "bg": "#fef3c7",
        "label": "#92400e",
        "font": "#1c1917",
    },
    "compact": {
        "key": "compact",
        "name": "Compact",
        "bg": "#ecfdf5",
        "label": "#047857",
        "font": "#064e3b",
    },
}

app = Flask(__name__)
app.config["SECRET_KEY"] = (
    os.environ.get("FLASK_SECRET_KEY")
    or os.environ.get("SECRET_KEY")
    or "smart-invoice-secret-key"
)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS branding (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                logo_path TEXT,
                signature_path TEXT,
                updated_at TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO branding (id, logo_path, signature_path, updated_at)
            VALUES (1, NULL, NULL, ?)
            """,
            (datetime.now().isoformat(),),
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_number TEXT NOT NULL UNIQUE,
                customer_id TEXT,
                customer_name TEXT NOT NULL,
                phone_number TEXT,
                email_address TEXT,
                billing_address TEXT,
                billing_date TEXT NOT NULL,
                due_date TEXT,
                gst_status TEXT NOT NULL,
                payment_mode TEXT NOT NULL,
                amount_paid REAL NOT NULL DEFAULT 0,
                subtotal REAL NOT NULL DEFAULT 0,
                gst_amount REAL NOT NULL DEFAULT 0,
                grand_total REAL NOT NULL DEFAULT 0,
                balance_due REAL NOT NULL DEFAULT 0,
                remarks TEXT,
                template_key TEXT NOT NULL DEFAULT 'standard',
                bg_color TEXT NOT NULL DEFAULT '#eff6ff',
                label_color TEXT NOT NULL DEFAULT '#1d4ed8',
                font_color TEXT NOT NULL DEFAULT '#0f172a',
                logo_path TEXT,
                signature_path TEXT,
                pdf_filename TEXT NOT NULL,
                email_sent INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS invoice_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER NOT NULL,
                item_type TEXT NOT NULL,
                custom_type TEXT,
                description TEXT NOT NULL,
                qty REAL NOT NULL,
                price REAL NOT NULL,
                line_total REAL NOT NULL,
                FOREIGN KEY (invoice_id) REFERENCES invoices (id) ON DELETE CASCADE
            )
            """
        )


def is_valid_hex_color(value):
    return bool(value and re.fullmatch(r"#[0-9a-fA-F]{6}", value.strip()))


def save_branding_file(file_storage, prefix):
    if not file_storage or not file_storage.filename:
        return None
    raw_name = secure_filename(file_storage.filename)
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        ext = ".png"
    target_path = BRANDING_DIR / f"{prefix}{ext}"
    for existing in BRANDING_DIR.glob(f"{prefix}.*"):
        if existing != target_path:
            existing.unlink(missing_ok=True)
    file_storage.save(target_path)
    return str(target_path.relative_to(BASE_DIR))


def get_branding():
    with get_db() as conn:
        row = conn.execute("SELECT * FROM branding WHERE id = 1").fetchone()
    if not row:
        return {"logo_path": None, "signature_path": None}
    logo_path = (
        row["logo_path"]
        if row["logo_path"] and (BASE_DIR / row["logo_path"]).exists()
        else None
    )
    sig_path = (
        row["signature_path"]
        if row["signature_path"] and (BASE_DIR / row["signature_path"]).exists()
        else None
    )
    return {"logo_path": logo_path, "signature_path": sig_path}


def update_branding(logo_path=None, signature_path=None):
    current = get_branding()
    next_logo = logo_path if logo_path is not None else current["logo_path"]
    next_sig = signature_path if signature_path is not None else current["signature_path"]
    with get_db() as conn:
        conn.execute(
            """
            UPDATE branding
            SET logo_path = ?, signature_path = ?, updated_at = ?
            WHERE id = 1
            """,
            (next_logo, next_sig, datetime.now().isoformat()),
        )
    return {"logo_path": next_logo, "signature_path": next_sig}


def generate_invoice_number():
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    with get_db() as conn:
        count = conn.execute("SELECT COUNT(*) AS cnt FROM invoices").fetchone()["cnt"] + 1
    return f"INV-{stamp}-{count:03d}"


def build_invoice_pdf(data, output_pdf_path):
    raw_pdf_path = str(output_pdf_path).replace(".pdf", "_raw.pdf")
    tpl_key = data.get("template_key", "standard")
    margin_mm = 11 * mm if tpl_key == "compact" else 16 * mm

    doc = SimpleDocTemplate(
        raw_pdf_path,
        pagesize=A4,
        rightMargin=margin_mm,
        leftMargin=margin_mm,
        topMargin=margin_mm,
        bottomMargin=margin_mm,
    )

    tpl = TEMPLATES.get(tpl_key, TEMPLATES["standard"])
    bg_hex = data.get("bg_color") if is_valid_hex_color(data.get("bg_color")) else tpl["bg"]
    label_hex = data.get("label_color") if is_valid_hex_color(data.get("label_color")) else tpl["label"]
    font_hex = data.get("font_color") if is_valid_hex_color(data.get("font_color")) else tpl["font"]

    bg_color = colors.HexColor(bg_hex)
    label_color = colors.HexColor(label_hex)
    font_color = colors.HexColor(font_hex)

    body_size = 8.5 if tpl_key == "compact" else 9.5
    title_size = 16 if tpl_key == "compact" else 20

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "InvTitle",
        parent=styles["Heading1"],
        fontSize=title_size,
        textColor=font_color,
        spaceAfter=4,
    )
    label_style = ParagraphStyle(
        "LabelTxt",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=label_color,
        leading=12,
    )
    normal_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=body_size,
        textColor=font_color,
        leading=13 if tpl_key == "compact" else 14,
    )
    right_style = ParagraphStyle(
        "Right",
        parent=normal_style,
        alignment=TA_RIGHT,
    )

    elements = []
    avail_w = A4[0] - (2 * margin_mm)

    company_name = os.environ.get("COMPANY_NAME", "Smart Invoice")
    company_addr = os.environ.get("COMPANY_ADDRESS", "")
    company_gstin = os.environ.get("COMPANY_GSTIN", "")

    left_header = []
    logo_abs = BASE_DIR / data["logo_path"] if data.get("logo_path") else None
    if logo_abs and logo_abs.exists():
        img = RLImage(str(logo_abs), width=34 * mm, height=15 * mm, kind="proportional")
        left_header.append(img)
        left_header.append(Spacer(1, 3))
    left_header.append(Paragraph(f"<b>{company_name}</b>", normal_style))
    if company_addr:
        left_header.append(Paragraph(company_addr, label_style))
    if company_gstin:
        left_header.append(Paragraph(f"GSTIN: {company_gstin}", label_style))

    inv_heading = "<b>TAX INVOICE</b>" if data["gst_status"] != "No GST" else "<b>INVOICE</b>"
    right_header = [
        Paragraph(inv_heading, title_style),
        Paragraph(f"<b>Invoice #:</b> {data['invoice_number']}", right_style),
        Paragraph(f"<b>Invoice Date:</b> {data['billing_date']}", right_style),
        Paragraph(f"<b>Due Date:</b> {data['due_date'] or 'On Receipt'}", right_style),
    ]

    header_table = Table([[left_header, right_header]], colWidths=[avail_w * 0.54, avail_w * 0.46])
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ]
        )
    )
    elements.append(header_table)
    elements.append(Spacer(1, (5 if tpl_key == "compact" else 8) * mm))

    bill_to_lines = [
        Paragraph("<b>BILL TO</b>", label_style),
        Paragraph(f"<b>{data['customer_name']}</b>", normal_style),
    ]
    if data.get("customer_id"):
        bill_to_lines.append(Paragraph(f"Customer ID: {data['customer_id']}", label_style))
    if data.get("billing_address"):
        bill_to_lines.append(Paragraph(data["billing_address"].replace("\n", "<br/>"), normal_style))
    if data.get("phone_number"):
        bill_to_lines.append(Paragraph(f"Phone: {data['phone_number']}", label_style))
    if data.get("email_address"):
        bill_to_lines.append(Paragraph(f"Email: {data['email_address']}", label_style))

    bill_table = Table([[bill_to_lines]], colWidths=[avail_w])
    bill_style_cmds = [
        ("BACKGROUND", (0, 0), (-1, -1), bg_color),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0, 0), (-1, -1), 6 if tpl_key == "compact" else 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6 if tpl_key == "compact" else 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]
    if tpl_key == "continental":
        bill_style_cmds.append(("LINEBEFORE", (0, 0), (0, -1), 3.5, label_color))
    bill_table.setStyle(TableStyle(bill_style_cmds))
    elements.append(bill_table)
    elements.append(Spacer(1, (5 if tpl_key == "compact" else 8) * mm))

    table_data = [["#", "TYPE", "ITEM & DESCRIPTION", "QTY", "RATE (INR)", "AMOUNT (INR)"]]
    for idx, item in enumerate(data["items"], start=1):
        line_total = item["qty"] * item["price"]
        item_type = (
            item.get("custom_type")
            if item.get("item_type") == "Others" and item.get("custom_type")
            else item.get("item_type", "Product")
        )
        table_data.append(
            [
                str(idx),
                item_type,
                item["description"],
                f"{item['qty']:g}",
                f"{item['price']:,.2f}",
                f"{line_total:,.2f}",
            ]
        )

    items_table = Table(
        table_data,
        colWidths=[
            avail_w * 0.06,
            avail_w * 0.14,
            avail_w * 0.36,
            avail_w * 0.10,
            avail_w * 0.17,
            avail_w * 0.17,
        ],
        repeatRows=1,
    )
    row_pad = 4 if tpl_key == "compact" else 7
    row_bg_cycle = (
        [colors.white, bg_color] if tpl_key == "spreadsheet" else [colors.white, colors.white]
    )
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), bg_color),
                ("TEXTCOLOR", (0, 0), (-1, 0), label_color),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("FONTSIZE", (0, 1), (-1, -1), body_size),
                ("TEXTCOLOR", (0, 1), (-1, -1), font_color),
                ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), row_bg_cycle),
                ("TOPPADDING", (0, 0), (-1, -1), row_pad),
                ("BOTTOMPADDING", (0, 0), (-1, -1), row_pad),
            ]
        )
    )
    elements.append(items_table)
    elements.append(Spacer(1, (4 if tpl_key == "compact" else 6) * mm))

    totals_rows = [
        ["Subtotal", f"INR {data['subtotal']:,.2f}"],
    ]
    if data["gst_status"] != "No GST":
        totals_rows.append(
            [
                f"GST Tag ({data['gst_status']})",
                f"INR {data['gst_amount']:,.2f}",
            ]
        )
    totals_rows.extend(
        [
            ["Total Amount", f"INR {data['grand_total']:,.2f}"],
            ["Paid Amount", f"INR {data['amount_paid']:,.2f}"],
            ["Balance Amount", f"INR {data['balance_due']:,.2f}"],
        ]
    )

    totals_table = Table(totals_rows, colWidths=[56 * mm, 36 * mm], hAlign="RIGHT")
    totals_cmds = [
        ("FONTSIZE", (0, 0), (-1, -1), body_size),
        ("TEXTCOLOR", (0, 0), (-1, -1), font_color),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("LINEABOVE", (0, -3), (-1, -3), 0.8, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0, -3), (-1, -3), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), bg_color),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("TOPPADDING", (0, 0), (-1, -1), 4 if tpl_key == "compact" else 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4 if tpl_key == "compact" else 5),
    ]
    if tpl_key == "spreadsheet":
        totals_cmds.append(("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#cbd5e1")))
    totals_table.setStyle(TableStyle(totals_cmds))
    elements.append(totals_table)
    elements.append(Spacer(1, (6 if tpl_key == "compact" else 10) * mm))

    remarks_block = []
    if data.get("remarks"):
        remarks_block.append(Paragraph("<b>Remarks / Notes:</b>", normal_style))
        remarks_block.append(Paragraph(data["remarks"].replace("\n", "<br/>"), label_style))

    auth_block = []
    sig_abs = BASE_DIR / data["signature_path"] if data.get("signature_path") else None
    if sig_abs and sig_abs.exists():
        auth_block.append(RLImage(str(sig_abs), width=34 * mm, height=15 * mm, kind="proportional"))
    auth_block.append(Paragraph("<b>Authorized Signatory</b>", right_style))

    footer_table = Table([[remarks_block, auth_block]], colWidths=[avail_w * 0.58, avail_w * 0.42])
    footer_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ]
        )
    )
    elements.append(footer_table)

    doc.build(elements)

    digits = re.sub(r"\D", "", data.get("phone_number") or "")
    if digits:
        reader = PdfReader(raw_pdf_path)
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        writer.encrypt(user_password=digits, owner_password=digits, algorithm="AES-256")
        with open(output_pdf_path, "wb") as f_out:
            writer.write(f_out)
        os.remove(raw_pdf_path)
    else:
        os.replace(raw_pdf_path, output_pdf_path)


def send_invoice_email(invoice_row, pdf_path):
    recipient = (invoice_row["email_address"] or "").strip()
    if not recipient:
        return False, "No customer email address on this invoice."

    digits = re.sub(r"\D", "", invoice_row["phone_number"] or "")
    pwd_hint = (
        "Your PDF is password-protected using the digits of your registered phone number."
        if digits
        else "Your PDF has no password protection."
    )

    subject = (
        f"Invoice {invoice_row['invoice_number']} from "
        f"{os.environ.get('COMPANY_NAME', 'Smart Invoice')}"
    )
    body_text = (
        f"Hello {invoice_row['customer_name']},\n\n"
        f"Please find attached invoice {invoice_row['invoice_number']} "
        f"for ₹{invoice_row['grand_total']:,.2f} (Balance Due: ₹{invoice_row['balance_due']:,.2f}).\n"
        f"{pwd_hint}\n\n"
        "Thank you!"
    )
    body_html = body_text.replace("\n", "<br>")

    brevo_api_key = os.environ.get("BREVO_API_KEY", "").strip()
    brevo_sender = (
        os.environ.get("BREVO_SENDER_EMAIL")
        or os.environ.get("MAIL_DEFAULT_SENDER")
        or os.environ.get("MAIL_USERNAME")
        or ""
    ).strip()

    if brevo_api_key:
        if not brevo_sender:
            return (
                False,
                "Brevo is configured, but BREVO_SENDER_EMAIL (or MAIL_USERNAME) is missing.",
            )

        payload = {
            "sender": {
                "name": os.environ.get("COMPANY_NAME", "Smart Invoice").strip(),
                "email": brevo_sender,
            },
            "to": [{"email": recipient, "name": invoice_row["customer_name"] or recipient}],
            "subject": subject,
            "htmlContent": body_html,
            "textContent": body_text,
        }

        pdf_file_path = Path(pdf_path)
        if pdf_file_path.exists():
            with open(pdf_file_path, "rb") as f_pdf:
                encoded_pdf = base64.b64encode(f_pdf.read()).decode("utf-8")
            payload["attachment"] = [
                {
                    "content": encoded_pdf,
                    "name": invoice_row["pdf_filename"],
                }
            ]

        try:
            response = requests.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "accept": "application/json",
                    "content-type": "application/json",
                    "api-key": brevo_api_key,
                },
                json=payload,
                timeout=20,
            )
            if response.status_code in (200, 201, 202):
                return True, f"Invoice emailed to {recipient}."
            return False, f"Email error: Brevo API ({response.status_code}) {response.text}"
        except Exception as exc:
            return False, f"Email error: {exc}"

    smtp_host = (
        os.environ.get("MAIL_SERVER")
        or os.environ.get("SMTP_HOST")
        or "smtp.gmail.com"
    )
    smtp_port = int(
        os.environ.get("MAIL_PORT")
        or os.environ.get("SMTP_PORT")
        or "587"
    )
    smtp_user = (
        os.environ.get("MAIL_USERNAME")
        or os.environ.get("SMTP_USER")
        or ""
    ).strip()
    smtp_pass = (
        os.environ.get("MAIL_APP_PASSWORD")
        or os.environ.get("SMTP_PASS")
        or ""
    ).strip()
    sender = (
        os.environ.get("MAIL_DEFAULT_SENDER")
        or os.environ.get("SMTP_FROM")
        or smtp_user
    ).strip()

    if not smtp_user or not smtp_pass:
        return (
            False,
            "Email is not configured. Set BREVO_API_KEY (recommended on Render) or MAIL_USERNAME and MAIL_APP_PASSWORD.",
        )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient
    msg.set_content(body_text)

    with open(pdf_path, "rb") as f_pdf:
        msg.add_attachment(
            f_pdf.read(),
            maintype="application",
            subtype="pdf",
            filename=invoice_row["pdf_filename"],
        )

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True, f"Invoice emailed to {recipient}."
    except Exception as exc:
        return False, f"Email error: {exc}"


@app.route("/", methods=["GET"])
def index():
    branding = get_branding()
    with get_db() as conn:
        invoices = conn.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()
        stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_count,
                COALESCE(SUM(grand_total), 0) AS total_billed,
                COALESCE(SUM(amount_paid), 0) AS total_collected,
                COALESCE(SUM(balance_due), 0) AS total_pending
            FROM invoices
            """
        ).fetchone()

    return render_template(
        "index.html",
        templates=TEMPLATES,
        default_template=TEMPLATES["standard"],
        company_name=os.environ.get("COMPANY_NAME", "Smart Invoice"),
        branding=branding,
        invoices=invoices,
        stats=stats,
        today_str=datetime.now().strftime("%Y-%m-%d"),
    )


@app.route("/create-invoice", methods=["POST"])
def create_invoice():
    raw_customer_id = request.form.get("customer_id", "").strip()
    raw_invoice_number = request.form.get("invoice_number", "").strip()
    customer_name = request.form.get("customer_name", "").strip()
    phone_number = request.form.get("phone_number", "").strip()
    email_address = request.form.get("email_address", "").strip()
    billing_address = request.form.get("billing_address", "").strip()
    billing_date = request.form.get("billing_date", "").strip() or datetime.now().strftime("%Y-%m-%d")
    due_date = request.form.get("due_date", "").strip()
    gst_status = request.form.get("gst_status", "No GST").strip()
    payment_mode = request.form.get("payment_mode", "UPI").strip()
    amount_paid = float(request.form.get("amount_paid") or 0)
    remarks = request.form.get("remarks", "").strip()
    send_email_flag = request.form.get("send_email") == "on"

    errors = []

    # 1 & 2. Customer Name: required, non-empty, alphabets (and spaces) only
    if not customer_name:
        errors.append("Customer name is required.")
    elif not re.fullmatch(r"[A-Za-z ]+", customer_name):
        errors.append("Customer name must contain only alphabets and spaces.")

    # 3. Phone Number: required, 10 digits
    phone_digits = re.sub(r"\D", "", phone_number)
    if not phone_digits:
        errors.append("Phone number is required.")
    elif not re.fullmatch(r"\d{10}", phone_digits):
        errors.append("Phone number must be 10 digits.")
    phone_number = phone_digits

    # 4. Email Address: required and valid format
    if not email_address:
        errors.append("Customer email address is required.")
    elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email_address):
        errors.append("Please enter a valid customer email address.")

    # 5. Due Date: must be on or after billing date if provided
    if due_date and billing_date and due_date < billing_date:
        errors.append("Due date must be on or after the billing date.")

    # 6. Customer ID & Invoice Number: integers only if provided
    if raw_customer_id and not re.fullmatch(r"\d+", raw_customer_id):
        errors.append("Customer ID must contain integers only.")
    if raw_invoice_number and not re.fullmatch(r"\d+", raw_invoice_number):
        errors.append("Invoice number must contain integers only.")

    if errors:
        return jsonify({"ok": False, "errors": errors}), 400

    customer_id = raw_customer_id
    invoice_number = raw_invoice_number or generate_invoice_number()

    tpl_key = request.form.get("template_key", "standard").strip()
    if tpl_key not in TEMPLATES:
        tpl_key = "standard"

    tpl = TEMPLATES[tpl_key]
    bg_color = request.form.get("bg_color", tpl["bg"]).strip()
    label_color = request.form.get("label_color", tpl["label"]).strip()
    font_color = request.form.get("font_color", tpl["font"]).strip()

    if not is_valid_hex_color(bg_color):
        bg_color = tpl["bg"]
    if not is_valid_hex_color(label_color):
        label_color = tpl["label"]
    if not is_valid_hex_color(font_color):
        font_color = tpl["font"]

    logo_file = request.files.get("company_logo") or request.files.get("logo")
    sig_file = request.files.get("authorized_signature") or request.files.get("signature")
    saved_logo = save_branding_file(logo_file, "company_logo")
    saved_sig = save_branding_file(sig_file, "authorized_signature")
    branding = update_branding(logo_path=saved_logo, signature_path=saved_sig)

    item_types = request.form.getlist("item_type[]")
    custom_types = request.form.getlist("item_custom_type[]")
    descriptions = request.form.getlist("item_description[]")
    qtys = request.form.getlist("item_qty[]")
    prices = request.form.getlist("item_price[]")

    items = []
    subtotal = 0.0
    for i, desc in enumerate(descriptions):
        desc_clean = (desc or "").strip()
        qty_val = float(qtys[i] or 0) if i < len(qtys) else 0.0
        price_val = float(prices[i] or 0) if i < len(prices) else 0.0
        item_t = item_types[i].strip() if i < len(item_types) else "Product"
        custom_t = custom_types[i].strip() if i < len(custom_types) else ""

        if item_t == "Others" and not custom_t:
            return "Please enter a custom value when 'Others' is selected.", 400

        if not desc_clean and qty_val == 0 and price_val == 0 and item_t != "Others":
            continue

        line_total = round(qty_val * price_val, 2)
        subtotal = round(subtotal + line_total, 2)
        items.append(
            {
                "item_type": item_t,
                "custom_type": custom_t,
                "description": desc_clean or "Item",
                "qty": qty_val,
                "price": price_val,
                "line_total": line_total,
            }
        )

    if not items:
        items.append(
            {
                "item_type": "Service",
                "custom_type": "",
                "description": "General Service",
                "qty": 1.0,
                "price": 0.0,
                "line_total": 0.0,
            }
        )

    gst_amount = 0.0
    grand_total = round(subtotal + gst_amount, 2)
    paid_clean = round(max(amount_paid, 0.0), 2)
    balance_due = round(max(grand_total - paid_clean, 0.0), 2)

    pdf_filename = f"{secure_filename(invoice_number)}.pdf"
    pdf_path = GENERATED_DIR / pdf_filename

    pdf_payload = {
        "invoice_number": invoice_number,
        "customer_id": customer_id,
        "customer_name": customer_name,
        "phone_number": phone_number,
        "email_address": email_address,
        "billing_address": billing_address,
        "billing_date": billing_date,
        "due_date": due_date,
        "gst_status": gst_status,
        "payment_mode": payment_mode,
        "amount_paid": paid_clean,
        "subtotal": subtotal,
        "gst_amount": gst_amount,
        "grand_total": grand_total,
        "balance_due": balance_due,
        "remarks": remarks,
        "template_key": tpl_key,
        "bg_color": bg_color,
        "label_color": label_color,
        "font_color": font_color,
        "logo_path": branding["logo_path"],
        "signature_path": branding["signature_path"],
        "items": items,
    }

    build_invoice_pdf(pdf_payload, pdf_path)

    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO invoices (
                invoice_number, customer_id, customer_name, phone_number, email_address,
                billing_address, billing_date, due_date, gst_status, payment_mode,
                amount_paid, subtotal, gst_amount, grand_total, balance_due,
                remarks, template_key, bg_color, label_color, font_color,
                logo_path, signature_path, pdf_filename, email_sent, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                invoice_number,
                customer_id,
                customer_name,
                phone_number,
                email_address,
                billing_address,
                billing_date,
                due_date,
                gst_status,
                payment_mode,
                paid_clean,
                subtotal,
                gst_amount,
                grand_total,
                balance_due,
                remarks,
                tpl_key,
                bg_color,
                label_color,
                font_color,
                branding["logo_path"],
                branding["signature_path"],
                pdf_filename,
                datetime.now().isoformat(),
            ),
        )
        invoice_id = cur.lastrowid

        for it in items:
            conn.execute(
                """
                INSERT INTO invoice_items (
                    invoice_id, item_type, custom_type, description, qty, price, line_total
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    invoice_id,
                    it["item_type"],
                    it["custom_type"],
                    it["description"],
                    it["qty"],
                    it["price"],
                    it["line_total"],
                ),
            )

        if send_email_flag:
            row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
            ok, _ = send_invoice_email(row, pdf_path)
            if ok:
                conn.execute("UPDATE invoices SET email_sent = 1 WHERE id = ?", (invoice_id,))

    return redirect(url_for("index"))


@app.route("/download-invoice/<int:invoice_id>", methods=["GET"])
def download_invoice(invoice_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if not row:
        return "Invoice not found", 404
    pdf_path = GENERATED_DIR / row["pdf_filename"]
    if not pdf_path.exists():
        return "PDF file missing on disk", 404
    return send_file(pdf_path, as_attachment=True, download_name=row["pdf_filename"])


@app.route("/email-invoice/<int:invoice_id>", methods=["POST"])
def email_invoice_route(invoice_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not row:
            return jsonify({"ok": False, "message": "Invoice not found."}), 404
        pdf_path = GENERATED_DIR / row["pdf_filename"]
        if not pdf_path.exists():
            return jsonify({"ok": False, "message": "PDF file missing on disk."}), 404
        ok, message = send_invoice_email(row, pdf_path)
        if ok:
            conn.execute("UPDATE invoices SET email_sent = 1 WHERE id = ?", (invoice_id,))
    return jsonify({"ok": ok, "message": message})


@app.route("/delete-invoice/<int:invoice_id>", methods=["POST"])
def delete_invoice_route(invoice_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not row:
            return jsonify({"ok": False, "message": "Invoice not found."}), 404

        pdf_filename = row["pdf_filename"]
        conn.execute("DELETE FROM invoice_items WHERE invoice_id = ?", (invoice_id,))
        conn.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))

        stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_count,
                COALESCE(SUM(grand_total), 0) AS total_billed,
                COALESCE(SUM(amount_paid), 0) AS total_collected,
                COALESCE(SUM(balance_due), 0) AS total_pending
            FROM invoices
            """
        ).fetchone()

    if pdf_filename:
        pdf_path = GENERATED_DIR / pdf_filename
        if pdf_path.exists():
            pdf_path.unlink(missing_ok=True)

    return jsonify(
        {
            "ok": True,
            "message": f"Invoice {row['invoice_number']} removed.",
            "stats": {
                "total_count": stats["total_count"],
                "total_billed": float(stats["total_billed"] or 0),
                "total_collected": float(stats["total_collected"] or 0),
                "total_pending": float(stats["total_pending"] or 0),
            },
        }
    )


init_db()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)