import base64
from io import BytesIO
from PIL import Image
import streamlit.components.v1 as components


def _pil_to_data_uri(img: Image.Image, max_width: int = 900) -> str:
    copy = img.copy()
    if copy.width > max_width:
        ratio = max_width / float(copy.width)
        copy = copy.resize((max_width, max(1, int(copy.height * ratio))), Image.Resampling.LANCZOS)
    buf = BytesIO()
    copy.convert("RGBA").save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def before_after_slider(
    before_img: Image.Image,
    after_img: Image.Image,
    before_label: str = "Original",
    after_label: str = "Enhanced",
    height: int = 440,
) -> None:
    """Render an interactive drag-handle Before/After image comparison slider."""
    before_uri = _pil_to_data_uri(before_img)
    after_uri = _pil_to_data_uri(after_img)

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
          background: transparent;
          font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
          display: flex;
          justify-content: center;
        }}
        .ba-container {{
          position: relative;
          width: 100%;
          height: {height - 16}px;
          border-radius: 26px;
          overflow: hidden;
          box-shadow: 0 18px 42px rgba(44, 42, 40, 0.14);
          background: #EBE5DE;
          user-select: none;
          touch-action: none;
          cursor: ew-resize;
        }}
        .ba-img {{
          position: absolute;
          inset: 0;
          width: 100%;
          height: 100%;
          object-fit: contain;
          background: #EAE3DB;
        }}
        .ba-after-wrap {{
          position: absolute;
          inset: 0;
          width: 100%;
          height: 100%;
          clip-path: inset(0 0 0 50%);
        }}
        .ba-divider {{
          position: absolute;
          top: 0;
          bottom: 0;
          left: 50%;
          width: 2px;
          background: rgba(255, 255, 255, 0.92);
          box-shadow: 0 0 12px rgba(44, 42, 40, 0.35);
          transform: translateX(-50%);
          pointer-events: none;
        }}
        .ba-handle {{
          position: absolute;
          top: 50%;
          left: 50%;
          transform: translate(-50%, -50%);
          width: 44px;
          height: 44px;
          border-radius: 999px;
          background: rgba(44, 42, 40, 0.88);
          backdrop-filter: blur(8px);
          color: #F5F1EC;
          border: 2px solid rgba(255, 255, 255, 0.85);
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 14px;
          letter-spacing: 2px;
          box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25);
          pointer-events: none;
        }}
        .ba-badge {{
          position: absolute;
          top: 16px;
          padding: 6px 14px;
          border-radius: 999px;
          font-size: 11px;
          font-weight: 500;
          letter-spacing: 0.08em;
          text-transform: uppercase;
          background: rgba(44, 42, 40, 0.72);
          backdrop-filter: blur(8px);
          color: #F5F1EC;
          pointer-events: none;
        }}
        .ba-badge-left {{ left: 16px; }}
        .ba-badge-right {{ right: 16px; background: rgba(139, 109, 92, 0.88); }}
        @media (max-width: 640px) {{
          .ba-container {{ height: 300px; border-radius: 18px; }}
        }}
      </style>
    </head>
    <body>
      <div class="ba-container" id="baBox">
        <img src="{before_uri}" class="ba-img" alt="{before_label}" draggable="false" />
        <div class="ba-after-wrap" id="baAfter">
          <img src="{after_uri}" class="ba-img" alt="{after_label}" draggable="false" />
        </div>
        <div class="ba-divider" id="baDivider"></div>
        <div class="ba-handle" id="baHandle">◀ ▶</div>
        <span class="ba-badge ba-badge-left">{before_label}</span>
        <span class="ba-badge ba-badge-right">{after_label}</span>
      </div>
      <script>
        const box = document.getElementById('baBox');
        const afterWrap = document.getElementById('baAfter');
        const divider = document.getElementById('baDivider');
        const handle = document.getElementById('baHandle');
        let dragging = false;

        function setPos(clientX) {{
          const rect = box.getBoundingClientRect();
          const pct = Math.max(0, Math.min(100, ((clientX - rect.left) / rect.width) * 100));
          afterWrap.style.clipPath = `inset(0 0 0 ${{pct}}%)`;
          divider.style.left = `${{pct}}%`;
          handle.style.left = `${{pct}}%`;
        }}

        box.addEventListener('pointerdown', (e) => {{
          dragging = true;
          box.setPointerCapture(e.pointerId);
          setPos(e.clientX);
        }});
        box.addEventListener('pointermove', (e) => {{
          if (dragging) setPos(e.clientX);
        }});
        box.addEventListener('pointerup', () => {{ dragging = false; }});
        box.addEventListener('pointercancel', () => {{ dragging = false; }});
      </script>
    </body>
    </html>
    """
    components.html(html, height=height)
