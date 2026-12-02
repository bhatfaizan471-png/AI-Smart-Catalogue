import base64
from io import BytesIO
import json
from PIL import Image
import streamlit.components.v1 as components


def _pil_to_data_uri(img: Image.Image, max_width: int = 800) -> str:
    copy = img.copy()
    if copy.width > max_width:
        ratio = max_width / float(copy.width)
        copy = copy.resize((max_width, max(1, int(copy.height * ratio))), Image.Resampling.LANCZOS)
    buf = BytesIO()
    copy.convert("RGBA").save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def live_preview_dock(
    before_img: Image.Image | None,
    after_img: Image.Image | None,
    preset_name: str = "Custom",
    active_filter_label: str = "Studio Enhancement",
    visible: bool = True,
) -> None:
    """Mount or update a floating, draggable, resizable Live Preview Window."""
    if not visible or before_img is None or after_img is None:
        components.html(
            """
            <script>
              const existing = window.parent.document.getElementById('atelier-live-dock');
              if (existing) existing.remove();
              const fab = window.parent.document.getElementById('atelier-live-fab');
              if (fab) fab.remove();
            </script>
            """,
            height=0,
        )
        return

    before_uri = _pil_to_data_uri(before_img)
    after_uri = _pil_to_data_uri(after_img)
    payload = json.dumps(
        {
            "before": before_uri,
            "after": after_uri,
            "preset": preset_name,
            "filterLabel": active_filter_label,
        }
    )

    html = f"""
    <!DOCTYPE html>
    <html>
    <head></head>
    <body>
      <script>
        (function() {{
          const doc = window.parent.document;
          const win = window.parent;
          const STORAGE_KEY = 'atelier_preview_win_v1';
          const data = {payload};

          function loadState() {{
            try {{
              const raw = win.sessionStorage.getItem(STORAGE_KEY);
              return raw ? JSON.parse(raw) : {{}};
            }} catch {{
              return {{}};
            }}
          }}

          function saveState(patch) {{
            try {{
              const next = Object.assign({{}}, loadState(), patch);
              win.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
            }} catch {{}}
          }}

          if (!doc.getElementById('atelier-dock-styles')) {{
            const style = doc.createElement('style');
            style.id = 'atelier-dock-styles';
            style.textContent = `
              #atelier-live-dock {{
                position: fixed;
                width: 340px;
                height: 360px;
                z-index: 98;
                border-radius: 24px;
                padding: 12px 14px 14px 14px;
                background: rgba(244, 239, 233, 0.88);
                backdrop-filter: blur(22px);
                -webkit-backdrop-filter: blur(22px);
                border: 1px solid rgba(255, 255, 255, 0.72);
                box-shadow: 0 24px 52px rgba(44, 42, 40, 0.22);
                color: #2C2A28;
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
                display: flex;
                flex-direction: column;
                transition: opacity 300ms ease, transform 300ms ease;
              }}
              #atelier-live-dock.snapping {{
                transition: left 240ms cubic-bezier(0.22, 1, 0.36, 1),
                            top 240ms cubic-bezier(0.22, 1, 0.36, 1),
                            width 240ms ease,
                            height 240ms ease,
                            opacity 300ms ease;
              }}
              #atelier-live-dock.dock-hidden {{
                opacity: 0 !important;
                pointer-events: none !important;
                transform: scale(0.96);
              }}
              #atelier-live-dock.dock-minimized {{
                height: auto !important;
              }}
              #atelier-live-dock.dock-minimized .dock-body,
              #atelier-live-dock.dock-minimized .dock-resize-grip {{
                display: none;
              }}
              #atelier-live-dock.dock-maximized {{
                left: 5vw !important;
                top: 6vh !important;
                width: 90vw !important;
                height: 86vh !important;
                z-index: 999 !important;
              }}
              .dock-header {{
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 8px;
                cursor: grab;
                user-select: none;
                padding-bottom: 8px;
                border-bottom: 1px solid rgba(44, 42, 40, 0.08);
              }}
              .dock-header:active {{ cursor: grabbing; }}
              .dock-title-wrap {{
                display: flex;
                flex-direction: column;
                min-width: 0;
              }}
              .dock-kicker {{
                font-size: 10px;
                letter-spacing: 0.14em;
                text-transform: uppercase;
                color: #7A746E;
                display: flex;
                align-items: center;
                gap: 6px;
              }}
              .dock-preset {{
                font-size: 13px;
                font-weight: 600;
                color: #2C2A28;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
              }}
              .dock-sublabel {{
                font-size: 10.5px;
                color: #8B6D5C;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
              }}
              .dock-win-btns {{
                display: flex;
                align-items: center;
                gap: 5px;
                flex-shrink: 0;
              }}
              .dock-icon-btn {{
                width: 24px;
                height: 24px;
                border-radius: 999px;
                border: 1px solid rgba(44, 42, 40, 0.14);
                background: rgba(255, 255, 255, 0.72);
                color: #2C2A28;
                font-size: 11px;
                line-height: 1;
                display: flex;
                align-items: center;
                justify-content: center;
                cursor: pointer;
                transition: all 180ms ease;
              }}
              .dock-icon-btn:hover {{
                background: #2C2A28;
                color: #F4EFE9;
              }}
              .dock-body {{
                display: flex;
                flex-direction: column;
                flex: 1;
                min-height: 0;
                margin-top: 10px;
              }}
              .dock-stage {{
                position: relative;
                width: 100%;
                flex: 1;
                min-height: 140px;
                border-radius: 16px;
                overflow: hidden;
                background: #EAE3DB;
                cursor: ew-resize;
                user-select: none;
                touch-action: none;
              }}
              .dock-img {{
                position: absolute;
                inset: 0;
                width: 100%;
                height: 100%;
                object-fit: contain;
                background: #EAE3DB;
              }}
              .dock-after-wrap {{
                position: absolute;
                inset: 0;
                width: 100%;
                height: 100%;
                background: #EAE3DB;
                clip-path: inset(0 0 0 0%);
              }}
              .dock-divider {{
                position: absolute;
                top: 0;
                bottom: 0;
                left: 0%;
                width: 2px;
                background: rgba(255, 255, 255, 0.92);
                box-shadow: 0 0 8px rgba(0, 0, 0, 0.35);
                transform: translateX(-50%);
                pointer-events: none;
                opacity: 0;
              }}
              .dock-handle {{
                position: absolute;
                top: 50%;
                left: 0%;
                transform: translate(-50%, -50%);
                width: 28px;
                height: 28px;
                border-radius: 999px;
                background: rgba(44, 42, 40, 0.88);
                color: #F4EFE9;
                border: 1.5px solid rgba(255, 255, 255, 0.9);
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 9px;
                pointer-events: none;
                opacity: 0;
              }}
              .dock-footer {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-top: 9px;
                gap: 6px;
              }}
              .dock-btn {{
                border: 1px solid rgba(44, 42, 40, 0.14);
                background: rgba(255, 255, 255, 0.72);
                color: #2C2A28;
                border-radius: 999px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: 500;
                cursor: pointer;
                transition: all 180ms ease;
              }}
              .dock-btn:hover, .dock-btn.active {{
                background: #2C2A28;
                color: #F4EFE9;
              }}
              .dock-resize-grip {{
                position: absolute;
                right: 6px;
                bottom: 6px;
                width: 16px;
                height: 16px;
                cursor: nwse-resize;
                opacity: 0.5;
                background: radial-gradient(circle, #2C2A28 1.5px, transparent 1.5px);
                background-size: 5px 5px;
              }}
              .dock-spinner {{
                display: inline-block;
                width: 7px;
                height: 7px;
                border-radius: 999px;
                background: #8B6D5C;
                opacity: 0;
                transition: opacity 200ms ease;
              }}
              .dock-spinner.active {{ opacity: 1; }}

              #atelier-live-fab {{
                display: none;
                position: fixed;
                right: 18px;
                bottom: 20px;
                z-index: 99;
                border-radius: 999px;
                padding: 10px 18px;
                background: #2C2A28;
                color: #F4EFE9;
                font-size: 12px;
                font-weight: 500;
                letter-spacing: 0.05em;
                border: 1px solid rgba(255,255,255,0.22);
                box-shadow: 0 12px 28px rgba(44, 42, 40, 0.25);
                cursor: pointer;
                transition: opacity 300ms ease;
              }}
              #atelier-live-fab.fab-visible {{ display: inline-flex; align-items: center; gap: 6px; }}
              #atelier-live-fab.dock-hidden {{ opacity: 0; pointer-events: none; }}

              @media (max-width: 1100px) and (min-width: 769px) {{
                #atelier-live-dock {{ width: 280px; height: 310px; }}
              }}
              @media (max-width: 768px) {{
                #atelier-live-fab {{ display: inline-flex; align-items: center; gap: 6px; }}
                #atelier-live-dock {{
                  left: 12px !important;
                  right: 12px !important;
                  top: auto !important;
                  bottom: 12px !important;
                  width: auto !important;
                  height: 62vh !important;
                }}
                #atelier-live-dock.mobile-closed {{
                  display: none;
                }}
                .dock-resize-grip {{ display: none; }}
              }}
            `;
            doc.head.appendChild(style);
          }}

          let dock = doc.getElementById('atelier-live-dock');
          let fab = doc.getElementById('atelier-live-fab');
          const saved = loadState();

          if (!dock) {{
            dock = doc.createElement('div');
            dock.id = 'atelier-live-dock';
            dock.innerHTML = `
              <div class="dock-header" id="dockDragBar" title="Drag to move">
                <div class="dock-title-wrap">
                  <span class="dock-kicker">Live Preview <span class="dock-spinner" id="dockSpinner"></span></span>
                  <span class="dock-preset" id="dockPreset"></span>
                  <span class="dock-sublabel" id="dockFilterLabel"></span>
                </div>
                <div class="dock-win-btns">
                  <button class="dock-icon-btn" id="dockMinBtn" title="Minimize">—</button>
                  <button class="dock-icon-btn" id="dockMaxBtn" title="Maximize">⤢</button>
                  <button class="dock-icon-btn" id="dockCloseBtn" title="Close">✕</button>
                </div>
              </div>
              <div class="dock-body">
                <div class="dock-stage" id="dockStage">
                  <img class="dock-img" id="dockBeforeImg" alt="Original" draggable="false" />
                  <div class="dock-after-wrap" id="dockAfterWrap">
                    <img class="dock-img" id="dockAfterImg" alt="Enhanced" draggable="false" />
                  </div>
                  <div class="dock-divider" id="dockDivider"></div>
                  <div class="dock-handle" id="dockHandle">◀▶</div>
                </div>
                <div class="dock-footer">
                  <div style="display:flex; gap:4px;">
                    <button class="dock-btn active" id="dockShowEnh">Enhanced</button>
                    <button class="dock-btn" id="dockShowSplit">Split</button>
                    <button class="dock-btn" id="dockShowOrig">Original</button>
                  </div>
                  <button class="dock-btn" id="dockResetBtn">Reset</button>
                </div>
              </div>
              <div class="dock-resize-grip" id="dockResizeGrip" title="Drag to resize"></div>
            `;
            doc.body.appendChild(dock);

            const defaultLeft = Math.max(16, win.innerWidth - 364);
            const clampedLeft = Math.max(8, Math.min(win.innerWidth - 140, saved.left ?? defaultLeft));
            const clampedTop = Math.max(8, Math.min(win.innerHeight - 80, saved.top ?? 94));
            dock.style.left = clampedLeft + 'px';
            dock.style.top = clampedTop + 'px';
            if (saved.width) dock.style.width = saved.width + 'px';
            if (saved.height) dock.style.height = saved.height + 'px';
            if (saved.minimized) {{
              dock.classList.add('dock-minimized');
              dock.querySelector('#dockMinBtn').textContent = '+';
            }}
            if (saved.maximized) {{
              dock.classList.add('dock-maximized');
              dock.querySelector('#dockMaxBtn').textContent = '❐';
            }}
            if (saved.closed) dock.style.display = 'none';

            // Dragging with edge snapping
            const dragBar = dock.querySelector('#dockDragBar');
            let dragInfo = null;
            dragBar.addEventListener('pointerdown', (e) => {{
              if (e.target.closest('button') || dock.classList.contains('dock-maximized')) return;
              dock.classList.remove('snapping');
              const rect = dock.getBoundingClientRect();
              dragInfo = {{
                startX: e.clientX,
                startY: e.clientY,
                origLeft: rect.left,
                origTop: rect.top,
              }};
              dragBar.setPointerCapture(e.pointerId);
            }});
            dragBar.addEventListener('pointermove', (e) => {{
              if (!dragInfo) return;
              const maxL = Math.max(8, win.innerWidth - dock.offsetWidth - 8);
              const maxT = Math.max(8, win.innerHeight - dock.offsetHeight - 8);
              const nextL = Math.max(8, Math.min(maxL, dragInfo.origLeft + (e.clientX - dragInfo.startX)));
              const nextT = Math.max(8, Math.min(maxT, dragInfo.origTop + (e.clientY - dragInfo.startY)));
              dock.style.left = nextL + 'px';
              dock.style.top = nextT + 'px';
            }});
            dragBar.addEventListener('pointerup', (e) => {{
              if (!dragInfo) return;
              dragInfo = null;
              try {{ dragBar.releasePointerCapture(e.pointerId); }} catch {{}}
              dock.classList.add('snapping');
              const rect = dock.getBoundingClientRect();
              const snapDist = 28;
              let finalL = rect.left;
              let finalT = rect.top;
              if (rect.left < snapDist) finalL = 16;
              else if (win.innerWidth - rect.right < snapDist) finalL = Math.max(16, win.innerWidth - rect.width - 16);
              if (rect.top < snapDist) finalT = 16;
              else if (win.innerHeight - rect.bottom < snapDist) finalT = Math.max(16, win.innerHeight - rect.height - 16);
              dock.style.left = finalL + 'px';
              dock.style.top = finalT + 'px';
              saveState({{ left: finalL, top: finalT }});
            }});

            // Resizing from bottom-right grip
            const grip = dock.querySelector('#dockResizeGrip');
            let resizeInfo = null;
            grip.addEventListener('pointerdown', (e) => {{
              if (dock.classList.contains('dock-maximized') || dock.classList.contains('dock-minimized')) return;
              e.stopPropagation();
              dock.classList.remove('snapping');
              const rect = dock.getBoundingClientRect();
              resizeInfo = {{ startX: e.clientX, startY: e.clientY, origW: rect.width, origH: rect.height }};
              grip.setPointerCapture(e.pointerId);
            }});
            grip.addEventListener('pointermove', (e) => {{
              if (!resizeInfo) return;
              const nextW = Math.max(260, Math.min(680, resizeInfo.origW + (e.clientX - resizeInfo.startX)));
              const nextH = Math.max(220, Math.min(620, resizeInfo.origH + (e.clientY - resizeInfo.startY)));
              dock.style.width = nextW + 'px';
              dock.style.height = nextH + 'px';
            }});
            grip.addEventListener('pointerup', (e) => {{
              if (!resizeInfo) return;
              resizeInfo = null;
              try {{ grip.releasePointerCapture(e.pointerId); }} catch {{}}
              saveState({{ width: dock.offsetWidth, height: dock.offsetHeight }});
            }});

            // Window controls: Minimize, Maximize, Close
            const minBtn = dock.querySelector('#dockMinBtn');
            const maxBtn = dock.querySelector('#dockMaxBtn');
            minBtn.addEventListener('click', () => {{
              dock.classList.remove('dock-maximized');
              maxBtn.textContent = '⤢';
              const min = dock.classList.toggle('dock-minimized');
              minBtn.textContent = min ? '+' : '—';
              saveState({{ minimized: min, maximized: false }});
            }});
            maxBtn.addEventListener('click', () => {{
              dock.classList.remove('dock-minimized');
              minBtn.textContent = '—';
              const max = dock.classList.toggle('dock-maximized');
              maxBtn.textContent = max ? '❐' : '⤢';
              saveState({{ maximized: max, minimized: false }});
            }});
            dock.querySelector('#dockCloseBtn').addEventListener('click', () => {{
              dock.style.display = 'none';
              if (fab) fab.classList.add('fab-visible');
              saveState({{ closed: true }});
            }});

            // Mini Before/After comparison slider
            const stage = dock.querySelector('#dockStage');
            const afterWrap = dock.querySelector('#dockAfterWrap');
            const divider = dock.querySelector('#dockDivider');
            const handle = dock.querySelector('#dockHandle');
            const btnEnh = dock.querySelector('#dockShowEnh');
            const btnSplit = dock.querySelector('#dockShowSplit');
            const btnOrig = dock.querySelector('#dockShowOrig');
            let splitting = false;

            function setMode(pct, activeBtn) {{
              const clamped = Math.max(0, Math.min(100, pct));
              afterWrap.style.clipPath = `inset(0 0 0 ${{clamped}}%)`;
              divider.style.left = `${{clamped}}%`;
              handle.style.left = `${{clamped}}%`;
              const showHandle = clamped > 0 && clamped < 100;
              divider.style.opacity = showHandle ? '1' : '0';
              handle.style.opacity = showHandle ? '1' : '0';
              [btnEnh, btnSplit, btnOrig].forEach((b) => b.classList.remove('active'));
              if (activeBtn) activeBtn.classList.add('active');
            }}

            stage.addEventListener('pointerdown', (e) => {{
              splitting = true;
              stage.setPointerCapture(e.pointerId);
              const rect = stage.getBoundingClientRect();
              setMode(((e.clientX - rect.left) / rect.width) * 100, btnSplit);
            }});
            stage.addEventListener('pointermove', (e) => {{
              if (!splitting) return;
              const rect = stage.getBoundingClientRect();
              setMode(((e.clientX - rect.left) / rect.width) * 100, btnSplit);
            }});
            stage.addEventListener('pointerup', () => {{ splitting = false; }});
            stage.addEventListener('pointercancel', () => {{ splitting = false; }});

            btnEnh.addEventListener('click', () => setMode(0, btnEnh));
            btnSplit.addEventListener('click', () => setMode(50, btnSplit));
            btnOrig.addEventListener('click', () => setMode(100, btnOrig));

            dock.querySelector('#dockResetBtn').addEventListener('click', () => {{
              setMode(0, btnEnh);
              const buttons = Array.from(doc.querySelectorAll('button'));
              const resetBtn = buttons.find((b) =>
                (b.textContent || b.innerText || '').toLowerCase().includes('reset filters')
              );
              if (resetBtn) resetBtn.click();
            }});
          }}

          if (!fab) {{
            fab = doc.createElement('button');
            fab.id = 'atelier-live-fab';
            fab.textContent = 'Live Preview ▲';
            if (saved.closed) fab.classList.add('fab-visible');
            fab.addEventListener('click', () => {{
              dock.style.display = 'flex';
              dock.classList.remove('mobile-closed');
              fab.classList.remove('fab-visible');
              saveState({{ closed: false }});
            }});
            doc.body.appendChild(fab);
          }}

          // Update image & labels immediately
          const spinner = dock.querySelector('#dockSpinner');
          if (spinner) {{
            spinner.classList.add('active');
            setTimeout(() => spinner.classList.remove('active'), 240);
          }}
          dock.querySelector('#dockPreset').textContent = data.preset;
          dock.querySelector('#dockFilterLabel').textContent = data.filterLabel;
          dock.querySelector('#dockBeforeImg').src = data.before;
          dock.querySelector('#dockAfterImg').src = data.after;

          // Auto-fade out at full-size Before/After Comparison section
          const anchor = doc.getElementById('full-comparison-anchor');
          if (anchor && !anchor.dataset.observed) {{
            anchor.dataset.observed = 'true';
            const observer = new IntersectionObserver(
              (entries) => {{
                entries.forEach((entry) => {{
                  if (entry.isIntersecting) {{
                    dock.classList.add('dock-hidden');
                    fab.classList.add('dock-hidden');
                  }} else {{
                    dock.classList.remove('dock-hidden');
                    fab.classList.remove('dock-hidden');
                  }}
                }});
              }},
              {{ threshold: 0.15 }}
            );
            observer.observe(anchor);
          }}
        }})();
      </script>
    </body>
    </html>
    """
    components.html(html, height=0)
