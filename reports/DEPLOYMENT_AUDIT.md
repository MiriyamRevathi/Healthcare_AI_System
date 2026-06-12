# Streamlit Community Cloud Deployment Audit

Audit date: 2026-06-12

## Deployment Objective

Make the AI-Powered Healthcare Prediction and Resource Management System deployment-ready for Streamlit Community Cloud without adding product features, redesigning UI, or changing healthcare business logic.

## Issues Found

| Area | Issue | Risk | Status |
|---|---|---|---|
| Startup folders | Runtime folders were assumed to exist | Fresh Cloud deploy could fail on upload/report/write operations | Fixed |
| JSON storage | Missing or empty JSON files were returned as defaults but not always created | Fresh deploy could run without required stores on disk | Fixed |
| Model loading | Existing model files could fail to unpickle due to package/version mismatch | Prediction pages could crash | Fixed with existing fallback scoring |
| OCR upload paths | OCR analysis stored absolute runtime file paths | Paths could break after Cloud restart/redeploy | Fixed to store relative `reports/...` paths |
| Prophet dependency | Prophet was listed as required while code already has fallback | Heavy Cloud build/memory risk | Removed from requirements |
| Generated artifacts | Local generated reports/logs were not fully ignored | Accidental deployment of runtime artifacts/private reports | Fixed in `.gitignore` |
| Python version | No runtime pin existed | Cloud could choose a Python version with weaker OCR/XGBoost wheel support | Fixed with `runtime.txt` |
| Optional OpenAI | OpenAI package/key may be missing | Chatbot could fail if not handled | Already safe; verified fallback |
| ReportLab | PDF generation needed verification | Report downloads could fail | Verified |
| Analytics | JSON-backed dashboards needed empty-store tolerance | Fresh deployment dashboards could fail | Verified |

## Files Modified

- `.gitignore`
- `requirements.txt`
- `runtime.txt`
- `utils/deployment.py`
- `utils/storage.py`
- `utils/ui.py`
- `utils/prediction_engine.py`
- `utils/outcome_engine.py`
- `utils/ocr_engine.py`
- `reports/DEPLOYMENT_AUDIT.md`

## Startup Validation Added

New module: `utils/deployment.py`

Automatic checks now run from `configure_page()` on every Streamlit page:

- Creates required folders:
  - `data/`
  - `reports/`
  - `reports/generated/`
  - `assets/`
  - `datasets/`
  - `models/`
- Creates required JSON files when missing or empty:
  - `appointments.json`
  - `beds.json`
  - `chat_history.json`
  - `doctors.json`
  - `emergency_alerts.json`
  - `outcomes.json`
  - `patients.json`
  - `predictions.json`
  - `report_analysis.json`
  - `resources.json`
  - `staff.json`
  - `treatment_recommendations.json`
  - `users.json`
- Checks expected model files:
  - `diabetes_model.pkl`
  - `heart_model.pkl`
  - `kidney_model.pkl`
  - `outcome_model.pkl`
- Checks optional imports:
  - EasyOCR/OpenCV/Pillow
  - PyMuPDF
  - OpenAI
  - Prophet

## Requirements Status

Clean production requirements:

```txt
streamlit>=1.35,<2.0
pandas>=2.2,<3.0
numpy>=1.26,<3.0
scikit-learn>=1.4,<1.8
joblib>=1.4,<2.0
bcrypt>=4.1,<5.0
plotly>=5.22,<7.0
xgboost>=2.0,<4.0
easyocr>=1.7,<2.0
opencv-python-headless>=4.9,<5.0
pillow>=10.3,<12.0
pymupdf>=1.24,<2.0
reportlab>=4.2,<5.0
openai>=1.40,<3.0
```

Removed:

- `prophet`: optional only; bed demand forecasting already falls back to a moving-average model.

Added:

- `runtime.txt` with `python-3.11` for predictable Streamlit Cloud wheel compatibility.

## Verification Results

Local validation performed:

- Python compile check: passed
- Startup folder and JSON validation: passed
- Duplicate requirements check: passed
- Absolute Windows path scan in source/config: passed
- Disease model loading/prediction: passed
- Outcome model loading/prediction: passed
- Prophet fallback: passed, returned moving-average forecast
- OpenAI fallback without API key/package: passed, returned rule-based chatbot response
- ReportLab in-memory PDF generation: passed
- Analytics aggregation on empty/partial JSON stores: passed
- OCR imports available locally: passed

## Streamlit Cloud Readiness

| Check | Result |
|---|---|
| Main entry point `app.py` | Ready |
| Multipage `pages/` structure | Ready |
| Relative paths | Ready |
| JSON file creation | Ready |
| Upload folder creation | Ready |
| Report folder creation | Ready |
| Model fallback handling | Ready |
| OCR dependency handling | Ready |
| XGBoost compatibility | Ready with fallback if pickle load fails |
| Prophet fallback | Ready; Prophet not required |
| OpenAI fallback | Ready; chatbot works without key |
| ReportLab PDF generation | Ready |
| Session state auth | Ready |
| File permissions | Ready for Streamlit Cloud writable app directory |
| Generated artifacts ignored | Ready |

## Final Deployment Notes

- Set Streamlit Cloud entry point to `app.py`.
- No database is required.
- No manual folder creation is required.
- No manual JSON initialization is required.
- `OPENAI_API_KEY` is optional. Without it, the chatbot uses rule-based responses.
- Prophet is intentionally not required. Bed forecasting uses the built-in fallback when Prophet is unavailable.

Final status: deployment-ready for Streamlit Community Cloud.
