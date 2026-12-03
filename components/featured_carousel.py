import base64
from io import BytesIO
import json
import os
from typing import Any
from PIL import Image
import streamlit as st
import streamlit.components.v1 as components


@st.cache_data(show_spinner=False)
def _encode_local_image(path_str: str, max_width: int = 440) -> str:
    """Resize and encode a local product image as a lightweight JPEG data URI."""
    try:
        with Image.open(path_str) as img:
            rgb = img.convert("RGB")
            if rgb.width > max_width:
                ratio = max_width / float(rgb.width)
                rgb = rgb.resize((max_width, max(1, int(rgb.height * ratio))), Image.Resampling.LANCZOS)
            buf = BytesIO()
            rgb.save(buf, format="JPEG", quality=82, optimize=True)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception:
        return ""


def _resolve_card_image(product: dict[str, Any]) -> str:
    raw_url = str(product.get("image_url", "") or "").strip()
    if raw_url.startswith(("http://", "https://", "data:image/")):
        return raw_url
    if raw_url and os.path.isfile(raw_url):
        return _encode_local_image(raw_url)
    return ""


def _format_price(price_val: Any) -> str:
    try:
        val = float(price_val or 0)
        if val.is_integer():
            return f"₹{int(val):,}"
        return f"₹{val:,.2f}"
    except (TypeError, ValueError):
        return "₹0"


def featured_products_carousel(
    products: list[dict[str, Any]],
    interval_ms: int = 1000,
    height: int = 635,
) -> None:
    """Render an interactive, auto-advancing 5-card spotlight carousel of catalogue products."""
    badges_cycle = ["BEST SELLER", "TRENDING", "POPULAR", "NEW", "ARTISAN PICK"]
    ratings_cycle = ["4.9 (120)", "4.8 (94)", "4.9 (78)", "4.7 (65)", "4.8 (112)"]

    items_payload = []
    for idx, p in enumerate(products):
        img_src = _resolve_card_image(p)
        if not img_src:
            continue
        title = str(p.get("product_name") or "Artisan Piece").strip()
        desc = str(p.get("description") or "Handcrafted piece from our verified regional artisans.").strip()
        category = str(p.get("category") or "Craft").strip()
        artisan = str(p.get("artisan_name") or "Master Artisan").strip()
        price_str = _format_price(p.get("price", 0))
        badge = badges_cycle[idx % len(badges_cycle)]
        rating = ratings_cycle[idx % len(ratings_cycle)]

        items_payload.append({
            "id": str(p.get("id") or f"item-{idx}"),
            "title": title,
            "desc": desc,
            "category": category,
            "artisan": artisan,
            "price": price_str,
            "badge": badge,
            "rating": rating,
            "image": img_src,
        })

    if not items_payload:
        st.info("No catalogue products with images are available to feature yet.")
        return

    items_json = json.dumps(items_payload).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: transparent;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    color: #2C2621;
    overflow: hidden;
    user-select: none;
  }}

  .fc-section {{
    position: relative;
    width: 100%;
    padding: 18px 12px 14px 12px;
    border-radius: 26px;
    border: 1px solid rgba(212, 138, 69, 0.24);
    background:
      radial-gradient(circle at 12% 20%, rgba(168, 212, 240, 0.28), transparent 46%),
      radial-gradient(circle at 88% 80%, rgba(235, 189, 206, 0.26), transparent 46%),
      linear-gradient(180deg, rgba(251, 248, 245, 0.90) 0%, rgba(244, 237, 234, 0.86) 100%);
    backdrop-filter: blur(10px);
  }}

  .fc-header {{
    text-align: center;
    margin-bottom: 14px;
  }}
  .fc-eyebrow {{
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: #7D746D;
    margin-bottom: 4px;
  }}
  .fc-title {{
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 40px;
    font-weight: 700;
    line-height: 1.08;
    color: #241F1B;
    letter-spacing: -0.01em;
  }}
  .fc-subtitle {{
    font-size: 13.5px;
    color: #6B645C;
    margin-top: 6px;
  }}

  .fc-stage-wrap {{
    position: relative;
    width: 100%;
    height: 438px;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
  }}

  .fc-stage {{
    position: relative;
    width: 100%;
    max-width: 1140px;
    height: 100%;
  }}

  .fc-card {{
    position: absolute;
    top: 50%;
    left: 50%;
    width: 248px;
    height: 374px;
    background: #FBF8F3;
    border: 1px solid rgba(182, 168, 152, 0.36);
    border-radius: 20px;
    padding: 13px 14px 14px 14px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 12px 28px rgba(44, 38, 33, 0.08);
    transition:
      transform 0.55s cubic-bezier(0.22, 1, 0.36, 1),
      opacity 0.5s ease,
      box-shadow 0.5s ease,
      filter 0.5s ease;
    cursor: pointer;
    will-change: transform, opacity;
  }}

  /* Slot positions */
  .fc-card[data-pos="0"] {{
    transform: translate(-50%, -50%) scale(1.06);
    z-index: 30;
    opacity: 1;
    box-shadow: 0 24px 48px rgba(44, 36, 29, 0.15);
    border-color: rgba(161, 134, 107, 0.45);
    cursor: pointer;
  }}
  .fc-card[data-pos="-1"] {{
    transform: translate(calc(-50% - 245px), -50%) scale(0.90);
    z-index: 20;
    opacity: 0.96;
  }}
  .fc-card[data-pos="1"] {{
    transform: translate(calc(-50% + 245px), -50%) scale(0.90);
    z-index: 20;
    opacity: 0.96;
  }}
  .fc-card[data-pos="-2"] {{
    transform: translate(calc(-50% - 455px), -50%) scale(0.79);
    z-index: 10;
    opacity: 0.84;
  }}
  .fc-card[data-pos="2"] {{
    transform: translate(calc(-50% + 455px), -50%) scale(0.79);
    z-index: 10;
    opacity: 0.84;
  }}

  /* Attractive Pop-Out Hover State */
  .fc-card[data-pos="0"]:hover {{
    transform: translate(-50%, calc(-50% - 10px)) scale(1.115);
    z-index: 42;
    box-shadow: 0 30px 62px rgba(44, 34, 24, 0.23), 0 0 0 1.5px rgba(161, 94, 66, 0.45);
    border-color: rgba(161, 94, 66, 0.55);
  }}
  .fc-card[data-pos="-1"]:hover {{
    transform: translate(calc(-50% - 245px), calc(-50% - 8px)) scale(0.96);
    z-index: 40;
    opacity: 1;
    box-shadow: 0 24px 48px rgba(44, 34, 24, 0.20), 0 0 0 1px rgba(161, 94, 66, 0.35);
  }}
  .fc-card[data-pos="1"]:hover {{
    transform: translate(calc(-50% + 245px), calc(-50% - 8px)) scale(0.96);
    z-index: 40;
    opacity: 1;
    box-shadow: 0 24px 48px rgba(44, 34, 24, 0.20), 0 0 0 1px rgba(161, 94, 66, 0.35);
  }}
  .fc-card[data-pos="-2"]:hover {{
    transform: translate(calc(-50% - 455px), calc(-50% - 6px)) scale(0.85);
    z-index: 38;
    opacity: 1;
    box-shadow: 0 20px 42px rgba(44, 34, 24, 0.18), 0 0 0 1px rgba(161, 94, 66, 0.30);
  }}
  .fc-card[data-pos="2"]:hover {{
    transform: translate(calc(-50% + 455px), calc(-50% - 6px)) scale(0.85);
    z-index: 38;
    opacity: 1;
    box-shadow: 0 20px 42px rgba(44, 34, 24, 0.18), 0 0 0 1px rgba(161, 94, 66, 0.30);
  }}
  .fc-card[data-pos="hidden-left"] {{
    transform: translate(calc(-50% - 640px), -50%) scale(0.68);
    z-index: 1;
    opacity: 0;
    pointer-events: none;
  }}
  .fc-card[data-pos="hidden-right"] {{
    transform: translate(calc(-50% + 640px), -50%) scale(0.68);
    z-index: 1;
    opacity: 0;
    pointer-events: none;
  }}

  .fc-card-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
  }}
  .fc-badge {{
    background: #EFE3D2;
    color: #715B45;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 4px 10px;
    border-radius: 999px;
  }}
  .fc-heart {{
    width: 28px;
    height: 28px;
    border-radius: 999px;
    border: none;
    background: rgba(239, 231, 220, 0.55);
    color: #5D544C;
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    font-size: 15px;
    transition: transform 0.2s ease, color 0.2s ease, background 0.2s ease;
  }}
  .fc-heart:hover {{
    transform: scale(1.12);
    background: #EFE3D2;
  }}
  .fc-heart.liked {{
    color: #B44B3A;
    background: #F7E4DF;
  }}

  .fc-img-box {{
    width: 100%;
    height: 162px;
    border-radius: 14px;
    background: #F1EAE1;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 8px;
    cursor: pointer;
    transition: transform 0.35s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.35s ease;
  }}
  .fc-img-box img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1);
  }}
  .fc-card:hover .fc-img-box {{
    transform: translateY(-3px) scale(1.03);
    box-shadow: 0 12px 24px rgba(44, 34, 24, 0.16);
  }}
  .fc-card:hover .fc-img-box img {{
    transform: scale(1.08);
  }}
  .fc-card-title, .fc-card-desc, .fc-card-meta, .fc-card-footer {{
    transition: transform 0.32s cubic-bezier(0.22, 1, 0.36, 1), color 0.25s ease;
  }}
  .fc-card:hover .fc-card-title {{
    transform: translateY(-2px);
    color: #16120E;
  }}
  .fc-card:hover .fc-card-desc,
  .fc-card:hover .fc-card-meta {{
    transform: translateY(-1.5px);
  }}
  .fc-card:hover .fc-card-footer {{
    transform: translateY(-2px);
  }}
  .fc-card:hover .fc-cta-main {{
    background: #9B7F5F;
    box-shadow: 0 8px 18px rgba(139, 109, 92, 0.35);
  }}

  .fc-mini-dots {{
    display: flex;
    justify-content: center;
    gap: 5px;
    margin-bottom: 7px;
  }}
  .fc-mini-dot {{
    width: 5px;
    height: 5px;
    border-radius: 999px;
    background: #D6CBBF;
  }}
  .fc-mini-dot.active {{
    background: #9E2E24;
    width: 10px;
  }}

  .fc-card-title {{
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 19px;
    font-weight: 700;
    color: #221E1B;
    line-height: 1.15;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-bottom: 3px;
  }}
  .fc-card-desc {{
    font-size: 11.5px;
    line-height: 1.38;
    color: #6B645C;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    min-height: 31px;
    margin-bottom: 5px;
  }}
  .fc-card-meta {{
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 11px;
    color: #7D746D;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-bottom: 8px;
  }}
  .fc-star {{
    color: #D19C3E;
    font-size: 12px;
  }}

  .fc-card-footer {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }}
  .fc-price {{
    font-size: 17px;
    font-weight: 700;
    color: #1F1B18;
    letter-spacing: -0.01em;
  }}

  .fc-cta-main {{
    display: none;
    align-items: center;
    gap: 6px;
    background: #2A364B;
    color: #FAF6F3;
    border: 1px solid rgba(212, 138, 69, 0.35);
    border-radius: 9px;
    padding: 7px 13px;
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
    box-shadow: 0 4px 12px rgba(36, 48, 68, 0.22);
    transition: background 0.2s ease, transform 0.15s ease;
  }}
  .fc-cta-main:hover {{
    background: #C47144;
    transform: translateY(-1px);
  }}

  .fc-cta-icon {{
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    border-radius: 9px;
    border: none;
    background: #EFE6DA;
    color: #7C634B;
    cursor: pointer;
    transition: background 0.2s ease, transform 0.15s ease;
  }}
  .fc-cta-icon:hover {{
    background: #E2D4C3;
    transform: scale(1.06);
  }}

  .fc-card[data-pos="0"] .fc-cta-main {{ display: inline-flex; }}
  .fc-card[data-pos="0"] .fc-cta-icon {{ display: none; }}

  /* Navigation Arrows */
  .fc-arrow {{
    position: absolute;
    top: 50%;
    transform: translateY(-50%);
    width: 40px;
    height: 40px;
    border-radius: 999px;
    border: 1px solid rgba(182, 168, 152, 0.45);
    background: rgba(255, 252, 248, 0.94);
    color: #4A423B;
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    z-index: 45;
    box-shadow: 0 8px 20px rgba(44, 38, 33, 0.12);
    transition: transform 0.2s ease, background 0.2s ease;
  }}
  .fc-arrow:hover {{
    background: #FFFFFF;
    transform: translateY(-50%) scale(1.08);
  }}
  .fc-arrow-prev {{ left: 10px; }}
  .fc-arrow-next {{ right: 10px; }}

  /* Bottom Controls & Dots */
  .fc-controls {{
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 14px;
    margin-top: 8px;
  }}
  .fc-dots {{
    display: flex;
    align-items: center;
    justify-content: center;
    flex-wrap: wrap;
    max-width: 92%;
    gap: 7px;
  }}
  .fc-dot {{
    width: 9px;
    height: 9px;
    border-radius: 999px;
    border: 1.5px solid #B6A695;
    background: transparent;
    cursor: pointer;
    padding: 0;
    transition: all 0.25s ease;
  }}
  .fc-dot.active {{
    background: #C47144;
    border-color: #C47144;
    transform: scale(1.18);
  }}

  /* Quick View Lightbox */
  .fc-modal {{
    position: fixed;
    inset: 0;
    background: rgba(36, 31, 27, 0.56);
    backdrop-filter: blur(5px);
    display: none;
    align-items: center;
    justify-content: center;
    z-index: 100;
    padding: 18px;
  }}
  .fc-modal.open {{
    display: flex;
  }}
  .fc-modal-card {{
    background: #FBF8F3;
    border-radius: 22px;
    max-width: 680px;
    width: 100%;
    display: grid;
    grid-template-columns: 1fr 1.1fr;
    gap: 20px;
    padding: 20px;
    box-shadow: 0 28px 60px rgba(24, 20, 17, 0.3);
    position: relative;
    border: 1px solid rgba(182, 168, 152, 0.4);
  }}
  .fc-modal-img {{
    width: 100%;
    height: 290px;
    object-fit: cover;
    border-radius: 16px;
    background: #EFE7DC;
  }}
  .fc-modal-body {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .fc-modal-close {{
    position: absolute;
    top: 12px;
    right: 12px;
    width: 30px;
    height: 30px;
    border-radius: 999px;
    border: none;
    background: #EFE7DC;
    color: #3C3732;
    font-size: 16px;
    cursor: pointer;
  }}
  .fc-modal-close:hover {{ background: #E3D7C8; }}
  .fc-modal-cat {{
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    color: #8B6D5C;
    font-weight: 600;
    margin-bottom: 6px;
  }}
  .fc-modal-title {{
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 28px;
    font-weight: 700;
    line-height: 1.15;
    color: #221E1B;
    margin-bottom: 8px;
  }}
  .fc-modal-artisan {{
    font-size: 12.5px;
    color: #7D746D;
    margin-bottom: 10px;
  }}
  .fc-modal-desc {{
    font-size: 13px;
    line-height: 1.55;
    color: #544D46;
    margin-bottom: 14px;
  }}
  .fc-modal-footer {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 10px;
    border-top: 1px solid rgba(182, 168, 152, 0.35);
  }}
  .fc-modal-price {{
    font-size: 22px;
    font-weight: 700;
    color: #221E1B;
  }}

  @media (max-width: 1149px) and (min-width: 901px) {{
    .fc-card {{ width: 214px; height: 356px; }}
    .fc-img-box {{ height: 146px; }}
    .fc-card[data-pos="-1"] {{ transform: translate(calc(-50% - 205px), -50%) scale(0.90); }}
    .fc-card[data-pos="1"] {{ transform: translate(calc(-50% + 205px), -50%) scale(0.90); }}
    .fc-card[data-pos="-2"] {{ transform: translate(calc(-50% - 378px), -50%) scale(0.78); }}
    .fc-card[data-pos="2"] {{ transform: translate(calc(-50% + 378px), -50%) scale(0.78); }}
    .fc-card[data-pos="-1"]:hover {{ transform: translate(calc(-50% - 205px), calc(-50% - 8px)) scale(0.96); }}
    .fc-card[data-pos="1"]:hover {{ transform: translate(calc(-50% + 205px), calc(-50% - 8px)) scale(0.96); }}
    .fc-card[data-pos="-2"]:hover {{ transform: translate(calc(-50% - 378px), calc(-50% - 6px)) scale(0.84); }}
    .fc-card[data-pos="2"]:hover {{ transform: translate(calc(-50% + 378px), calc(-50% - 6px)) scale(0.84); }}
  }}
  @media (max-width: 900px) {{
    .fc-card[data-pos="-2"], .fc-card[data-pos="2"] {{ opacity: 0; pointer-events: none; }}
    .fc-card[data-pos="-1"] {{ transform: translate(calc(-50% - 205px), -50%) scale(0.86); }}
    .fc-card[data-pos="1"] {{ transform: translate(calc(-50% + 205px), -50%) scale(0.86); }}
  }}
  @media (max-width: 640px) {{
    .fc-title {{ font-size: 30px; }}
    .fc-subtitle {{ font-size: 12.5px; padding: 0 8px; }}
    .fc-stage-wrap {{ height: 410px; }}
    .fc-card {{ width: min(76vw, 248px); height: 356px; }}
    .fc-img-box {{ height: 148px; }}
    .fc-card[data-pos="-1"], .fc-card[data-pos="1"],
    .fc-card[data-pos="-2"], .fc-card[data-pos="2"] {{
      opacity: 0;
      pointer-events: none;
    }}
    .fc-card[data-pos="0"] {{ transform: translate(-50%, -50%) scale(1.0); }}
    .fc-card[data-pos="0"]:hover {{ transform: translate(-50%, calc(-50% - 6px)) scale(1.03); }}
    .fc-arrow {{ width: 34px; height: 34px; }}
    .fc-arrow-prev {{ left: 4px; }}
    .fc-arrow-next {{ right: 4px; }}
    .fc-modal-card {{ grid-template-columns: 1fr; }}
    .fc-modal-img {{ height: 200px; }}
  }}
</style>
</head>
<body>
  <div class="fc-section" id="fcSection">
    <div class="fc-header">
      <div class="fc-eyebrow">Our Collection</div>
      <div class="fc-title">Featured Products</div>
      <div class="fc-subtitle">Explore our most popular handcrafted pieces from the artisan catalogue</div>
    </div>

    <div class="fc-stage-wrap">
      <button class="fc-arrow fc-arrow-prev" id="prevBtn" aria-label="Previous product">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"></polyline></svg>
      </button>

      <div class="fc-stage" id="fcStage"></div>

      <button class="fc-arrow fc-arrow-next" id="nextBtn" aria-label="Next product">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg>
      </button>
    </div>

    <div class="fc-controls">
      <div class="fc-dots" id="fcDots"></div>
    </div>
  </div>

  <div class="fc-modal" id="fcModal">
    <div class="fc-modal-card" id="fcModalCard">
      <button class="fc-modal-close" id="modalClose" aria-label="Close">✕</button>
      <img class="fc-modal-img" id="modalImg" src="" alt="" />
      <div class="fc-modal-body">
        <div>
          <div class="fc-modal-cat" id="modalCat"></div>
          <div class="fc-modal-title" id="modalTitle"></div>
          <div class="fc-modal-artisan" id="modalArtisan"></div>
          <div class="fc-modal-desc" id="modalDesc"></div>
        </div>
        <div class="fc-modal-footer">
          <div class="fc-modal-price" id="modalPrice"></div>
          <button class="fc-cta-main" style="display:inline-flex;" id="modalDone">Back to Slideshow</button>
        </div>
      </div>
    </div>
  </div>

  <script>
    const ITEMS = {items_json};
    const INTERVAL_MS = {int(interval_ms)};
    let activeIdx = 0;
    let isPlaying = true;
    let isHovered = false;
    let isModalOpen = false;
    let timerId = null;
    const likedSet = new Set();

    const stage = document.getElementById('fcStage');
    const dotsWrap = document.getElementById('fcDots');
    const section = document.getElementById('fcSection');

    const modal = document.getElementById('fcModal');
    const modalImg = document.getElementById('modalImg');
    const modalCat = document.getElementById('modalCat');
    const modalTitle = document.getElementById('modalTitle');
    const modalArtisan = document.getElementById('modalArtisan');
    const modalDesc = document.getElementById('modalDesc');
    const modalPrice = document.getElementById('modalPrice');

    function escapeHtml(str) {{
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }}

    function buildCards() {{
      stage.innerHTML = '';
      dotsWrap.innerHTML = '';

      ITEMS.forEach((item, idx) => {{
        const card = document.createElement('div');
        card.className = 'fc-card';
        card.dataset.index = idx;
        card.innerHTML = `
          <div>
            <div class="fc-card-top">
              <span class="fc-badge">${{escapeHtml(item.badge)}}</span>
              <button class="fc-heart" data-like="${{idx}}" title="Save piece">♡</button>
            </div>
            <div class="fc-img-box" data-open="${{idx}}">
              <img src="${{escapeHtml(item.image)}}" alt="${{escapeHtml(item.title)}}" draggable="false" />
            </div>
            <div class="fc-mini-dots">
              <span class="fc-mini-dot active"></span>
              <span class="fc-mini-dot"></span>
              <span class="fc-mini-dot"></span>
            </div>
            <div class="fc-card-title" title="${{escapeHtml(item.title)}}">${{escapeHtml(item.title)}}</div>
            <div class="fc-card-desc">${{escapeHtml(item.desc)}}</div>
            <div class="fc-card-meta">
              <span class="fc-star">★</span>
              <span>${{escapeHtml(item.rating)}} • ${{escapeHtml(item.category)}}</span>
            </div>
          </div>
          <div class="fc-card-footer">
            <span class="fc-price">${{escapeHtml(item.price)}}</span>
            <button class="fc-cta-main" data-open="${{idx}}" type="button">
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"></path><line x1="3" y1="6" x2="21" y2="6"></line><path d="M16 10a4 4 0 0 1-8 0"></path></svg>
              View Piece
            </button>
            <button class="fc-cta-icon" data-focus="${{idx}}" type="button" title="Preview piece">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"></path><line x1="3" y1="6" x2="21" y2="6"></line><path d="M16 10a4 4 0 0 1-8 0"></path></svg>
            </button>
          </div>
        `;

        card.addEventListener('click', (e) => {{
          const likeBtn = e.target.closest('[data-like]');
          if (likeBtn) {{
            e.stopPropagation();
            const i = Number(likeBtn.dataset.like);
            if (likedSet.has(i)) {{
              likedSet.delete(i);
              likeBtn.classList.remove('liked');
              likeBtn.textContent = '♡';
            }} else {{
              likedSet.add(i);
              likeBtn.classList.add('liked');
              likeBtn.textContent = '♥';
            }}
            return;
          }}

          const openBtn = e.target.closest('[data-open]');
          if (openBtn && idx === activeIdx) {{
            e.stopPropagation();
            openModal(idx);
            return;
          }}

          if (idx !== activeIdx) {{
            goTo(idx, true);
          }}
        }});

        stage.appendChild(card);

        const dot = document.createElement('button');
        dot.className = 'fc-dot';
        dot.setAttribute('aria-label', `Go to slide ${{idx + 1}}`);
        dot.addEventListener('click', () => goTo(idx, true));
        dotsWrap.appendChild(dot);
      }});
    }}

    function updatePositions() {{
      const n = ITEMS.length;
      const cards = stage.querySelectorAll('.fc-card');
      const dots = dotsWrap.querySelectorAll('.fc-dot');

      cards.forEach((card, idx) => {{
        let diff = idx - activeIdx;
        if (n >= 3) {{
          if (diff > n / 2) diff -= n;
          if (diff < -n / 2) diff += n;
        }}
        if (diff === 0) card.dataset.pos = '0';
        else if (diff === -1) card.dataset.pos = '-1';
        else if (diff === 1) card.dataset.pos = '1';
        else if (diff === -2) card.dataset.pos = '-2';
        else if (diff === 2) card.dataset.pos = '2';
        else if (diff < -2) card.dataset.pos = 'hidden-left';
        else card.dataset.pos = 'hidden-right';
      }});

      dots.forEach((d, idx) => {{
        d.classList.toggle('active', idx === activeIdx);
      }});
    }}

    function goTo(index, resetTimer = false) {{
      const n = ITEMS.length;
      activeIdx = ((index % n) + n) % n;
      updatePositions();
      if (resetTimer) restartTimer();
    }}

    function openModal(idx) {{
      const item = ITEMS[idx];
      modalImg.src = item.image;
      modalImg.alt = item.title;
      modalCat.textContent = item.category;
      modalTitle.textContent = item.title;
      modalArtisan.textContent = `Crafted by ${{item.artisan}}`;
      modalDesc.textContent = item.desc;
      modalPrice.textContent = item.price;
      isModalOpen = true;
      modal.classList.add('open');
    }}

    function closeModal() {{
      isModalOpen = false;
      modal.classList.remove('open');
    }}

    function startTimer() {{
      if (timerId) clearInterval(timerId);
      timerId = setInterval(() => {{
        if (isPlaying && !isHovered && !isModalOpen) {{
          goTo(activeIdx + 1, false);
        }}
      }}, INTERVAL_MS);
    }}

    function restartTimer() {{
      startTimer();
    }}

    document.getElementById('prevBtn').addEventListener('click', () => goTo(activeIdx - 1, true));
    document.getElementById('nextBtn').addEventListener('click', () => goTo(activeIdx + 1, true));

    // Pause ONLY while cursor is on an interactive card, arrow, or pagination dot; resume immediately when off
    section.addEventListener('pointerover', (e) => {{
      if (e.target.closest('.fc-card, .fc-arrow, .fc-dot')) {{
        isHovered = true;
      }} else {{
        isHovered = false;
      }}
    }});
    section.addEventListener('mouseleave', () => {{ isHovered = false; }});
    document.addEventListener('mouseleave', () => {{ isHovered = false; }});

    document.getElementById('modalClose').addEventListener('click', closeModal);
    document.getElementById('modalDone').addEventListener('click', closeModal);
    modal.addEventListener('click', (e) => {{
      if (e.target === modal) closeModal();
    }});

    // Mobile touch swipe support
    let touchStartX = null;
    stage.addEventListener('touchstart', (e) => {{
      touchStartX = e.changedTouches[0].clientX;
      isHovered = true;
    }}, {{ passive: true }});
    stage.addEventListener('touchend', (e) => {{
      if (touchStartX !== null) {{
        const dx = e.changedTouches[0].clientX - touchStartX;
        if (Math.abs(dx) > 36) {{
          goTo(dx < 0 ? activeIdx + 1 : activeIdx - 1, true);
        }}
        touchStartX = null;
      }}
      isHovered = false;
    }}, {{ passive: true }});

    buildCards();
    updatePositions();
    startTimer();
  </script>
</body>
</html>"""

    components.html(html, height=height, scrolling=False)
