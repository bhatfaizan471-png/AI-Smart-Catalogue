import base64
from contextlib import ExitStack
from datetime import datetime, timezone
from io import BytesIO
import os
from pathlib import Path
from urllib.parse import quote
import uuid
import zipfile
import cv2
import streamlit as st
from PIL import Image

from services.firebase_service import FirebaseService
from services.cloudinary_service import CloudinaryService
from services.local_store import LocalCatalogueService
from components.filter_wheel_component import filter_wheel
from components.before_after_slider import before_after_slider
from components.live_preview_dock import live_preview_dock
from components.featured_carousel import featured_products_carousel
from services.cv_processor import (
    AD_TEMPLATES,
    ASPECT_RATIOS,
    FILTER_PRESETS,
    PRESET_CATEGORIES,
    TABLE_SCENES,
    analyze_product_color,
    apply_backdrop,
    create_promo_card,
    enhance_image,
    frame_aspect_ratio,
    image_to_png_bytes,
    remove_background,
)

st.set_page_config(
    page_title="QALBI • Craft Portfolio & Studio",
    page_icon="🏺",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------- Backend Initialization (Silent — surfaced only in ⚙ System Status) ----------------

@st.cache_resource
def get_firebase():
    return FirebaseService()


@st.cache_resource
def get_cloudinary():
    return CloudinaryService()


@st.cache_resource
def get_local_store():
    return LocalCatalogueService()


def probe_backend():
    fb_service, cd_service = None, None
    fb_err, cd_err = None, None
    logs = [f"[{datetime.now(timezone.utc).strftime('%H:%M:%S UTC')}] Application runtime initialized."]

    try:
        fb_service = get_firebase()
        logs.append("Firebase Firestore: Connected.")
    except Exception as exc:
        fb_err = str(exc)
        logs.append(f"Firebase Firestore: Not configured ({fb_err})")

    try:
        cd_service = get_cloudinary()
        logs.append(f"Cloudinary: Connected ({cd_service.cloud_name}).")
    except Exception as exc:
        cd_err = str(exc)
        logs.append(f"Cloudinary: Not configured ({cd_err})")

    cloud_ready = fb_service is not None and cd_service is not None
    if not cloud_ready:
        logs.append("Environment: Local Demo Mode active (offline JSON + local image store).")

    return {
        "firebase": fb_service,
        "cloudinary": cd_service,
        "fb_error": fb_err,
        "cd_error": cd_err,
        "cloud_ready": cloud_ready,
        "logs": logs,
    }


backend = probe_backend()
firebase = backend["firebase"]
cloudinary_svc = backend["cloudinary"]
cloud_ready = backend["cloud_ready"]
local_store = get_local_store()


def load_all_catalogue_products() -> list[dict]:
    """Load merged cloud and local catalogue products, deduplicated newest-first."""
    cloud_products = firebase.get_products() if cloud_ready else []
    local_products = local_store.get_products()
    seen_ids = set()
    merged = []
    for item in cloud_products + local_products:
        pid = item.get("id")
        if pid and pid in seen_ids:
            continue
        if pid:
            seen_ids.add(pid)
        merged.append(item)
    merged.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return merged

# ---------------- Global Luxury Editorial Styling ----------------

POTTER_WHEEL_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <ellipse cx="32" cy="54" rx="18" ry="4.5" fill="#5C473C"/>
  <rect x="29" y="45" width="6" height="9" rx="2" fill="#4A382F"/>
  <ellipse cx="32" cy="45" rx="22" ry="5.5" fill="#8B6D5C"/>
  <ellipse cx="32" cy="44" rx="20" ry="4.5" fill="#A68975"/>
  <circle cx="20" cy="44" r="1.6" fill="#EFE9E1">
    <animate attributeName="cx" values="14;32;50;32;14" dur="0.7s" repeatCount="indefinite"/>
  </circle>
  <circle cx="44" cy="44" r="1.4" fill="#EFE9E1" opacity="0.8">
    <animate attributeName="cx" values="50;32;14;32;50" dur="0.7s" repeatCount="indefinite"/>
  </circle>
  <path fill="#B86B4B" stroke="#7A412A" stroke-width="1.4" stroke-linejoin="round"
        d="M22 43 C20 38 20 34 24 30 C26 27 25 23 23 21 L41 21 C39 23 38 27 40 30 C44 34 44 38 42 43 Z">
    <animate attributeName="d" dur="1.5s" repeatCount="indefinite" values="
      M20 43 C19 40 21 37 25 35 C27 34 28 33 27 32 L37 32 C36 33 37 34 39 35 C43 37 45 40 44 43 Z;
      M23 43 C22 36 22 30 24 23 C25 20 24 18 23 17 L41 17 C40 18 39 20 40 23 C42 30 42 36 41 43 Z;
      M22 43 C17 37 16 30 24 23 C27 20 26 16 23 14 L41 14 C38 16 37 20 40 23 C48 30 47 37 42 43 Z;
      M23 43 C21 38 21 33 25 28 C27 25 26 21 24 19 L40 19 C38 21 37 25 39 28 C43 33 43 38 41 43 Z;
      M20 43 C19 40 21 37 25 35 C27 34 28 33 27 32 L37 32 C36 33 37 34 39 35 C43 37 45 40 44 43 Z"/>
  </path>
  <ellipse cx="32" cy="17" rx="9" ry="2.2" fill="#8C482E">
    <animate attributeName="cy" dur="1.5s" repeatCount="indefinite" values="32;17;14;19;32"/>
    <animate attributeName="rx" dur="1.5s" repeatCount="indefinite" values="5;9;9.5;8;5"/>
  </ellipse>
  <path fill="none" stroke="#F4DFD0" stroke-width="1.5" stroke-linecap="round" opacity="0.7"
        d="M24 37 C23 33 24 29 26 25">
    <animate attributeName="opacity" values="0.35;0.85;0.35" dur="0.75s" repeatCount="indefinite"/>
  </path>
</svg>"""
POTTER_WHEEL_DATA_URI = f"data:image/svg+xml,{quote(POTTER_WHEEL_SVG)}"

st.markdown(
    f"""
    <style>
    /* Replace Streamlit's rowing-man running indicator with spinning Potter's Wheel animation */
    [data-testid="stStatusWidget"] {{
        background: rgba(247, 243, 238, 0.92) !important;
        backdrop-filter: blur(10px) !important;
        border: 1px solid rgba(161, 94, 66, 0.25) !important;
        border-radius: 999px !important;
        padding: 0.2rem 0.75rem !important;
        box-shadow: 0 8px 20px rgba(44, 42, 40, 0.12) !important;
    }}
    [data-testid="stStatusWidgetRunningIcon"] {{
        width: 30px !important;
        height: 30px !important;
        min-width: 30px !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        background: url("{POTTER_WHEEL_DATA_URI}") center/contain no-repeat !important;
    }}
    [data-testid="stStatusWidgetRunningIcon"] svg,
    [data-testid="stStatusWidgetRunningIcon"] img,
    [data-testid="stStatusWidgetRunningManIcon"],
    [data-testid="stStatusWidgetNewYearsIcon"] {{
        display: none !important;
    }}

    /* Replace st.spinner circle with Potter's Wheel animation */
    [data-testid="stSpinnerIcon"] {{
        width: 34px !important;
        height: 34px !important;
        border: none !important;
        border-radius: 0 !important;
        animation: none !important;
        background: url("{POTTER_WHEEL_DATA_URI}") center/contain no-repeat !important;
    }}
    [data-testid="stSpinnerIcon"] * {{
        display: none !important;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Amita:wght@700&family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;1,400&family=Inter:wght@300;400;500;600&family=Yatra+One&display=swap');

    :root {
        --bg-main: #E8E4E7;
        --bg-card: #F3EEF0;
        --bg-elevated: #FBF8F6;
        --text-primary: #243044;
        --text-secondary: #5A6475;
        --accent: #C47144;
        --accent-rose: #B86F82;
        --accent-sky: #9AC6E3;
    }

    .stApp,
    body,
    p,
    label,
    input,
    textarea,
    select,
    button,
    [data-testid="stMarkdownContainer"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    }

    .stApp {
        background:
            radial-gradient(circle at 15% 12%, rgba(168, 212, 240, 0.42), transparent 46%),
            radial-gradient(circle at 86% 24%, rgba(235, 189, 206, 0.36), transparent 46%),
            radial-gradient(circle at 65% 86%, rgba(242, 182, 110, 0.24), transparent 48%),
            #F6F2EF !important;
        color: #243044;
        overflow-x: hidden !important;
    }
    html, body {
        overflow-x: hidden !important;
    }
    [data-testid="stMainBlockContainer"],
    .main .block-container {
        max-width: 1360px !important;
        margin-left: auto !important;
        margin-right: auto !important;
        padding: clamp(0.8rem, 2vw, 1.8rem) clamp(0.75rem, 2.5vw, 2.4rem) !important;
    }

    /* Hide default Streamlit sidebar toggle & move Deploy/Menu options into System Status tab */
    [data-testid="stSidebar"] { display: none; }
    [data-testid="collapsedControl"] { display: none; }
    header[data-testid="stHeader"] { background: transparent; }
    [data-testid="stAppDeployButton"],
    [data-testid="stMainMenu"] {
        display: none !important;
    }

    /* Centered Calligraphic Qalbi Masthead + Left-to-Right Entrance Animation */
    @keyframes qalbiAppearLR {
        0% {
            clip-path: inset(0 100% 0 0);
            opacity: 0.15;
            transform: translateX(-16px);
        }
        100% {
            clip-path: inset(0 0 0 0);
            opacity: 1;
            transform: translateX(0);
        }
    }
    .qalbi-masthead {
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        text-align: center;
        margin: 0.15rem auto 0.95rem auto;
        padding-top: 0.25rem;
    }
    .qalbi-masthead a {
        display: inline-block;
        text-decoration: none !important;
        animation: qalbiAppearLR 1.35s cubic-bezier(0.22, 1, 0.36, 1) both;
        filter: drop-shadow(0 6px 16px rgba(60, 40, 28, 0.12));
        transition: transform 0.3s ease;
    }
    .qalbi-masthead a:hover {
        transform: scale(1.03);
    }
    .qalbi-wordmark-text {
        font-family: 'Yatra One', 'Amita', 'Cormorant Garamond', Georgia, serif !important;
        font-size: clamp(3.1rem, 6vw, 5.1rem) !important;
        font-weight: 400 !important;
        letter-spacing: 0.12em !important;
        line-height: 1.05 !important;
        background: linear-gradient(115deg, #243044 0%, #9E596B 48%, #D68646 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        display: inline-block;
        padding: 0 0.25rem;
    }
    .qalbi-flourish {
        width: clamp(160px, 22vw, 260px);
        height: 12px;
        margin: 0.1rem auto 0 auto;
        display: block;
    }

    /* Smooth cross-document View Transitions & QALBI Atelier Room Choreography */
    @view-transition {
        navigation: auto;
    }
    ::view-transition-old(root) {
        animation: qalbiViewFadeOut 0.26s cubic-bezier(0.4, 0, 1, 1) both;
    }
    ::view-transition-new(root) {
        animation: qalbiViewFadeIn 0.34s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    @keyframes qalbiViewFadeOut {
        from { opacity: 1; transform: scale(1); }
        to { opacity: 0; transform: scale(0.992); }
    }
    @keyframes qalbiViewFadeIn {
        from { opacity: 0; transform: scale(1.006); }
        to { opacity: 1; transform: scale(1); }
    }

    /* Fade-in page & room-stage entrance animations */
    @keyframes fadeSlideUp {
        from { opacity: 0; transform: translateY(16px); }
        to { opacity: 1; transform: translateY(0); }
    }
    @keyframes qalbiStageEnterHome {
        0% { opacity: 0; transform: translate3d(-24px, 16px, 0) scale(0.984); filter: blur(4px); }
        60% { opacity: 1; filter: blur(0px); }
        100% { opacity: 1; transform: translate3d(0, 0, 0) scale(1); filter: blur(0px); }
    }
    @keyframes qalbiStageEnterStudio {
        0% { opacity: 0; transform: translate3d(42px, 14px, 0) scale(0.984); filter: blur(5px); }
        60% { opacity: 1; filter: blur(0px); }
        100% { opacity: 1; transform: translate3d(0, 0, 0) scale(1); filter: blur(0px); }
    }
    @keyframes qalbiStageEnterCatalogue {
        0% { opacity: 0; transform: translate3d(28px, 24px, 0) scale(0.978); filter: blur(5px); }
        60% { opacity: 1; filter: blur(0px); }
        100% { opacity: 1; transform: translate3d(0, 0, 0) scale(1); filter: blur(0px); }
    }
    @keyframes qalbiStageEnterAbout {
        0% { opacity: 0; transform: translate3d(0, 28px, 0) scale(0.98); filter: blur(5px); }
        60% { opacity: 1; filter: blur(0px); }
        100% { opacity: 1; transform: translate3d(0, 0, 0) scale(1); filter: blur(0px); }
    }
    @keyframes qalbiStageEnterStatus {
        0% { opacity: 0; transform: translate3d(0, 20px, 0) scale(0.985); filter: blur(4px); }
        60% { opacity: 1; filter: blur(0px); }
        100% { opacity: 1; transform: translate3d(0, 0, 0) scale(1); filter: blur(0px); }
    }
    @keyframes qalbiBlockStagger {
        0% { opacity: 0; transform: translate3d(0, 18px, 0); }
        100% { opacity: 1; transform: translate3d(0, 0, 0); }
    }
    @keyframes qalbiStageRibbonSweep {
        0% { opacity: 0; transform: scaleX(0.08); }
        22% { opacity: 0.95; }
        75% { opacity: 0.72; transform: scaleX(1); }
        100% { opacity: 0; transform: scaleX(1); }
    }
    @keyframes qalbiBackdropBloom {
        from { opacity: 0; transform: scale(1.06); }
        to { transform: scale(1); }
    }
    @keyframes qalbiPillPop {
        0% { transform: scale(0.92); }
        65% { transform: scale(1.07); }
        100% { transform: scale(1.04); }
    }

    .atelier-fade {
        animation: fadeSlideUp 0.65s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    [class*="st-key-qalbi_page_stage_"] {
        position: relative;
        will-change: opacity, transform;
    }
    [class*="st-key-qalbi_page_stage_"]::before {
        content: "";
        display: block;
        height: 2px;
        width: 100%;
        margin-bottom: 0.55rem;
        border-radius: 999px;
        background: linear-gradient(90deg, rgba(196, 113, 68, 0), rgba(196, 113, 68, 0.78), rgba(212, 138, 69, 0.92), rgba(42, 54, 75, 0.5), rgba(196, 113, 68, 0));
        transform-origin: left center;
        pointer-events: none;
        animation: qalbiStageRibbonSweep 0.9s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    .st-key-qalbi_page_stage_home {
        animation: qalbiStageEnterHome 0.72s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    .st-key-qalbi_page_stage_studio {
        animation: qalbiStageEnterStudio 0.72s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    .st-key-qalbi_page_stage_catalogue {
        animation: qalbiStageEnterCatalogue 0.72s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    .st-key-qalbi_page_stage_about {
        animation: qalbiStageEnterAbout 0.72s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    .st-key-qalbi_page_stage_status {
        animation: qalbiStageEnterStatus 0.68s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    [class*="st-key-qalbi_page_stage_"] > div[data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:nth-child(1) {
        animation: qalbiBlockStagger 0.58s cubic-bezier(0.22, 1, 0.36, 1) 0.04s both;
    }
    [class*="st-key-qalbi_page_stage_"] > div[data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:nth-child(2) {
        animation: qalbiBlockStagger 0.62s cubic-bezier(0.22, 1, 0.36, 1) 0.11s both;
    }
    [class*="st-key-qalbi_page_stage_"] > div[data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:nth-child(3) {
        animation: qalbiBlockStagger 0.65s cubic-bezier(0.22, 1, 0.36, 1) 0.18s both;
    }
    [class*="st-key-qalbi_page_stage_"] > div[data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:nth-child(4) {
        animation: qalbiBlockStagger 0.68s cubic-bezier(0.22, 1, 0.36, 1) 0.25s both;
    }
    [class*="st-key-qalbi_page_stage_"] > div[data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:nth-child(n+5) {
        animation: qalbiBlockStagger 0.70s cubic-bezier(0.22, 1, 0.36, 1) 0.30s both;
    }
    @media (prefers-reduced-motion: reduce) {
        ::view-transition-old(root),
        ::view-transition-new(root),
        .atelier-fade,
        [class*="st-key-qalbi_page_stage_"],
        [class*="st-key-qalbi_page_stage_"]::before,
        [class*="st-key-qalbi_page_stage_"] [data-testid="stElementContainer"],
        .home-heritage-backdrop,
        .studio-heritage-backdrop,
        .catalogue-heritage-backdrop,
        .about-heritage-backdrop {
            animation: none !important;
            transition: none !important;
            filter: none !important;
        }
    }

    /* Single-Row Pill-Stepper Navigation Bar (Centered below Qalbi) */
    .atelier-navbar {
        position: sticky;
        top: 0.75rem;
        z-index: 90;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 1rem;
        padding: 0.65rem 1.4rem;
        margin-bottom: 1.6rem;
        border-radius: 999px;
        background: rgba(251, 248, 246, 0.84);
        backdrop-filter: blur(18px);
        -webkit-backdrop-filter: blur(18px);
        border: 1px solid rgba(196, 113, 68, 0.24);
        box-shadow: 0 14px 34px rgba(36, 48, 68, 0.09);
    }
    .atelier-brand {
        font-family: 'Cormorant Garamond', Georgia, serif;
        font-size: 1.25rem;
        font-weight: 500;
        letter-spacing: 0.28em;
        text-transform: uppercase;
        color: #243044;
        white-space: nowrap;
        text-decoration: none;
    }
    .pill-stepper {
        display: inline-flex;
        align-items: center;
        gap: 0.2rem;
        padding: 0.28rem 0.45rem;
        border-radius: 999px;
        background: rgba(36, 48, 68, 0.06);
        border: 1px solid rgba(184, 111, 130, 0.22);
        box-shadow: inset 0 1px 2px rgba(36, 48, 68, 0.05);
    }
    .pill-step {
        display: inline-flex;
        align-items: center;
        padding: 0.44rem 1.05rem;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 500;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: #546072 !important;
        text-decoration: none !important;
        white-space: nowrap;
        transition: all 260ms cubic-bezier(0.34, 1.56, 0.64, 1);
    }
    .pill-step:hover {
        color: #C47144 !important;
        transform: translateY(-1px) scale(1.02);
    }
    .pill-step.active {
        background: #FFFFFF;
        color: #243044 !important;
        font-weight: 600;
        box-shadow: 0 8px 20px rgba(36, 48, 68, 0.13);
        border: 1px solid rgba(196, 113, 68, 0.28);
        transform: scale(1.04);
        animation: qalbiPillPop 0.36s cubic-bezier(0.34, 1.56, 0.64, 1) both;
    }
    .pill-sep {
        color: rgba(107, 100, 92, 0.48);
        font-size: 0.8rem;
        user-select: none;
        padding: 0 0.15rem;
    }
    .atelier-nav-right {
        position: absolute;
        right: 1.15rem;
        display: inline-flex;
        align-items: center;
        gap: 0.65rem;
        white-space: nowrap;
    }
    .atelier-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        padding: 0.32rem 0.75rem;
        border-radius: 999px;
        font-size: 0.68rem;
        font-weight: 500;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        background: rgba(161, 94, 66, 0.12);
        color: #3C3732;
        border: 1px solid rgba(161, 94, 66, 0.22);
    }
    .atelier-cta-nav {
        background: #A15E42;
        color: #FAF7F2 !important;
        text-decoration: none !important;
        padding: 0.46rem 1.05rem;
        border-radius: 999px;
        font-size: 0.7rem;
        font-weight: 500;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        transition: all 240ms cubic-bezier(0.34, 1.56, 0.64, 1);
    }
    .atelier-cta-nav:hover {
        background: #8B4E34;
        transform: translateY(-1px) scale(1.03);
        box-shadow: 0 8px 18px rgba(161, 94, 66, 0.28);
    }
    @media (max-width: 1080px) {
        .atelier-navbar { flex-wrap: wrap; justify-content: center; border-radius: 24px; padding: 0.6rem 1rem; gap: 0.65rem; }
        .atelier-nav-right { position: static; }
        .pill-stepper { flex-wrap: wrap; justify-content: center; }
    }
    @media (max-width: 640px) {
        .atelier-navbar { border-radius: 20px; padding: 0.55rem 0.65rem; gap: 0.45rem; top: 0.35rem; }
        .atelier-brand { font-size: 1.05rem; letter-spacing: 0.22em; }
        .pill-stepper { gap: 0.2rem; padding: 0.25rem; border-radius: 16px; }
        .pill-step { font-size: 0.63rem; padding: 0.34rem 0.65rem; letter-spacing: 0.08em; }
        .pill-sep { display: none; }
        .atelier-badge { font-size: 0.62rem; padding: 0.25rem 0.6rem; }
    }

    /* Other radio groups (Studio controls) */
    div[data-testid="stRadio"]:not(.st-key-top_nav_radio) > div[role="radiogroup"] {
        display: flex;
        justify-content: flex-start;
        gap: 0.5rem;
        flex-wrap: wrap;
        margin-bottom: 0.5rem;
    }
    div[data-testid="stRadio"]:not(.st-key-top_nav_radio) > div[role="radiogroup"] label {
        background: rgba(244, 239, 233, 0.65);
        border: 1px solid rgba(44, 42, 40, 0.1);
        border-radius: 999px;
        padding: 0.4rem 1.05rem;
        letter-spacing: 0.08em;
        font-size: 0.78rem;
        text-transform: uppercase;
        transition: all 0.25s ease;
    }
    div[data-testid="stRadio"]:not(.st-key-top_nav_radio) > div[role="radiogroup"] label:hover {
        background: rgba(244, 239, 233, 0.98);
        transform: translateY(-2px) scale(1.02);
    }

    /* Immersive Parallax Hero */
    .atelier-hero {
        position: relative;
        overflow: hidden;
        border-radius: 32px;
        padding: 5.2rem 2.5rem;
        margin-bottom: 2.5rem;
        text-align: center;
        color: #F7F3EE;
        background:
            radial-gradient(circle at 75% 25%, rgba(255, 245, 234, 0.22), transparent 55%),
            linear-gradient(145deg, #B5A18E 0%, #8B6D5C 52%, #5C473C 100%);
        background-attachment: fixed;
        box-shadow: 0 24px 54px rgba(44, 42, 40, 0.16);
    }
    .atelier-hero-kicker {
        font-size: 0.78rem;
        letter-spacing: 0.28em;
        text-transform: uppercase;
        color: rgba(247, 243, 238, 0.82);
        margin-bottom: 0.85rem;
    }
    .atelier-hero-title {
        font-family: 'Cormorant Garamond', Georgia, serif;
        font-size: clamp(3.2rem, 7vw, 6rem);
        font-weight: 400;
        letter-spacing: 0.16em;
        line-height: 1.02;
        margin: 0 0 1.2rem 0;
        color: #FAF7F2;
    }
    .atelier-hero-sub {
        font-size: 1rem;
        font-weight: 300;
        max-width: 560px;
        margin: 0 auto 2rem auto;
        line-height: 1.65;
        color: rgba(250, 247, 242, 0.9);
    }

    /* Editorial Section Headings */
    h1, h2, h3, h4, .serif-title, .atelier-brand, .ruma-headline, .art-card-title, .status-card-title {
        font-family: 'Cormorant Garamond', Georgia, serif !important;
        font-weight: 500 !important;
        color: #2C2A28 !important;
        letter-spacing: 0.03em;
    }

    /* Editorial Portfolio Cards (24px-32px rounded corners, lift & hover zoom) */
    .collection-grid {
        display: grid;
        grid-template-columns: repeat(12, 1fr);
        gap: 1.5rem;
        margin-bottom: 3rem;
    }
    .art-card {
        position: relative;
        overflow: hidden;
        border-radius: 28px;
        background: #EBE4DC;
        box-shadow: 0 14px 34px rgba(44, 42, 40, 0.09);
        transition: transform 0.4s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.4s ease;
    }
    .art-card:hover {
        transform: translateY(-6px);
        box-shadow: 0 22px 46px rgba(44, 42, 40, 0.16);
    }
    .art-card-visual {
        width: 100%;
        transition: transform 0.65s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .art-card:hover .art-card-visual {
        transform: scale(1.045);
    }
    .art-card-body {
        padding: 1.25rem 1.5rem 1.45rem 1.5rem;
    }
    .art-card-tag {
        font-size: 0.7rem;
        letter-spacing: 0.16em;
        text-transform: uppercase;
        color: #A15E42;
        margin-bottom: 0.3rem;
    }
    .art-card-title {
        font-family: 'Cormorant Garamond', Georgia, serif;
        font-size: 1.45rem;
        color: #2C2A28;
        margin-bottom: 0.3rem;
    }
    .art-card-desc {
        font-size: 0.88rem;
        color: #7A746E;
        line-height: 1.55;
    }

    /* Rounded gallery images */
    [data-testid="stImage"] img {
        border-radius: 26px;
        box-shadow: 0 14px 32px rgba(44, 42, 40, 0.11);
        transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1);
    }
    [data-testid="stImage"] img:hover {
        transform: scale(1.02);
    }

    /* Luxury Pill Buttons */
    .stButton > button, .stDownloadButton > button, .stLinkButton > a {
        background-color: #2A364B !important;
        color: #FAF6F3 !important;
        border: 1px solid rgba(212, 138, 69, 0.32) !important;
        border-radius: 999px !important;
        padding: 0.6rem 1.6rem !important;
        font-size: 0.85rem !important;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        text-decoration: none !important;
        transition: all 0.25s ease !important;
    }
    .stButton > button:hover, .stDownloadButton > button:hover, .stLinkButton > a:hover {
        background-color: #C47144 !important;
        color: #FFFFFF !important;
        border-color: rgba(235, 189, 206, 0.65) !important;
        transform: translateY(-2px);
        box-shadow: 0 10px 24px rgba(196, 113, 68, 0.30);
    }
    .stButton > button:disabled {
        background-color: #CFC3B1 !important;
        color: #7A7168 !important;
        border-color: transparent !important;
    }

    /* Modern Neumorphic Soft-UI Craft Form Card (Studio Tab) */
    .st-key-studio_story_card {
        background: linear-gradient(145deg, rgba(250, 244, 234, 0.90), rgba(238, 227, 210, 0.86)) !important;
        backdrop-filter: blur(12px) !important;
        -webkit-backdrop-filter: blur(12px) !important;
        border-radius: 34px !important;
        padding: 1.9rem 1.85rem 1.7rem 1.85rem !important;
        border: 1px solid rgba(200, 138, 43, 0.28) !important;
        box-shadow:
            12px 12px 28px rgba(22, 29, 53, 0.14),
            -10px -10px 24px rgba(255, 255, 255, 0.72) !important;
    }
    .studio-card-header {
        text-align: center;
        margin-bottom: 1.2rem;
    }
    .studio-card-kicker {
        font-size: 0.68rem;
        letter-spacing: 0.22em;
        text-transform: uppercase;
        color: #8B6D5C;
        font-weight: 600;
        margin-bottom: 0.2rem;
    }
    .studio-card-title {
        font-family: 'Cormorant Garamond', Georgia, serif !important;
        font-size: 1.95rem !important;
        font-weight: 600 !important;
        color: #2C2A28 !important;
        line-height: 1.1;
    }
    .st-key-studio_story_card label[data-testid="stWidgetLabel"] p {
        font-size: 0.78rem !important;
        font-weight: 500 !important;
        letter-spacing: 0.04em !important;
        color: #5C534B !important;
        padding-left: 0.7rem !important;
        margin-bottom: 0.25rem !important;
    }
    .st-key-studio_story_card [data-baseweb="input"],
    .st-key-studio_story_card [data-baseweb="base-input"],
    .st-key-studio_story_card [data-baseweb="select"] > div {
        background: #EFE9E1 !important;
        border: 1px solid rgba(255, 255, 255, 0.68) !important;
        border-radius: 999px !important;
        box-shadow:
            inset 4px 4px 9px rgba(158, 144, 128, 0.28),
            inset -4px -4px 9px rgba(255, 255, 255, 0.88) !important;
        padding-left: 0.75rem !important;
        padding-right: 0.65rem !important;
        min-height: 46px !important;
        transition: box-shadow 0.25s ease, transform 0.2s ease !important;
    }
    .st-key-studio_story_card [data-baseweb="input"]:focus-within,
    .st-key-studio_story_card [data-baseweb="base-input"]:focus-within,
    .st-key-studio_story_card [data-baseweb="select"] > div:focus-within {
        box-shadow:
            inset 4px 4px 9px rgba(158, 144, 128, 0.24),
            inset -4px -4px 9px rgba(255, 255, 255, 0.88),
            0 0 0 2px rgba(161, 94, 66, 0.30) !important;
    }
    .st-key-studio_story_card [data-baseweb="input"] input,
    .st-key-studio_story_card [data-baseweb="base-input"] input {
        background: transparent !important;
        color: #2C2A28 !important;
        font-size: 0.92rem !important;
    }
    .st-key-studio_story_card [data-baseweb="textarea"] {
        background: #EFE9E1 !important;
        border: 1px solid rgba(255, 255, 255, 0.68) !important;
        border-radius: 22px !important;
        box-shadow:
            inset 4px 4px 9px rgba(158, 144, 128, 0.28),
            inset -4px -4px 9px rgba(255, 255, 255, 0.88) !important;
        padding: 0.45rem 0.75rem !important;
        transition: box-shadow 0.25s ease !important;
    }
    .st-key-studio_story_card [data-baseweb="textarea"]:focus-within {
        box-shadow:
            inset 4px 4px 9px rgba(158, 144, 128, 0.24),
            inset -4px -4px 9px rgba(255, 255, 255, 0.88),
            0 0 0 2px rgba(161, 94, 66, 0.30) !important;
    }
    .st-key-studio_story_card [data-baseweb="textarea"] textarea {
        background: transparent !important;
        color: #2C2A28 !important;
        font-size: 0.92rem !important;
    }
    .st-key-studio_story_card [data-testid="stNumberInputStepDown"],
    .st-key-studio_story_card [data-testid="stNumberInputStepUp"] {
        background: #F7F3EE !important;
        border-radius: 999px !important;
        border: 1px solid rgba(255, 255, 255, 0.75) !important;
        box-shadow:
            2px 2px 5px rgba(158, 144, 128, 0.22),
            -2px -2px 5px rgba(255, 255, 255, 0.85) !important;
        margin: 0 2px !important;
        width: 30px !important;
        height: 30px !important;
        color: #3C3732 !important;
    }
    .st-key-studio_story_card [data-testid="stNumberInputStepDown"]:hover,
    .st-key-studio_story_card [data-testid="stNumberInputStepUp"]:hover {
        background: #A15E42 !important;
        color: #FAF7F2 !important;
    }
    .studio-card-divider {
        display: flex;
        align-items: center;
        gap: 0.85rem;
        margin: 0.85rem 0 0.65rem 0;
        color: #8E847A;
        font-size: 0.76rem;
        letter-spacing: 0.14em;
        text-transform: uppercase;
    }
    .studio-card-divider::before,
    .studio-card-divider::after {
        content: "";
        flex: 1;
        height: 1px;
        background: rgba(139, 109, 92, 0.22);
    }

    /* Soft-UI Upload Zone */
    [data-testid="stFileUploaderDropzone"] {
        background: linear-gradient(145deg, #F5EFE8, #EAE3DA) !important;
        border: 1.5px dashed rgba(161, 94, 66, 0.35) !important;
        border-radius: 26px !important;
        box-shadow:
            inset 3px 3px 8px rgba(158, 144, 128, 0.18),
            inset -3px -3px 8px rgba(255, 255, 255, 0.75) !important;
        padding: 1.1rem !important;
    }

    /* System Status Cards */
    .status-card {
        background: #F4EFE9;
        border-radius: 24px;
        padding: 1.4rem 1.6rem;
        border: 1px solid rgba(44, 42, 40, 0.08);
        box-shadow: 0 10px 26px rgba(44, 42, 40, 0.06);
        margin-bottom: 1rem;
    }
    .status-card-title {
        font-family: 'Cormorant Garamond', Georgia, serif;
        font-size: 1.35rem;
        color: #2C2A28;
        margin-bottom: 0.75rem;
    }
    .status-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 0.45rem 0;
        border-bottom: 1px solid rgba(44, 42, 40, 0.06);
        font-size: 0.9rem;
    }
    .status-row:last-child { border-bottom: none; }

    /* Minimal Luxury Footer */
    .atelier-footer {
        margin-top: 4rem;
        padding: 2.5rem 0 1.25rem 0;
        border-top: 1px solid rgba(44, 42, 40, 0.14);
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 1.5rem;
        color: #7A746E;
        font-size: 0.85rem;
    }
    .atelier-footer strong {
        display: block;
        font-family: 'Cormorant Garamond', Georgia, serif;
        font-size: 1.15rem;
        color: #2C2A28;
        margin-bottom: 0.4rem;
        font-weight: 500;
    }

    /* About Hero Responsive Card */
    .about-hero-card {
        position: relative;
        overflow: hidden;
        border-radius: 30px;
        padding: clamp(1.5rem, 4vw, 3.5rem) clamp(1.25rem, 4vw, 3rem);
        margin-bottom: 2.5rem;
        background: linear-gradient(135deg, #F7F3EE 0%, #EAE1D7 55%, #D8C9B9 100%);
        box-shadow: 0 22px 50px rgba(60, 55, 50, 0.12);
        display: grid;
        grid-template-columns: 1.3fr 0.7fr;
        gap: clamp(1.25rem, 3vw, 2.5rem);
        align-items: center;
    }

    @media (max-width: 900px) {
        .collection-grid { grid-template-columns: 1fr; }
        .about-hero-card { grid-template-columns: 1fr; }
        .atelier-footer { grid-template-columns: 1fr 1fr; }
    }
    @media (max-width: 640px) {
        .st-key-studio_story_card {
            padding: 1.25rem 1.05rem !important;
            border-radius: 24px !important;
        }
        .atelier-footer {
            grid-template-columns: 1fr;
            gap: 1.15rem;
            margin-top: 2.5rem;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------- Unified Single-Row Pill-Stepper Navigation Bar ----------------

mode_badge = "🟡 Demo Mode" if not cloud_ready else "🟢 Cloud Connected"
NAV_ITEMS = ["Home", "Studio", "Catalogue", "About", "⚙ System Status"]
PAGE_SLUGS = {
    "home": "Home",
    "studio": "Studio",
    "catalogue": "Catalogue",
    "about": "About",
    "status": "⚙ System Status",
}
ITEM_TO_SLUG = {v: k for k, v in PAGE_SLUGS.items()}

qp_page = st.query_params.get("page", "")
if isinstance(qp_page, list):
    qp_page = qp_page[0] if qp_page else ""
if qp_page.lower() in PAGE_SLUGS:
    st.session_state["active_page"] = PAGE_SLUGS[qp_page.lower()]
elif "active_page" not in st.session_state:
    st.session_state["active_page"] = "Home"

active_page = st.session_state["active_page"]

nav_links_html = []
for idx, item in enumerate(NAV_ITEMS):
    slug = ITEM_TO_SLUG[item]
    cls = "pill-step active" if item == active_page else "pill-step"
    nav_links_html.append(f'<a class="{cls}" href="?page={slug}" target="_self">{item}</a>')
    if idx < len(NAV_ITEMS) - 1:
        nav_links_html.append('<span class="pill-sep">›</span>')

QALBI_FLOURISH_SVG = '<svg class="qalbi-flourish" viewBox="0 0 260 16" xmlns="http://www.w3.org/2000/svg"><path d="M12 10 Q130 1 248 10" stroke="#D48A45" stroke-width="2.2" fill="none" stroke-linecap="round"/><polygon points="130,2 135,7 130,12 125,7" fill="#2A364B"/></svg>'

st.markdown(
    f'<div class="qalbi-masthead"><a href="?page=home" target="_self" title="QALBI Home"><span class="qalbi-wordmark-text">QALBI</span>{QALBI_FLOURISH_SVG}</a></div>'
    f'<div class="atelier-navbar"><div class="pill-stepper">{"".join(nav_links_html)}</div><div class="atelier-nav-right"><span class="atelier-badge">{mode_badge}</span></div></div>',
    unsafe_allow_html=True,
)


def _editorial_svg_art(bg_grad: str, shape: str) -> str:
    return (
        f'<div class="art-card-visual" style="height: 250px; background: {bg_grad}; '
        f'display:flex; align-items:center; justify-content:center;">{shape}</div>'
    )


@st.cache_data
def _load_hero_stone_uri() -> str:
    p = Path(__file__).resolve().parent / "assets" / "backdrops" / "marble_travertine_slab.jpg"
    if not p.exists():
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode("ascii")


@st.cache_data
def _load_hero_showcase_uri() -> str:
    p = Path(__file__).resolve().parent / "assets" / "hero_showcase.jpg"
    if not p.exists():
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode("ascii")


@st.cache_data
def _load_art_uri(filename: str) -> str:
    p = Path(__file__).resolve().parent / "assets" / "art" / filename
    if not p.exists():
        return ""
    mime = "image/png" if filename.lower().endswith(".png") else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")


# Subtle ambient corner & margin heritage artpieces across Home/About/Status (full landscape backdrops on Studio & Catalogue)
_art_paisley = _load_art_uri("art_paisley_tassel.png")
_art_turq = _load_art_uri("art_turquoise_illumination.jpg")
_art_lantern = _load_art_uri("art_heritage_lantern.png")
_art_elephant = _load_art_uri("art_royal_elephant.png")
if active_page not in ("Home", "Studio", "Catalogue", "About"):
    st.markdown(
        f"""
        <style>
        .corner-art-tr {{
            position: fixed;
            top: 68px;
            right: -10px;
            width: 115px;
            opacity: 0.24;
            pointer-events: none;
            z-index: 1;
            filter: drop-shadow(0 8px 16px rgba(22, 29, 53, 0.12));
        }}
        .corner-art-bl {{
            position: fixed;
            bottom: -24px;
            left: -24px;
            width: 170px;
            height: 170px;
            border-radius: 999px;
            object-fit: cover;
            opacity: 0.16;
            pointer-events: none;
            z-index: 1;
        }}
        .corner-art-br {{
            position: fixed;
            bottom: 12px;
            right: 18px;
            width: 110px;
            opacity: 0.22;
            pointer-events: none;
            z-index: 1;
        }}
        @media (max-width: 900px) {{
            .corner-art-tr, .corner-art-bl, .corner-art-br {{ display: none; }}
        }}
        </style>
        <img src="{_art_paisley}" class="corner-art-tr" alt="" />
        <img src="{_art_turq}" class="corner-art-bl" alt="" />
        <img src="{_art_elephant}" class="corner-art-br" alt="" />
        """,
        unsafe_allow_html=True,
    )
elif active_page == "Home":
    _home_bg_uri = _load_art_uri("home_heritage_bg.jpg")
    if _home_bg_uri:
        st.markdown(
            f"""
            <style>
            .home-heritage-backdrop {{
                position: fixed;
                inset: 0;
                background-image: url("{_home_bg_uri}");
                background-size: cover;
                background-position: center 42%;
                background-repeat: no-repeat;
                opacity: 0.22;
                pointer-events: none;
                z-index: 0;
                animation: qalbiBackdropBloom 0.95s cubic-bezier(0.22, 1, 0.36, 1) both;
            }}
            [data-testid="stAppViewContainer"] > .main,
            [data-testid="stMain"] {{
                position: relative;
                z-index: 2;
            }}
            </style>
            <div class="home-heritage-backdrop" aria-hidden="true"></div>
            """,
            unsafe_allow_html=True,
        )
elif active_page == "Studio":
    _studio_bg_uri = _load_art_uri("studio_heritage_bg.jpg")
    if _studio_bg_uri:
        st.markdown(
            f"""
            <style>
            .studio-heritage-backdrop {{
                position: fixed;
                inset: 0;
                background-image: url("{_studio_bg_uri}");
                background-size: cover;
                background-position: center center;
                background-repeat: no-repeat;
                opacity: 0.16;
                pointer-events: none;
                z-index: 0;
                animation: qalbiBackdropBloom 0.95s cubic-bezier(0.22, 1, 0.36, 1) both;
            }}
            [data-testid="stAppViewContainer"] > .main,
            [data-testid="stMain"] {{
                position: relative;
                z-index: 2;
            }}
            /* High-visibility frosted parchment surfaces for all Studio options */
            .st-key-studio_story_card {{
                background: linear-gradient(145deg, rgba(252, 248, 241, 0.96), rgba(242, 233, 219, 0.94)) !important;
                backdrop-filter: blur(14px) !important;
                -webkit-backdrop-filter: blur(14px) !important;
            }}
            [data-testid="stFileUploaderDropzone"] {{
                background: rgba(252, 248, 241, 0.95) !important;
                backdrop-filter: blur(12px) !important;
                border-color: rgba(158, 46, 36, 0.38) !important;
                box-shadow: 0 10px 26px rgba(22, 29, 53, 0.10) !important;
            }}
            div[data-testid="stRadio"]:not(.st-key-top_nav_radio) > div[role="radiogroup"] label {{
                background: rgba(252, 248, 241, 0.95) !important;
                color: #1C2133 !important;
                border: 1px solid rgba(158, 46, 36, 0.24) !important;
                box-shadow: 0 4px 12px rgba(22, 29, 53, 0.08) !important;
                font-weight: 500 !important;
            }}
            div[data-testid="stRadio"]:not(.st-key-top_nav_radio) > div[role="radiogroup"] label:hover {{
                background: #FFFFFF !important;
                border-color: rgba(158, 46, 36, 0.55) !important;
            }}
            [data-testid="stSelectbox"] [data-baseweb="select"] > div,
            [data-testid="stTextInput"] [data-baseweb="input"],
            [data-testid="stNumberInput"] [data-baseweb="input"],
            [data-testid="stTextArea"] [data-baseweb="textarea"] {{
                background: rgba(252, 248, 241, 0.96) !important;
                color: #1C2133 !important;
            }}
            [data-testid="stCheckbox"],
            [data-testid="stSlider"] {{
                background: rgba(252, 248, 241, 0.90) !important;
                backdrop-filter: blur(10px) !important;
                padding: 0.45rem 0.85rem !important;
                border-radius: 16px !important;
                border: 1px solid rgba(200, 138, 43, 0.24) !important;
                box-shadow: 0 4px 12px rgba(22, 29, 53, 0.06) !important;
            }}
            [data-testid="stWidgetLabel"] p,
            [data-testid="stSubheader"] h2,
            [data-testid="stSubheader"] h3,
            [data-testid="stMarkdownContainer"] h2,
            [data-testid="stMarkdownContainer"] h3,
            [data-testid="stMarkdownContainer"] h4 {{
                color: #181E30 !important;
                text-shadow: 0 1px 12px rgba(248, 242, 231, 0.95), 0 0 4px rgba(248, 242, 231, 0.9) !important;
            }}
            </style>
            <div class="studio-heritage-backdrop" aria-hidden="true"></div>
            """,
            unsafe_allow_html=True,
        )
elif active_page == "Catalogue":
    _cat_bg_uri = _load_art_uri("catalogue_heritage_bg.jpg")
    if _cat_bg_uri:
        st.markdown(
            f"""
            <style>
            .catalogue-heritage-backdrop {{
                position: fixed;
                inset: 0;
                background-image: url("{_cat_bg_uri}");
                background-size: cover;
                background-position: center center;
                background-repeat: no-repeat;
                opacity: 0.18;
                pointer-events: none;
                z-index: 0;
                animation: qalbiBackdropBloom 0.95s cubic-bezier(0.22, 1, 0.36, 1) both;
            }}
            [data-testid="stAppViewContainer"] > .main,
            [data-testid="stMain"] {{
                position: relative;
                z-index: 2;
            }}
            [class*="st-key-cat_card_"] {{
                background: linear-gradient(155deg, rgba(252, 248, 241, 0.94), rgba(243, 235, 222, 0.91)) !important;
                backdrop-filter: blur(12px) !important;
                -webkit-backdrop-filter: blur(12px) !important;
                border-radius: 24px !important;
                padding: 0.95rem 0.95rem 1.05rem 0.95rem !important;
                border: 1px solid rgba(158, 46, 36, 0.20) !important;
                box-shadow: 0 12px 28px rgba(22, 29, 53, 0.10) !important;
                margin-bottom: 1.1rem !important;
                transition: transform 0.28s ease, box-shadow 0.28s ease !important;
                animation: fadeSlideUp 0.62s cubic-bezier(0.22, 1, 0.36, 1) both !important;
            }}
            [class*="st-key-cat_card_"]:hover {{
                transform: translateY(-4px) !important;
                box-shadow: 0 18px 36px rgba(22, 29, 53, 0.16) !important;
                border-color: rgba(200, 138, 43, 0.45) !important;
            }}
            [data-testid="stSubheader"] h2,
            [data-testid="stSubheader"] h3 {{
                color: #181E30 !important;
                text-shadow: 0 1px 12px rgba(248, 242, 231, 0.96) !important;
            }}
            </style>
            <div class="catalogue-heritage-backdrop" aria-hidden="true"></div>
            """,
            unsafe_allow_html=True,
        )
elif active_page == "About":
    _about_bg_uri = _load_art_uri("about_heritage_bg.jpg")
    if _about_bg_uri:
        st.markdown(
            f"""
            <style>
            .about-heritage-backdrop {{
                position: fixed;
                inset: 0;
                background-image: url("{_about_bg_uri}");
                background-size: cover;
                background-position: center center;
                background-repeat: no-repeat;
                opacity: 0.16;
                pointer-events: none;
                z-index: 0;
                animation: qalbiBackdropBloom 0.95s cubic-bezier(0.22, 1, 0.36, 1) both;
            }}
            [data-testid="stAppViewContainer"] > .main,
            [data-testid="stMain"] {{
                position: relative;
                z-index: 2;
            }}
            .about-hero-card {{
                background: linear-gradient(135deg, rgba(252, 248, 241, 0.95) 0%, rgba(242, 232, 216, 0.92) 60%, rgba(232, 217, 194, 0.90) 100%) !important;
                backdrop-filter: blur(14px) !important;
                -webkit-backdrop-filter: blur(14px) !important;
                border: 1px solid rgba(200, 138, 43, 0.28) !important;
            }}
            .about-quote-box {{
                background: rgba(252, 248, 241, 0.90) !important;
                backdrop-filter: blur(10px) !important;
                border-radius: 22px !important;
                border: 1px solid rgba(200, 138, 43, 0.24) !important;
                box-shadow: 0 10px 26px rgba(22, 29, 53, 0.08) !important;
            }}
            .art-card {{
                background: linear-gradient(155deg, rgba(252, 248, 241, 0.95), rgba(242, 233, 219, 0.92)) !important;
                backdrop-filter: blur(12px) !important;
                border: 1px solid rgba(158, 46, 36, 0.18) !important;
            }}
            [data-testid="stMarkdownContainer"] h2,
            [data-testid="stMarkdownContainer"] h3,
            [data-testid="stCaptionContainer"] p {{
                color: #181E30 !important;
                text-shadow: 0 1px 12px rgba(248, 242, 231, 0.96) !important;
            }}
            </style>
            <div class="about-heritage-backdrop" aria-hidden="true"></div>
            """,
            unsafe_allow_html=True,
        )


# ==============================================================================
# 1. HOME PAGE (RUMA-Inspired Architectural Ceramic Landing Page)
# ==============================================================================
_active_stage_slug = ITEM_TO_SLUG.get(active_page, "home")
_page_stage_stack = ExitStack()
_page_stage_stack.enter_context(st.container(key=f"qalbi_page_stage_{_active_stage_slug}"))

if active_page == "Home":
    hero_stone = _load_hero_stone_uri()
    hero_showcase = _load_hero_showcase_uri()
    stone_bg_css = f"url('{hero_stone}') center/cover no-repeat," if hero_stone else ""

    st.markdown(
        f"""
        <style>
        .ruma-hero {{
            position: relative;
            overflow: hidden;
            border-radius: 22px;
            background:
                linear-gradient(125deg, rgba(251, 247, 243, 0.90) 0%, rgba(244, 232, 236, 0.84) 52%, rgba(210, 232, 247, 0.76) 100%);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            padding: clamp(1.35rem, 3.5vw, 3rem) clamp(1.1rem, 4vw, 3rem) clamp(1.8rem, 4vw, 3.4rem) clamp(1.1rem, 4vw, 3rem);
            margin-bottom: 2.2rem;
            box-shadow: 0 24px 56px rgba(36, 48, 68, 0.12);
            border: 1px solid rgba(212, 138, 69, 0.24);
            color: #243044;
        }}
        .ruma-topbar {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 3.2rem;
            font-size: 0.72rem;
            letter-spacing: 0.22em;
            text-transform: uppercase;
            color: #5C554E;
        }}
        .ruma-brand {{
            font-weight: 600;
            letter-spacing: 0.35em;
            color: #3C3732;
        }}
        .ruma-links {{
            display: flex;
            gap: 2.2rem;
        }}
        .ruma-cta-pill {{
            background: #A15E42;
            color: #FAF7F2;
            padding: 0.65rem 1.35rem;
            font-size: 0.72rem;
            font-weight: 500;
            letter-spacing: 0.16em;
            border-radius: 3px;
        }}
        .ruma-grid {{
            display: grid;
            grid-template-columns: 1.15fr 0.85fr;
            gap: 2rem;
            align-items: center;
        }}
        .ruma-headline {{
            font-family: 'Cormorant Garamond', Georgia, serif !important;
            font-size: clamp(2.8rem, 5vw, 4.6rem);
            font-weight: 500;
            line-height: 1.02;
            letter-spacing: 0.01em;
            color: #3C3732;
            margin: 0 0 1.4rem 0;
        }}
        .ruma-accent {{
            color: #C47144;
        }}
        .ruma-kicker {{
            font-size: 0.72rem;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            color: #6B645C;
            line-height: 1.6;
            max-width: 260px;
        }}
        .ruma-stage {{
            position: relative;
            min-height: 310px;
            display: flex;
            align-items: flex-end;
            justify-content: center;
        }}
        .ruma-contact-circle {{
            position: absolute;
            right: 8%;
            top: 24%;
            width: 78px;
            height: 78px;
            border-radius: 999px;
            background: rgba(145, 132, 120, 0.55);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(255, 255, 255, 0.35);
            color: #FAF7F2;
            font-size: 0.64rem;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            display: flex;
            align-items: center;
            justify-content: center;
            text-align: center;
            line-height: 1.3;
        }}
        .ruma-discover {{
            position: absolute;
            right: 4%;
            bottom: 8%;
            font-size: 0.65rem;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            color: #FAF7F2;
            text-shadow: 0 2px 8px rgba(0,0,0,0.35);
        }}
        @media (max-width: 820px) {{
            .ruma-grid {{ grid-template-columns: 1fr; gap: 1.5rem; }}
            .ruma-links {{ display: none; }}
            .ruma-stage {{ min-height: auto !important; justify-content: center !important; }}
            .ruma-contact-circle {{ width: 64px; height: 64px; font-size: 0.58rem; right: 6%; top: 10%; }}
            .ruma-discover {{ right: 8%; bottom: 6%; }}
            .ruma-kicker {{ max-width: 100%; }}
        }}
        </style>
        <div class="ruma-hero atelier-fade">
            <div class="ruma-grid">
                <div>
                    <h1 class="ruma-headline">
                        OBJECTS <span class="ruma-accent">WITH</span><br/>
                        <span class="ruma-accent">SOUL</span> SHAPED<br/>
                        BY HAND<span class="ruma-accent">.</span>
                    </h1>
                    <div class="ruma-kicker">
                        Handcrafted ceramics, pottery &amp; artisan textiles for everyday living
                    </div>
                </div>
                <div class="ruma-stage" style="position: relative; width: 100%;">
                    <img
                        src="{hero_showcase}"
                        alt="Handcrafted textured linen and burlap art"
                        style="width: 100%; max-width: 390px; max-height: 440px; object-fit: cover; border-radius: 24px; box-shadow: 0 22px 44px rgba(44, 42, 40, 0.22); border: 1px solid rgba(255,255,255,0.45);"
                    />
                    <div class="ruma-contact-circle">Contact<br/>Us ↗</div>
                    <div class="ruma-discover">Discover<br/>Our Story</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cta_col1, cta_col2, cta_col3, cta_col4 = st.columns([0.8, 1, 1, 0.8])
    with cta_col2:
        if st.button("Enter Photo Studio  →", width="stretch"):
            st.query_params["page"] = "studio"
            st.session_state["active_page"] = "Studio"
            st.rerun()
    with cta_col3:
        if st.button("Explore Catalogue  ↗", width="stretch"):
            st.query_params["page"] = "catalogue"
            st.session_state["active_page"] = "Catalogue"
            st.rerun()

    featured_products_carousel(load_all_catalogue_products(), interval_ms=1000, height=635)

# ==============================================================================
# 2. STUDIO PAGE (Photo Enhancement, Radial Filter Wheel, Before/After Slider)
# ==============================================================================
elif active_page == "Studio":
    st.markdown('<div class="atelier-fade">', unsafe_allow_html=True)
    st.subheader("1. Product Photograph & Story")
    left, right = st.columns([1, 1], gap="large")
    with left:
        uploaded_files = st.file_uploader(
            "Upload product photo(s) — select multiple for batch export",
            type=["jpg", "jpeg", "png", "webp"],
            accept_multiple_files=True,
        )

        # Quick Sample Gallery
        samples_dir = Path(__file__).resolve().parent / "assets" / "samples"
        sample_map = {
            "Terracotta Vase": samples_dir / "terracotta_vase.png",
            "Oak Bowl": samples_dir / "oak_bowl.png",
            "Handloom Scarf": samples_dir / "handloom_scarf.png",
        }
        st.caption("Or try a sample craft piece:")
        s_cols = st.columns(3, gap="small")
        for idx, (s_label, s_path) in enumerate(sample_map.items()):
            with s_cols[idx]:
                if s_path.exists() and st.button(s_label, key=f"sample_{idx}", width="stretch"):
                    st.session_state["sample_path"] = str(s_path)

        batch_images: list[tuple[str, Image.Image]] = []
        if uploaded_files:
            st.session_state.pop("sample_path", None)
            max_bytes = 15 * 1024 * 1024
            for uf in uploaded_files:
                if getattr(uf, "size", 0) > max_bytes:
                    st.warning(f"Skipped '{uf.name}': file exceeds the 15 MB upload limit.")
                    continue
                try:
                    with Image.open(uf) as opened_img:
                        batch_images.append((uf.name, opened_img.convert("RGB")))
                except Exception:
                    st.error(f"Could not read '{uf.name}'. Please upload a valid JPG, PNG, or WEBP image.")
        elif st.session_state.get("sample_path") and Path(st.session_state["sample_path"]).exists():
            sp = Path(st.session_state["sample_path"])
            batch_images.append((sp.name, Image.open(sp).convert("RGB")))

        if batch_images:
            original = batch_images[0][1]
            caption_txt = (
                f"Original upload ({len(batch_images)} photo(s) loaded)"
                if len(batch_images) > 1
                else "Original studio upload"
            )
            st.image(original, caption=caption_txt, width="stretch")
        else:
            original = None

    with right:
        with st.container(key="studio_story_card"):
            st.markdown(
                """
                <div class="studio-card-header">
                    <div class="studio-card-kicker">Craft Listing</div>
                    <div class="studio-card-title">Piece &amp; Artisan Story</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            product_name = st.text_input("Product name", placeholder="e.g. Handcrafted Terracotta Vase")
            category = st.selectbox(
                "Category",
                [
                    "Pottery",
                    "Handicrafts",
                    "Jewellery",
                    "Textiles",
                    "Woodwork",
                    "Paintings",
                    "Home decor",
                    "Toys",
                    "Other",
                ],
            )
            price = st.number_input("Price (₹)", min_value=0.0, value=0.0, step=50.0)
            description = st.text_area(
                "Product description",
                placeholder="Describe the clay, glaze, weave, or craft story behind this piece.",
            )
            st.markdown('<div class="studio-card-divider">Artisan Provenance</div>', unsafe_allow_html=True)
            artisan_name = st.text_input("Artisan / studio name", placeholder="e.g. Ramesh Kumhar Workshop")
            contact_handle = st.text_input("Contact / UPI / Instagram (optional)", placeholder="e.g. @qalbi_art_gallery")
            auto_open_cat = st.checkbox("Open Catalogue immediately after upload", value=True, key="studio_auto_open_cat")
            top_publish_clicked = st.button(
                "🚀 Upload & Publish to Catalogue  →",
                key="studio_top_publish",
                type="primary",
                disabled=(original is None),
                width="stretch",
            )
            if original is None:
                st.caption("Upload a craft photo on the left (or pick a sample) to enable publishing.")

    st.markdown("---")
    st.subheader("2. Editorial Studio Adjustments")

    ADJUSTMENT_SPECS = {
        "Brightness": {"key": "brightness", "icon": "☀", "min": 0.6, "max": 1.5, "step": 0.02, "fmt": "pct"},
        "Contrast": {"key": "contrast", "icon": "◐", "min": 0.6, "max": 1.6, "step": 0.02, "fmt": "pct"},
        "Saturation": {"key": "saturation", "icon": "◈", "min": 0.0, "max": 1.8, "step": 0.02, "fmt": "pct"},
        "Warmth": {"key": "warmth", "icon": "☼", "min": -40, "max": 40, "step": 2, "fmt": "signed"},
        "Sharpness": {"key": "sharpness", "icon": "△", "min": 0.5, "max": 2.0, "step": 0.05, "fmt": "mult"},
        "CLAHE Contrast": {"key": "clahe_clip", "icon": "❖", "min": 0.0, "max": 4.0, "step": 0.2, "fmt": "dec"},
        "Clarity": {"key": "clarity", "icon": "✦", "min": 0.0, "max": 1.5, "step": 0.05, "fmt": "dec"},
        "Vignette": {"key": "vignette", "icon": "◎", "min": 0.0, "max": 0.8, "step": 0.05, "fmt": "ratio"},
        "Matte Fade": {"key": "matte_fade", "icon": "◫", "min": 0.0, "max": 0.4, "step": 0.02, "fmt": "ratio"},
        "Sepia Tint": {"key": "sepia", "icon": "♨", "min": 0.0, "max": 1.0, "step": 0.05, "fmt": "ratio"},
        "Auto White Balance": {"key": "auto_wb", "icon": "⚖", "fmt": "bool"},
    }

    if "preset_category" not in st.session_state:
        st.session_state["preset_category"] = "Editorial & Mood"
    if "preset_name" not in st.session_state:
        st.session_state["preset_name"] = "Editorial Matte"
    if "adj" not in st.session_state:
        st.session_state["adj"] = dict(FILTER_PRESETS[st.session_state["preset_name"]])
    if "active_adj" not in st.session_state:
        st.session_state["active_adj"] = "Brightness"

    # Categorized Preset Dropdowns + Reset
    p_col1, p_col2, p_col3 = st.columns([1.6, 1.8, 0.9], gap="medium")
    cat_list = list(PRESET_CATEGORIES.keys())
    with p_col1:
        chosen_cat = st.selectbox(
            "Preset Category",
            cat_list,
            index=cat_list.index(st.session_state["preset_category"])
            if st.session_state["preset_category"] in cat_list
            else 0,
        )
    cat_presets = PRESET_CATEGORIES[chosen_cat]
    if chosen_cat != st.session_state["preset_category"]:
        st.session_state["preset_category"] = chosen_cat
        first_preset = cat_presets[0]
        st.session_state["preset_name"] = first_preset
        st.session_state["adj"] = dict(FILTER_PRESETS[first_preset])
        st.rerun()

    with p_col2:
        cur_p_idx = cat_presets.index(st.session_state["preset_name"]) if st.session_state["preset_name"] in cat_presets else 0
        chosen_preset = st.selectbox(
            "Editorial Preset",
            cat_presets,
            index=cur_p_idx,
        )
        if chosen_preset != st.session_state["preset_name"]:
            st.session_state["preset_name"] = chosen_preset
            st.session_state["adj"] = dict(FILTER_PRESETS[chosen_preset])
            st.rerun()

    with p_col3:
        st.markdown("<div style='height: 1.7rem;'></div>", unsafe_allow_html=True)
        if st.button("Reset Filters", key="reset_filters_btn", width="stretch"):
            st.session_state["preset_category"] = "Monochrome & Custom"
            st.session_state["preset_name"] = "Custom"
            st.session_state["adj"] = dict(FILTER_PRESETS["Custom"])
            st.rerun()

    preset_name = st.session_state["preset_name"]
    adj_names = list(ADJUSTMENT_SPECS.keys())
    adj_icons = {name: spec["icon"] for name, spec in ADJUSTMENT_SPECS.items()}

    # 3-Column Studio: Left = Radial Wheel | Center = Active Control | Right = Live Preview
    col_wheel, col_ctrl, col_preview = st.columns([1.05, 1.15, 1.1], gap="large")

    with col_wheel:
        selected_adj = filter_wheel(
            filters=adj_names,
            selected_filter=st.session_state["active_adj"],
            icons=adj_icons,
            label="Adjustments",
            key="studio_adj_wheel",
        )
        if selected_adj != st.session_state["active_adj"]:
            st.session_state["active_adj"] = selected_adj

    active_name = st.session_state["active_adj"]
    spec = ADJUSTMENT_SPECS[active_name]
    adj_key = spec["key"]
    cur_val = st.session_state["adj"][adj_key]

    def _format_adj(val, fmt_type: str) -> str:
        if fmt_type == "pct":
            pct = round((float(val) - 1.0) * 100)
            return f"{pct:+d}%"
        if fmt_type == "signed":
            return f"{int(val):+d}"
        if fmt_type == "mult":
            return f"{float(val):.2f}×"
        if fmt_type == "ratio":
            return f"{round(float(val) * 100)}%"
        if fmt_type == "bool":
            return "ON" if val else "OFF"
        return f"{float(val):.2f}"

    with col_ctrl:
        st.markdown(
            f"""
            <div class="status-card" style="margin-bottom: 1rem;">
                <div style="font-size: 0.72rem; letter-spacing: 0.16em; text-transform: uppercase; color: #7A746E;">
                    Active Adjustment
                </div>
                <div style="display:flex; justify-content:space-between; align-items:baseline; margin-top: 0.35rem;">
                    <span style="font-family:'Cormorant Garamond', Georgia, serif; font-size: 2rem; letter-spacing: 0.08em; text-transform: uppercase; color: #2C2A28;">
                        {active_name}
                    </span>
                    <span style="font-size: 1.25rem; font-weight: 600; color: #8B6D5C;">
                        {_format_adj(cur_val, spec['fmt'])}
                    </span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if spec["fmt"] == "bool":
            new_val = st.toggle(
                f"Enable {active_name}",
                value=bool(cur_val),
                key=f"ctrl_{adj_key}",
            )
        elif spec["fmt"] == "signed":
            new_val = st.slider(
                active_name,
                int(spec["min"]),
                int(spec["max"]),
                int(cur_val),
                int(spec["step"]),
                key=f"ctrl_{adj_key}",
                label_visibility="collapsed",
            )
        else:
            new_val = st.slider(
                active_name,
                float(spec["min"]),
                float(spec["max"]),
                float(cur_val),
                float(spec["step"]),
                key=f"ctrl_{adj_key}",
                label_visibility="collapsed",
            )
        st.session_state["adj"][adj_key] = new_val
        st.caption("Scroll or drag the wheel on the left to switch adjustments.")

    adj_vals = st.session_state["adj"]
    brightness = float(adj_vals["brightness"])
    contrast = float(adj_vals["contrast"])
    saturation = float(adj_vals["saturation"])
    warmth = int(adj_vals["warmth"])
    sharpness = float(adj_vals["sharpness"])
    clahe_clip = float(adj_vals["clahe_clip"])
    clarity = float(adj_vals["clarity"])
    vignette = float(adj_vals["vignette"])
    matte_fade = float(adj_vals["matte_fade"])
    sepia = float(adj_vals["sepia"])
    auto_wb = bool(adj_vals["auto_wb"])

    st.markdown(
        """
        <style>
        /* Interactive spring pop animations for cards and controls */
        @keyframes popIn {
            0% { opacity: 0; transform: scale(0.96) translateY(8px); }
            100% { opacity: 1; transform: scale(1) translateY(0); }
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: rgba(244, 239, 233, 0.78) !important;
            border: 1px solid rgba(255, 255, 255, 0.65) !important;
            border-radius: 22px !important;
            padding: 1rem 1.15rem !important;
            box-shadow: 0 10px 26px rgba(44, 42, 40, 0.06) !important;
            transition: transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1), box-shadow 280ms ease !important;
            animation: popIn 0.45s cubic-bezier(0.34, 1.56, 0.64, 1) both;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:hover {
            transform: translateY(-4px) scale(1.01);
            box-shadow: 0 18px 38px rgba(44, 42, 40, 0.13) !important;
        }
        div[data-testid="stRadio"] label,
        div[data-testid="stCheckbox"] label,
        div[data-testid="stSelectbox"] > div {
            transition: transform 220ms cubic-bezier(0.34, 1.56, 0.64, 1), box-shadow 220ms ease;
        }
        div[data-testid="stRadio"] label:hover,
        div[data-testid="stCheckbox"] label:hover {
            transform: translateY(-2px) scale(1.02);
        }
        div[data-testid="stRadio"] label:active {
            transform: scale(0.96);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("#### Background Cutting, Scene & Framing")
    BACKDROP_CATEGORIES = {
        "Auto Match": ["Auto (Colour-Matched)"],
        "Table Scenes": [k for k in TABLE_SCENES if k.startswith("Table:")] + ["Wooden Table"],
        "Grass & Nature": [k for k in TABLE_SCENES if k.startswith("Grass:")] + ["Natural Grass"],
        "Marble & Stone": [k for k in TABLE_SCENES if k.startswith("Marble:")] + ["Marble Tile"],
        "Studio Solids": ["Warm Cream", "Pure White", "Soft Studio Gradient", "Transparent", "Custom Color"],
    }

    bg_col1, bg_col2, bg_col3 = st.columns(3, gap="large")
    with bg_col1:
        with st.container(border=True):
            st.markdown("**1. Cutout & Edge Style**")
            method = st.radio(
                "Background removal",
                ["Keep original background", "Smart Studio Cutout"],
                index=1,
            )
            cutout_active = method == "Smart Studio Cutout"
            edge_style = st.radio(
                "Edge cutting style",
                ["Sharp (Crisp Cut)", "Soft (1px Anti-Alias)"],
                horizontal=True,
                disabled=not cutout_active,
            )
            sensitivity = st.slider("Colour sensitivity", 8, 40, 18, 2, disabled=not cutout_active)
            border_margin_pct = st.slider("Outer margin (%)", 1, 20, 3, 1, disabled=not cutout_active)

    with bg_col2:
        with st.container(border=True):
            st.markdown("**2. Backdrop Scene & Precision**")
            backdrop_disabled = not cutout_active
            bd_cat = st.selectbox(
                "Backdrop Category",
                list(BACKDROP_CATEGORIES.keys()),
                index=0,
                disabled=backdrop_disabled,
            )
            backdrop_type = st.selectbox(
                "Scene / Surface",
                BACKDROP_CATEGORIES[bd_cat],
                index=0,
                disabled=backdrop_disabled,
            )
            custom_color = "#FFFFFF"
            if backdrop_type == "Custom Color" and not backdrop_disabled:
                custom_color = st.color_picker("Backdrop colour", "#F8F4EC")
            mask_adjust_px = st.slider("Edge expand / tighten (px)", -4, 4, 0, 1, disabled=not cutout_active)
            c_sub1, c_sub2 = st.columns(2)
            with c_sub1:
                keep_main_only = st.checkbox("Drop stray spots", value=True, disabled=not cutout_active)
            with c_sub2:
                fill_holes = st.checkbox("Fill highlights", value=False, disabled=not cutout_active)
            add_shadow = st.checkbox(
                "Add soft shadow & base grounding",
                value=True,
                disabled=backdrop_disabled or backdrop_type == "Transparent",
            )

    with bg_col3:
        with st.container(border=True):
            st.markdown("**3. Framing & Social Ad Card**")
            ratio_label = st.selectbox("Advertisement aspect ratio", list(ASPECT_RATIOS.keys()), index=0)
            add_promo_card = st.checkbox("Add social advertisement card", value=False)
            ad_template = st.selectbox(
                "Ad card template",
                AD_TEMPLATES,
                index=0,
                disabled=not add_promo_card,
            )
            st.markdown(
                f"""
                <div style="margin-top:0.65rem; padding:0.7rem 0.9rem; border-radius:14px; background:rgba(139,109,92,0.1); font-size:0.78rem; color:#2C2A28; line-height:1.5;">
                    <strong>Active Setup</strong><br/>
                    Mode: {'Cutout' if cutout_active else 'Original'} • {edge_style.split(' ')[0]}<br/>
                    Scene: {backdrop_type}<br/>
                    Ratio: {ratio_label.split(' ')[0]}
                </div>
                """,
                unsafe_allow_html=True,
            )

    def _run_studio_pipeline(src_img: Image.Image) -> tuple[Image.Image, dict | None]:
        enh = enhance_image(
            src_img,
            brightness=brightness,
            contrast=contrast,
            saturation=saturation,
            warmth=warmth,
            sharpness=sharpness,
            clahe_clip=clahe_clip,
            clarity=clarity,
            vignette=vignette,
            matte_fade=matte_fade,
            sepia=sepia,
            auto_wb=auto_wb,
        )
        detected_info = None
        if cutout_active:
            cutout_orig = remove_background(
                src_img,
                border_margin=border_margin_pct / 100.0,
                sensitivity=float(sensitivity),
                sharp_edges=(edge_style == "Sharp (Crisp Cut)"),
                keep_main_only=keep_main_only,
                mask_adjust_px=mask_adjust_px,
                fill_holes=fill_holes,
            )
            cutout = enh.convert("RGBA")
            cutout.putalpha(cutout_orig.split()[3])
            detected_info = analyze_product_color(cutout)
            staged_img = apply_backdrop(cutout, backdrop_type, custom_color, add_shadow)
        else:
            staged_img = enh.convert("RGBA")

        framed_img = frame_aspect_ratio(
            staged_img,
            ratio_label=ratio_label,
            backdrop_type="Warm Cream" if backdrop_disabled else backdrop_type,
            custom_color=custom_color,
        )
        if add_promo_card:
            out_img = create_promo_card(
                framed_img,
                product_name,
                float(price),
                category,
                artisan_name,
                template=ad_template,
                contact_handle=contact_handle,
            )
        else:
            out_img = framed_img
        return out_img, detected_info

    processed = None
    if original is not None:
        try:
            processed, color_info = _run_studio_pipeline(original)
            if color_info and backdrop_type == "Auto (Colour-Matched)":
                bg_col2.caption(
                    f"Detected: **{color_info['tone']}** (`{color_info['hex']}`) → **{color_info['recommended_backdrop']}**"
                )

            with col_preview:
                st.image(processed, caption=f"Live Preview • {active_name}", width="stretch")

            st.markdown('<div id="full-comparison-anchor"></div>', unsafe_allow_html=True)
            st.markdown("#### Interactive Before / After Comparison")
            st.caption("Drag the handle left or right to compare the original photo against your studio enhancement.")
            before_after_slider(original, processed, before_label="Original", after_label=preset_name)

            live_preview_dock(
                original,
                processed,
                preset_name=preset_name,
                active_filter_label=f"{active_name}: {_format_adj(cur_val, spec['fmt'])}",
                visible=True,
            )

            dl_col1, dl_col2 = st.columns(2, gap="medium")
            with dl_col1:
                st.download_button(
                    "Download Ad-Ready PNG  →",
                    data=image_to_png_bytes(processed),
                    file_name="enhanced_artisan_product.png",
                    mime="image/png",
                )
            with dl_col2:
                if len(batch_images) > 1:
                    zip_buf = BytesIO()
                    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
                        for fname, b_img in batch_images:
                            b_out, _ = _run_studio_pipeline(b_img)
                            stem = Path(fname).stem
                            zf.writestr(f"{stem}_enhanced.png", image_to_png_bytes(b_out))
                    st.download_button(
                        f"Batch Export All ({len(batch_images)}) ZIP  →",
                        data=zip_buf.getvalue(),
                        file_name="artisan_batch_export.zip",
                        mime="application/zip",
                    )
        except Exception as exc:
            processed = original
            st.warning(f"Could not process image: {exc}")
    else:
        with col_preview:
            st.markdown(
                """
                <div class="status-card" style="height: 360px; display:flex; align-items:center; justify-content:center; text-align:center; color:#7A746E;">
                    Upload a product photo above to see your live preview here.
                </div>
                """,
                unsafe_allow_html=True,
            )
        live_preview_dock(None, None, visible=False)

    st.markdown("---")
    publish_label = "🚀 Upload & Publish to Catalogue  →" if cloud_ready else "💾 Save to Lookbook  →"
    bottom_publish_clicked = st.button(
        publish_label,
        key="studio_bottom_publish",
        type="primary",
        disabled=(original is None),
    )

    if top_publish_clicked or bottom_publish_clicked:
        if not product_name.strip():
            st.error("Please enter a product name before uploading to the Catalogue.")
        else:
            with st.spinner("Uploading image and publishing to Catalogue..."):
                try:
                    product_id = str(uuid.uuid4())
                    export_img = (processed if processed is not None else original).copy()
                    # Resize oversized phone photos cleanly for fast, reliable Cloudinary CDN upload
                    if max(export_img.size) > 1800:
                        export_img.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
                    image_bytes = image_to_png_bytes(export_img)
                    if len(image_bytes) > 9_500_000:
                        jpg_buf = BytesIO()
                        export_img.convert("RGB").save(jpg_buf, format="JPEG", quality=90, optimize=True)
                        image_bytes = jpg_buf.getvalue()

                    if cloud_ready:
                        image_url = cloudinary_svc.upload_product_image(product_id, image_bytes)
                    else:
                        image_url = local_store.save_image(product_id, image_bytes)

                    record = {
                        "id": product_id,
                        "product_name": product_name.strip(),
                        "category": category,
                        "price": float(price),
                        "description": description.strip(),
                        "artisan_name": artisan_name.strip(),
                        "contact_handle": contact_handle.strip(),
                        "image_url": image_url,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                        "storage_mode": "cloud" if cloud_ready else "local",
                        "cv_processing": {
                            "preset": preset_name,
                            "method": method,
                            "backdrop": backdrop_type if cutout_active else "Original",
                            "aspect_ratio": ratio_label,
                            "promo_card": bool(add_promo_card),
                        },
                    }

                    if cloud_ready:
                        firebase.save_product(record)
                    else:
                        local_store.save_product(record)

                    st.session_state["just_published_name"] = product_name.strip()
                    if auto_open_cat:
                        st.query_params["page"] = "catalogue"
                        st.session_state["active_page"] = "Catalogue"
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not upload product: {exc}")

    if st.session_state.get("just_published_name") and active_page == "Studio":
        pub_name = st.session_state.pop("just_published_name")
        st.success(f"🎉 '{pub_name}' uploaded and published to your Catalogue!")
    st.markdown("</div>", unsafe_allow_html=True)

# ==============================================================================
# 3. CATALOGUE PAGE (Editorial Gallery + Radial Filter Wheel)
# ==============================================================================
elif active_page == "Catalogue":
    st.markdown('<div class="atelier-fade">', unsafe_allow_html=True)
    if st.session_state.get("just_published_name"):
        pub_name = st.session_state.pop("just_published_name")
        st.success(f"🎉 '{pub_name}' has been uploaded and added to the Catalogue!")
    st.subheader("Artisan Lookbook & Catalogue")
    try:
        products = load_all_catalogue_products()
        if not products:
            st.markdown(
                "<p style='color:#6B645C; margin-bottom:1.2rem;'>Your lookbook awaits its first published craft piece. Explore our curated heritage motifs below or open the Studio to enhance and publish your own.</p>",
                unsafe_allow_html=True,
            )
            e_c1, e_c2, e_c3 = st.columns(3, gap="large")
            empty_cards = [
                ("art_mandala_linen.jpg", "Linen & Mandala", "Hand-inked geometric motifs on raw woven cloth."),
                ("art_arch_illumination.jpg", "Illuminated Arch", "Turquoise & gold brushwork inspired by royal ateliers."),
                ("art_medallion_cream.jpg", "Heritage Medallion", "Timeless calligraphic symmetry for collector pieces."),
            ]
            for col_obj, (fname, title_txt, desc_txt) in zip([e_c1, e_c2, e_c3], empty_cards):
                with col_obj:
                    st.markdown(
                        f"""
                        <div class="art-card atelier-fade">
                            <img src="{_load_art_uri(fname)}" class="art-card-visual" style="height:240px; object-fit:cover;" alt="{title_txt}" />
                            <div class="art-card-body">
                                <div class="art-card-tag">Atelier Archive</div>
                                <div class="art-card-title">{title_txt}</div>
                                <div class="art-card-desc">{desc_txt}</div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            if st.button("Create First Listing in Studio  →"):
                st.query_params["page"] = "studio"
                st.session_state["active_page"] = "Studio"
                st.rerun()
        else:
            categories = ["All"] + sorted({p.get("category", "Other") for p in products})
            if "selected_cat" not in st.session_state or st.session_state["selected_cat"] not in categories:
                st.session_state["selected_cat"] = "All"

            gal_left, gal_right = st.columns([3, 1], gap="large")
            with gal_right:
                next_cat = filter_wheel(
                    filters=categories,
                    selected_filter=st.session_state["selected_cat"],
                    label="Category Wheel",
                    key="catalogue_category_wheel",
                )
                if next_cat != st.session_state["selected_cat"]:
                    st.session_state["selected_cat"] = next_cat

            selected_cat = st.session_state["selected_cat"]
            filtered = (
                products
                if selected_cat == "All"
                else [p for p in products if p.get("category") == selected_cat]
            )

            with gal_left:
                cols = st.columns(3, gap="large")
                for index, product in enumerate(filtered):
                    with cols[index % 3]:
                        card_key = f"cat_card_{product.get('id', index)}_{index}"
                        with st.container(key=card_key):
                            image_url = product.get("image_url", "")
                            if image_url:
                                try:
                                    st.image(image_url, width="stretch")
                                except Exception:
                                    st.caption("Image unavailable.")
                            st.markdown(f"**{product.get('product_name', 'Unnamed piece')}**")
                            st.caption(f"{product.get('category', 'Other')} • ₹{product.get('price', 0):,.2f}")
                            if product.get("artisan_name"):
                                st.caption(f"Crafted by {product['artisan_name']}")
                            if product.get("description"):
                                st.write(product["description"])
                            if product.get("storage_mode") == "local" and product.get("id"):
                                if st.button("Remove", key=f"del_{product['id']}"):
                                    local_store.delete_product(product["id"])
                                    st.rerun()
    except Exception as exc:
        st.error(f"Could not load catalogue: {exc}")
    st.markdown("</div>", unsafe_allow_html=True)

# ==============================================================================
# 4. ABOUT PAGE (Exaggerated Luxury Editorial Heritage Spread)
# ==============================================================================
elif active_page == "About":
    a_mandala = _load_art_uri("art_mandala_linen.jpg")
    a_arch = _load_art_uri("art_arch_illumination.jpg")
    a_turq = _load_art_uri("art_turquoise_illumination.jpg")
    a_medallion = _load_art_uri("art_medallion_cream.jpg")
    a_paisley = _load_art_uri("art_paisley_tassel.png")
    a_lantern = _load_art_uri("art_heritage_lantern.png")
    a_elephant = _load_art_uri("art_royal_elephant.png")

    st.markdown(
        f"""
        <div class="atelier-fade about-hero-card">
            <div>
                <div style="font-size:0.74rem; letter-spacing:0.26em; text-transform:uppercase; color:#A15E42; margin-bottom:0.8rem;">
                    The QALBI Manifesto • Heritage &amp; Light
                </div>
                <h1 style="font-family:'Cormorant Garamond', Georgia, serif; font-size:clamp(2.5rem, 4.5vw, 3.8rem); line-height:1.06; color:#3C3732; margin:0 0 1.2rem 0;">
                    Where Ancient Hands Meet Timeless Studio Light.
                </h1>
                <p style="font-size:1rem; line-height:1.75; color:#6B645C; max-width:600px;">
                    QALBI was born from a simple conviction: master potters, terracotta sculptors,
                    miniature painters, and handloom weavers deserve the same visual reverence as luxury
                    design houses. Every curve of clay, every gilded thread, and every natural pigment
                    deserves to be seen clearly, honestly, and beautifully.
                </p>
            </div>
            <div style="display:flex; justify-content:center; gap:1rem; align-items:center;">
                <img src="{a_arch}" style="width:48%; height:260px; object-fit:cover; border-radius:22px; box-shadow:0 16px 34px rgba(60,55,50,0.18);" alt="Illuminated Arch" />
                <img src="{a_mandala}" style="width:48%; height:220px; object-fit:cover; border-radius:22px; margin-top:2.2rem; box-shadow:0 16px 34px rgba(60,55,50,0.16);" alt="Linen Mandala" />
            </div>
        </div>

        <div class="about-quote-box" style="text-align:center; max-width:780px; margin: 1.5rem auto 2.8rem auto; padding: 1.5rem 2rem;">
            <div style="font-family:'Cormorant Garamond', Georgia, serif; font-style:italic; font-size:1.85rem; line-height:1.35; color:#3C3732;">
                “Every hand-thrown vessel and handwoven motif carries the quiet signature of its maker—our craft is simply letting that light shine.”
            </div>
            <div style="margin-top:0.65rem; font-size:0.75rem; letter-spacing:0.2em; text-transform:uppercase; color:#A15E42;">
                QALBI • NCET • BANGALURU
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    p1, p2, p3 = st.columns(3, gap="large")
    pillars = [
        (a_lantern, "01 • Heritage Preservation", "Honouring Centuries of Craft", "From wheel-thrown stoneware to hand-block textiles and brasswork, we celebrate regional techniques passed down across generations."),
        (a_paisley, "02 • Studio Illumination", "Editorial Light Without Friction", "Craftspeople can transform raw workshop photos into gallery-ready lookbook imagery in seconds—no complex retouching software required."),
        (a_elephant, "03 • Dignified Commerce", "Ready for Global Storefronts", "Every enhanced piece can be staged on marble, oak, or meadow backdrops and exported into crisp social and marketplace cards."),
    ]
    for col_p, (img_uri, tag, title_p, body_p) in zip([p1, p2, p3], pillars):
        with col_p:
            st.markdown(
                f"""
                <div class="art-card atelier-fade" style="padding: 1.8rem 1.6rem; min-height: 330px; display:flex; flex-direction:column; justify-content:space-between;">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start;">
                        <span class="art-card-tag">{tag}</span>
                        <img src="{img_uri}" style="width:68px; height:68px; object-fit:contain; border-radius:14px;" alt="{title_p}" />
                    </div>
                    <div>
                        <div class="art-card-title" style="font-size:1.55rem; margin-bottom:0.5rem;">{title_p}</div>
                        <div class="art-card-desc">{body_p}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:2rem;'></div>", unsafe_allow_html=True)
    st.markdown("## Curated Heritage Motif Exhibition")
    st.caption("Traditional patterns, hand-painted miniatures, and architectural ornaments celebrating artisan mastery.")

    ex_cols = st.columns(4, gap="large")
    exhibit = [
        (a_turq, "Turquoise Illumination", "Gold-leaf floral radial motif"),
        (a_medallion, "Calligraphic Medallion", "Balanced archival symmetry"),
        (a_arch, "Mihrab Arch Study", "Cobalt, gold & botanical filigree"),
        (a_mandala, "Woven Linen Mandala", "Earthy inkwork on raw flax"),
    ]
    for c_ex, (uri_ex, t_ex, d_ex) in zip(ex_cols, exhibit):
        with c_ex:
            st.markdown(
                f"""
                <div class="art-card atelier-fade">
                    <img src="{uri_ex}" class="art-card-visual" style="height:220px; object-fit:cover;" alt="{t_ex}" />
                    <div class="art-card-body">
                        <div class="art-card-title" style="font-size:1.25rem;">{t_ex}</div>
                        <div class="art-card-desc">{d_ex}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

# ==============================================================================
# 5. ⚙ SYSTEM STATUS PAGE (All Technical, Diagnostic & Configuration Info)
# ==============================================================================
elif active_page == "⚙ System Status":
    st.markdown('<div class="atelier-fade">', unsafe_allow_html=True)
    st.subheader("System Status")

    fb_status = "✅ Connected" if firebase is not None else "⚠ Firebase Not Configured"
    cd_status = (
        f"✅ Connected ({cloudinary_svc.cloud_name})"
        if cloudinary_svc is not None
        else "⚠ Cloudinary Not Configured"
    )
    env_status = "✅ Cloud Production Mode" if cloud_ready else "🟡 Demo Mode Active"

    col_s1, col_s2 = st.columns(2, gap="large")
    with col_s1:
        st.markdown(
            f"""
            <div class="status-card">
                <div class="status-card-title">Backend Services</div>
                <div class="status-row"><span>Application Runtime</span><span>✅ Application Running</span></div>
                <div class="status-row"><span>Firebase Firestore</span><span>{fb_status}</span></div>
                <div class="status-row"><span>Cloudinary Media</span><span>{cd_status}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_s2:
        local_count = len(local_store.get_products())
        storage_mode = "Cloud (Cloudinary + Firestore)" if cloud_ready else f"Local Store ({local_count} item(s))"
        st.markdown(
            f"""
            <div class="status-card">
                <div class="status-card-title">Environment &amp; Storage Status</div>
                <div class="status-row"><span>Environment</span><span>{env_status}</span></div>
                <div class="status-row"><span>Storage Status</span><span>✅ {storage_mode}</span></div>
                <div class="status-row"><span>OpenCV Engine</span><span>✅ v{cv2.__version__}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("Diagnostics • Expandable Logs", expanded=False):
        for entry in backend["logs"]:
            st.code(entry, language="text")
        if backend["fb_error"]:
            st.warning(f"Firebase Diagnostic: {backend['fb_error']}")
        if backend["cd_error"]:
            st.warning(f"Cloudinary Diagnostic: {backend['cd_error']}")

    with st.expander("Configuration • Expandable Details", expanded=False):
        project_root = Path(__file__).resolve().parent
        secrets_exists = (project_root / ".streamlit" / "secrets.toml").exists()
        sa_exists = (
            (project_root / "serviceAccountKey.json").exists()
            or (project_root / ".streamlit" / "serviceAccountKey.json").exists()
        )
        st.write(f"**`.streamlit/secrets.toml` present:** {'✅ Yes' if secrets_exists else '❌ No'}")
        st.write(f"**`serviceAccountKey.json` present:** {'✅ Yes' if sa_exists else '❌ No'}")
        st.write(f"**`CLOUDINARY_URL` env set:** {'✅ Yes' if bool(os.environ.get('CLOUDINARY_URL')) else '❌ No'}")
        st.write(f"**Local catalogue directory:** `{local_store.base_dir}`")

    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)
    st.subheader("System Controls, Deployment & Loader")

    ctrl_col1, ctrl_col2 = st.columns([1.4, 1], gap="large")
    with ctrl_col1:
        st.markdown(
            """
            <div class="status-card">
                <div class="status-card-title">Workspace Actions (Toolbar Controls)</div>
                <p style="font-size:0.86rem; color:#6B645C; margin-bottom:0.5rem;">
                    Refresh the application, clear cached images/connections, reset active studio state, or deploy to Streamlit Community Cloud.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        act_c1, act_c2, act_c3 = st.columns(3, gap="small")
        with act_c1:
            if st.button("🔄 Rerun App", key="sys_rerun_btn", width="stretch"):
                st.rerun()
        with act_c2:
            if st.button("🧹 Clear Cache", key="sys_clear_cache_btn", width="stretch"):
                st.cache_data.clear()
                st.cache_resource.clear()
                st.success("All application caches cleared.")
        with act_c3:
            if st.button("⏹ Stop / Reset", key="sys_reset_btn", width="stretch"):
                for k in list(st.session_state.keys()):
                    if k != "active_page":
                        del st.session_state[k]
                st.success("Active session buffers reset.")

        dep_c1, dep_c2 = st.columns(2, gap="small")
        with dep_c1:
            st.link_button("🚀 Deploy on Streamlit Cloud ↗", "https://share.streamlit.io/", width="stretch")
        with dep_c2:
            st.link_button("📦 GitHub Repository ↗", "https://github.com/bhatfaizan471-png/AI-Smart-Catalogue", width="stretch")

        with st.expander("Settings & Theme Information", expanded=False):
            st.write("**Theme:** QALBI Light (`#EFE9E1` Linen • `#A15E42` Terracotta)")
            st.write("**Layout:** Wide Responsive Mode (`layout='wide'`)")
            st.write("**Tip:** Use `Ctrl + P` in your browser to print or save a PDF snapshot of any catalogue view.")

    with ctrl_col2:
        st.markdown(
            f"""
            <div class="status-card" style="text-align:center; display:flex; flex-direction:column; align-items:center; justify-content:center; min-height:230px;">
                <div class="status-card-title">Active Task &amp; Refresh Loader</div>
                <img src="{POTTER_WHEEL_DATA_URI}" style="width:76px; height:76px; margin:0.5rem 0;" alt="Potter's Wheel Loader" />
                <div style="font-size:0.84rem; color:#6B645C; max-width:260px;">
                    A spinning potter's wheel crafting clay replaces the default running indicator whenever the app loads, refreshes, or runs tasks.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

_page_stage_stack.close()

if active_page != "Studio":
    live_preview_dock(None, None, visible=False)

# ---------------- Minimal Luxury Footer (Zero Technical Details) ----------------

st.markdown(
    """
    <div class="atelier-footer">
        <div>
            <strong>About QALBI</strong>
            Curated craft presentation for independent artisans and studios.
        </div>
        <div>
            <strong>Contact</strong>
            bhatfaizan471@gmail.com, 9622528290<br/>NCET • BANGALURU
        </div>
        <div>
            <strong>Social Links</strong>
            Instagram • <a href="https://www.instagram.com/qalbi_art_gallery/" target="_blank" style="color:inherit; text-decoration:none;">@qalbi_art_gallery</a>
        </div>
        <div>
            <strong>Copyright</strong>
            © 2026 QALBI.<br/>All rights reserved.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)
