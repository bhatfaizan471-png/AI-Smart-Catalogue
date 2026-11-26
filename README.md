# SIH26090 — Artisan Smart Catalogue (FCV Prototype)

A beginner-friendly Streamlit application that helps artisans prepare product images and publish product listings to Firebase.

## What this prototype does

- Upload a product photo.
- Enhance image luminance using CLAHE (OpenCV, LAB colour space).
- Segment foreground/background using OpenCV GrabCut.
- Optionally remove the background using `rembg` (AI model; first run may download model weights).
- Save product metadata in Cloud Firestore.
- Upload processed product PNG images to Firebase Storage.
- Display published products in a catalogue.

> Scope note: This is an FCV academic prototype for the image-processing and smart-cataloguing parts of SIH26090. It is not a complete marketplace. Payments, shipping, orders, customer chat, artisan verification and advanced product recommendations are not implemented.

## Requirements

- Windows 10/11, macOS or Linux
- Python 3.10 or 3.11 recommended
- Internet connection for Firebase and first-time model download
- A Firebase project with Firestore and Storage enabled

## 1. Open in Antigravity / VS Code

1. Extract the ZIP file.
2. Open the extracted `SIH26090_Smart_Catalogue` folder in Antigravity.
3. Open the terminal inside that folder.

## 2. Create a virtual environment

### Windows (Command Prompt)

```bat
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If `py -3.11` is unavailable, use `python -m venv .venv` with your installed Python version.

## 3. Configure Firebase

### A. Create Firebase project

1. Open https://console.firebase.google.com/
2. Create a new project, for example `artisan-smart-catalogue`.
3. In Build → Firestore Database, create a database. For a college prototype, start in test mode only while developing, then replace test rules before any public use.
4. In Build → Storage, get the bucket name and enable Storage.
5. Copy the bucket name exactly from Firebase Storage settings. It may look like `your-project-id.firebasestorage.app` or another bucket name shown in your console.

### B. Create a service-account key

1. Open Firebase Project settings → Service accounts.
2. Select **Generate new private key** and download the JSON file.
3. Put the downloaded file in the project root and rename it to `serviceAccountKey.json`.
4. Do not upload this key to GitHub, do not share it, and do not paste it into chat.
5. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
6. Edit `.streamlit/secrets.toml` and set `service_account_path` and `storage_bucket`.

The app uses Firebase Admin SDK. The service account is a powerful server credential; keep it private. For deployment, use the host's secret manager instead of committing credentials.

### C. Storage note

This prototype makes uploaded product images publicly readable so catalogue images can display without customer sign-in. Use only sample/non-sensitive product images during development. For a real deployment, implement authenticated access and appropriate Firebase Storage Security Rules instead of making every image public.

Firebase Storage availability and billing requirements can change by project and plan. Check the Firebase console before enabling it; do not assume every Storage operation is included in the no-cost tier.

## 4. Run the application

```bat
streamlit run app.py
```

Streamlit will open the application in your browser, usually at `http://localhost:8501`.

## 5. Firebase data structure

Firestore collection: `products`

Each document contains:
- `id`
- `product_name`
- `category`
- `price`
- `description`
- `artisan_name`
- `image_url`
- `created_at`
- `cv_processing`

Storage path: `products/<product-id>.png`

## 6. FCV concepts you can explain

| Concept | Where used |
|---|---|
| Image enhancement | CLAHE on the L channel in LAB colour space |
| Colour-space conversion | RGB ↔ LAB |
| Foreground/background segmentation | OpenCV GrabCut |
| AI-assisted segmentation | rembg (optional selectable method) |
| Image representation | NumPy arrays and RGBA alpha channel |
| Digital cataloguing | Firestore metadata + Storage image |

GrabCut may not perfectly isolate every object, especially when the object and background have similar colours. `rembg` can produce better results on many product images, but results depend on the image and model.

## 7. Troubleshooting

- **Firebase credentials not found:** Confirm `serviceAccountKey.json` is in the project root and `.streamlit/secrets.toml` points to it.
- **Permission denied:** Confirm the service account belongs to the correct Firebase project and Firestore/Storage are enabled.
- **Bucket not found:** Copy the exact bucket name shown in Firebase Storage settings.
- **rembg / ONNX installation issue:** Try `pip install rembg onnxruntime`. If it still fails, use GrabCut for the demonstration.
- **First rembg run is slow:** The model may need to download on first use.
- **Catalogue image not loading:** Check that Storage is enabled and the upload completed successfully.

## 8. Suggested demo flow

1. Open the app.
2. Upload a clear photo of a handmade item.
3. Apply CLAHE enhancement.
4. Try GrabCut or rembg background removal.
5. Enter product details.
6. Publish to Firebase.
7. Open Product catalogue and show the saved product.

## Safety and privacy

Never commit `serviceAccountKey.json`, `.streamlit/secrets.toml`, or any private key to GitHub. Do not use real personal/customer data in the prototype. Before public deployment, replace development Firestore rules, secure Storage access, and review Firebase billing.
