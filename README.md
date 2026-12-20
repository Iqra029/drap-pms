# Post Marketing Surveillance Sample Logbook

Flow: Sample Receiver logs sample -> Lab Manager assigns tests -> Analyst enters values -> Pass/Fail -> PDF report

## Run on Windows (PowerShell)
Install Python 3.11 or newer and MySQL Server first. Open the project folder in VS Code.

    python -m venv venv
    .\venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env        # then edit .env and put your MySQL password
    python init_db.py             # creates database and first Lab Manager
    python ml/train_model.py      # creates the risk model
    python run.py                 # open http://127.0.0.1:5000

If activation is blocked, run: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

## Try it
1. Sign up one Sample Receiver and one Analyst.
2. Log in as the Lab Manager, open Users, approve both.
3. Receiver: New sample -> Send to Lab Manager.
4. Manager: Assign tests -> Send to Analyst.
5. Analyst: Enter values -> Report -> Generate PDF.

## Modules and files
| Member | Module | Files |
|---|---|---|
| 1 | Login and roles | routes/auth.py, routes/__init__.py |
| 1 | Product and manufacturer registry | models.py, routes/receiving.py |
| 1 | Sample receiving and cold chain | routes/receiving.py, templates/receiving_*.html |
| 1 | Label reader | services/ocr.py, static/js/main.js |
| 2 | Test assignment | routes/lab.py, services/test_specs.py |
| 2 | Results and out-of-spec check | routes/analyst.py, models.py |
| 2 | Risk prioritisation | services/risk.py, ml/train_model.py |
| 2 | Report and PDF | routes/reports.py, services/pdf_report.py |

## Important limits (mention in your report)
- The risk model is trained on invented (synthetic) data. Its score demonstrates the
  workflow and is not evidence about any real medicine or manufacturer.
  With 200+ real completed samples, run: python ml/train_model.py --from-db
- Test limits in services/test_specs.py are placeholders. Use the product's monograph.
- "Out of spec" detection is a limit check, not a machine learning anomaly detector.
- The QR code opens on this computer only. To scan from a phone, set BASE_URL to your
  computer's network address and start with: flask --app run:create_app run --host 0.0.0.0
  (only on a network you trust).
- This is a student prototype: no audit trail or password reset yet.
