from io import BytesIO
import numpy as np
import cv2
from PIL import Image

def enhance_image(pil_image):
    """Apply mild luminance enhancement with CLAHE in LAB colour space."""
    rgb = np.array(pil_image.convert("RGB"))
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced_l = clahe.apply(l_channel)
    enhanced = cv2.merge((enhanced_l, a_channel, b_channel))
    result = cv2.cvtColor(enhanced, cv2.COLOR_LAB2RGB)
    return Image.fromarray(result)

def remove_background(pil_image, method="rembg"):
    """Remove background using rembg or OpenCV GrabCut."""
    if method == "rembg":
        try:
            from rembg import remove
        except ImportError as exc:
            raise RuntimeError("rembg is not installed. Run: pip install rembg") from exc
        output = remove(pil_image.convert("RGBA"))
        return output.convert("RGBA")

    if method == "grabcut":
        rgb = np.array(pil_image.convert("RGB"))
        height, width = rgb.shape[:2]
        if width < 20 or height < 20:
            raise RuntimeError("Image is too small for GrabCut.")
        mask = np.zeros((height, width), np.uint8)
        background_model = np.zeros((1, 65), np.float64)
        foreground_model = np.zeros((1, 65), np.float64)
        margin_x = max(1, int(width * 0.08))
        margin_y = max(1, int(height * 0.08))
        rect = (margin_x, margin_y, max(1, width - 2 * margin_x), max(1, height - 2 * margin_y))
        cv2.grabCut(
            cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), mask, rect,
            background_model, foreground_model, 5, cv2.GC_INIT_WITH_RECT
        )
        alpha = np.where(
            (mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0
        ).astype(np.uint8)
        rgba = np.dstack((rgb, alpha))
        return Image.fromarray(rgba, mode="RGBA")

    return pil_image.convert("RGBA")

def image_to_png_bytes(pil_image):
    buffer = BytesIO()
    pil_image.save(buffer, format="PNG")
    return buffer.getvalue()
