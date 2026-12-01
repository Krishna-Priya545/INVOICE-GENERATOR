# Ledgerly — Smart Invoice Generator

A standalone Flask invoice generator with a responsive UI, six themes, live totals, optional benefits/subscriptions, encrypted PDF download, and Gmail delivery.

## Requirements
- Python 3.10+
- macOS, Windows, or Linux
- Gmail account with 2-Step Verification and a Google App Password (email feature only)

## Run on macOS / Linux

```bash
cd smart-invoice-generator
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with your company information. For email, fill in `MAIL_USERNAME` and `MAIL_PASSWORD` with a Google App Password.

Start the app:

```bash
python app.py
```

Open http://127.0.0.1:5000

## Run on Windows

```powershell
py -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python app.py
```

## PDF password
The customer's phone number is used as the PDF password. Non-digit characters are removed, so `+91 98765-43210` becomes `919876543210`. The password is included in the email body as requested.

## Email setup
For Gmail, enable 2-Step Verification and create an App Password in your Google Account security settings. Put that App Password in `.env`. Do not use your normal Gmail account password.

## Important notes
- Tax is calculated as a percentage of the item subtotal.
- The server recalculates totals; it does not trust browser totals.
- Invoice numbers must be unique.
- Signature/seal uploads are limited to image files and removed after PDF generation/email attempt.
- The SQLite database is created automatically as `invoices.db`.
- This is a local starter project. Before public deployment, add CSRF protection, authentication/authorization if needed, rate limits, HTTPS, stronger secrets management, and a retention policy.
- For actual GST compliance, verify your tax rate, invoice numbering, HSN/SAC, and statutory fields with a qualified accountant.
