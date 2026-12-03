# QALBI • SIH26090 Smart Catalogue

An AI- and Computer Vision-powered digital cataloguing platform built with Python and Streamlit to help local and marginalized artisans enhance craft photographs and showcase their products online.

## Tech Stack & Architecture

- **Frontend & UI:** Streamlit (`app.py`, custom components in `components/`)
- **Image Processing:** OpenCV (`opencv-python-headless`) & Pillow (CLAHE contrast enhancement, warmth, sharpness, vignette, pure-OpenCV GrabCut background removal, curated studio backdrops, aspect-ratio framing, promotional card generator)
- **Product Image Storage:** Cloudinary (`services/cloudinary_service.py`)
- **Product Metadata Database:** Google Firebase Cloud Firestore (`services/firebase_service.py`) — *no Firebase Storage or Blaze billing plan required*
- **Offline Fallback Store:** Local JSON + image archive (`services/local_store.py`, `data/local_catalogue/`)

---

## Project Structure

```text
SIH26090_Smart_Catalogue/
├── app.py                              # Main Streamlit entry point
├── requirements.txt                    # Python dependencies for local & cloud deployment
├── .gitignore                          # Excludes secrets, keys, .venv, and caches
├── .streamlit/
│   ├── config.toml                     # QALBI light theme configuration
│   └── secrets.toml.example            # Template for Streamlit secrets
├── services/
│   ├── firebase_service.py             # Firebase Cloud Firestore client (metadata only)
│   ├── cloudinary_service.py           # Cloudinary upload & connection service
│   ├── cv_processor.py                 # OpenCV + Pillow enhancement, cutouts & backdrops
│   └── local_store.py                  # Local JSON fallback catalogue store
├── components/
│   ├── featured_carousel.py            # Auto-advancing interactive Home showcase
│   ├── before_after_slider.py          # Interactive drag comparison slider
│   ├── filter_wheel_component.py       # Radial adjustment & category wheel
│   └── live_preview_dock.py            # Floating Studio preview window
├── assets/                             # Heritage art, backdrops & sample craft photos
└── data/local_catalogue/               # Curated local catalogue items & images
```

---

## Local Setup

1. **Create and activate a virtual environment**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt
   ```
   *(On Linux/macOS: `source .venv/bin/activate`)*

2. **Configure local secrets**
   - Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
   - Set `CLOUDINARY_URL = "cloudinary://<API_KEY>:<API_SECRET>@ebnty1lq"`.
   - Place your Firebase Admin service-account JSON at `.streamlit/serviceAccountKey.json` and set `service_account_path = ".streamlit/serviceAccountKey.json"` (or use `[firebase_service_account]` directly).

3. **Run locally**
   ```powershell
   streamlit run app.py
   ```

---

## Deploying to Streamlit Community Cloud

1. Open [https://share.streamlit.io/](https://share.streamlit.io/) and sign in with your GitHub account.
2. Click **Create app** (or **New app**).
3. Choose:
   - **Repository:** your GitHub repo (`bhatfaizan471-png/AI-Smart-Catalogue` or `SIH26090-Smart-Catalogue`)
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Open **Advanced settings...** and paste your secrets in **Secrets** (TOML format):
   ```toml
   CLOUDINARY_URL = "cloudinary://<API_KEY>:<API_SECRET>@<CLOUD_NAME>"

   [firebase_service_account]
   type = "service_account"
   project_id = "smart-catalogue-sih26090"
   private_key_id = "<FROM_JSON>"
   private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
   client_email = "<FROM_JSON>"
   client_id = "<FROM_JSON>"
   auth_uri = "https://accounts.google.com/o/oauth2/auth"
   token_uri = "https://oauth2.googleapis.com/token"
   auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
   client_x509_cert_url = "<FROM_JSON>"
   ```
5. Click **Deploy!**. Once live, open **⚙ System Status** in the app to verify both **Firebase Firestore** and **Cloudinary Media** show `✅ Connected`.

---

## Security Notes

- Never commit `.streamlit/secrets.toml`, `serviceAccountKey.json`, or any API secrets to GitHub.
- No private keys or credentials are printed in the UI or application logs.
