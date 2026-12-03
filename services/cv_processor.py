from io import BytesIO
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps


def _preset(
    brightness=1.0,
    contrast=1.0,
    saturation=1.0,
    warmth=0,
    sharpness=1.0,
    clahe_clip=0.0,
    clarity=0.0,
    vignette=0.0,
    matte_fade=0.0,
    sepia=0.0,
    auto_wb=False,
) -> dict:
    return {
        "brightness": brightness,
        "contrast": contrast,
        "saturation": saturation,
        "warmth": warmth,
        "sharpness": sharpness,
        "clahe_clip": clahe_clip,
        "clarity": clarity,
        "vignette": vignette,
        "matte_fade": matte_fade,
        "sepia": sepia,
        "auto_wb": auto_wb,
    }


PRESET_CATEGORIES = {
    "Editorial & Mood": [
        "Editorial Matte",
        "Golden Hour",
        "Aesop Earth",
        "Gallery Spotlight",
    ],
    "Studio & Clean": [
        "Studio Crisp",
        "Daylight Pure",
        "Auto White Balance",
        "Soft High-Key",
    ],
    "Pottery & Terracotta": [
        "Warm Clay & Pottery",
        "Kiln Amber",
        "Raw Stoneware",
        "Sunbaked Terracotta",
    ],
    "Textiles & Crafts": [
        "Vibrant Textile",
        "Indigo & Handloom",
        "Botanical Dye",
        "Rich Embroidery",
    ],
    "Monochrome & Custom": [
        "Heritage Monochrome",
        "Silver Gelatin",
        "Warm Sepia Archive",
        "Custom",
    ],
}

FILTER_PRESETS = {
    # Editorial & Mood
    "Editorial Matte": _preset(1.04, 1.06, 0.92, 12, 1.15, 1.0, 0.25, 0.15, 0.14, 0.10, False),
    "Golden Hour": _preset(1.06, 1.08, 1.15, 26, 1.10, 1.2, 0.20, 0.22, 0.08, 0.15, False),
    "Aesop Earth": _preset(0.98, 1.10, 0.86, 14, 1.20, 1.4, 0.35, 0.28, 0.12, 0.12, False),
    "Gallery Spotlight": _preset(1.04, 1.16, 1.02, 4, 1.25, 1.6, 0.40, 0.38, 0.04, 0.0, True),
    # Studio & Clean
    "Studio Crisp": _preset(1.06, 1.12, 1.05, 0, 1.25, 1.6, 0.35, 0.0, 0.0, 0.0, True),
    "Daylight Pure": _preset(1.10, 1.06, 1.04, -4, 1.18, 1.2, 0.25, 0.0, 0.0, 0.0, True),
    "Auto White Balance": _preset(1.02, 1.05, 1.02, 0, 1.10, 1.2, 0.15, 0.0, 0.0, 0.0, True),
    "Soft High-Key": _preset(1.16, 0.96, 0.94, 4, 1.05, 0.6, 0.10, 0.0, 0.12, 0.0, True),
    # Pottery & Terracotta
    "Warm Clay & Pottery": _preset(1.04, 1.10, 1.12, 18, 1.20, 1.8, 0.45, 0.12, 0.05, 0.06, False),
    "Kiln Amber": _preset(1.02, 1.14, 1.18, 28, 1.22, 1.6, 0.40, 0.20, 0.04, 0.12, False),
    "Raw Stoneware": _preset(1.02, 1.08, 0.88, 6, 1.30, 1.6, 0.60, 0.10, 0.08, 0.0, True),
    "Sunbaked Terracotta": _preset(1.06, 1.12, 1.20, 22, 1.18, 1.4, 0.35, 0.14, 0.06, 0.08, False),
    # Textiles & Crafts
    "Vibrant Textile": _preset(1.05, 1.15, 1.30, 5, 1.30, 2.0, 0.40, 0.0, 0.0, 0.0, True),
    "Indigo & Handloom": _preset(1.03, 1.16, 1.18, -10, 1.28, 1.8, 0.50, 0.10, 0.04, 0.0, True),
    "Botanical Dye": _preset(1.04, 1.08, 1.10, 10, 1.15, 1.2, 0.30, 0.08, 0.10, 0.04, False),
    "Rich Embroidery": _preset(1.04, 1.18, 1.36, 8, 1.40, 2.2, 0.65, 0.12, 0.0, 0.0, True),
    # Monochrome & Custom
    "Heritage Monochrome": _preset(1.03, 1.18, 0.0, 6, 1.25, 1.8, 0.50, 0.25, 0.10, 0.20, False),
    "Silver Gelatin": _preset(1.02, 1.26, 0.0, 0, 1.30, 2.0, 0.55, 0.22, 0.04, 0.0, False),
    "Warm Sepia Archive": _preset(1.02, 1.10, 0.35, 16, 1.10, 1.2, 0.25, 0.30, 0.14, 0.55, False),
    "Custom": _preset(1.0, 1.0, 1.0, 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, False),
}

ASPECT_RATIOS = {
    "Original": None,
    "1:1 Square (1080x1080)": (1080, 1080),
    "4:5 Portrait (1080x1350)": (1080, 1350),
    "16:9 Banner (1280x720)": (1280, 720),
}


def auto_white_balance(rgb: np.ndarray) -> np.ndarray:
    """Apply Grey-World white balance correction to remove indoor colour casts."""
    img_f = rgb.astype(np.float32)
    channel_means = img_f.mean(axis=(0, 1))
    overall_mean = float(channel_means.mean())
    safe_means = np.where(channel_means < 1.0, 1.0, channel_means)
    scale = np.clip(overall_mean / safe_means, 0.7, 1.4)
    balanced = np.clip(img_f * scale, 0, 255).astype(np.uint8)
    return balanced


def apply_clahe(rgb: np.ndarray, clip_limit: float = 2.0) -> np.ndarray:
    """Apply luminance enhancement with CLAHE in LAB colour space."""
    if clip_limit <= 0:
        return rgb
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=float(clip_limit), tileGridSize=(8, 8))
    enhanced_l = clahe.apply(l_channel)
    enhanced = cv2.merge((enhanced_l, a_channel, b_channel))
    return cv2.cvtColor(enhanced, cv2.COLOR_LAB2RGB)


def apply_clarity(rgb: np.ndarray, amount: float = 0.0) -> np.ndarray:
    """Boost mid-tone texture and surface detail using OpenCV unsharp masking."""
    if amount <= 0:
        return rgb
    blurred = cv2.GaussianBlur(rgb, (0, 0), sigmaX=3.0)
    sharpened = cv2.addWeighted(rgb, 1.0 + amount, blurred, -amount, 0)
    return np.clip(sharpened, 0, 255).astype(np.uint8)


def apply_sepia_tint(rgb: np.ndarray, strength: float = 0.0) -> np.ndarray:
    """Blend a warm editorial sepia tone over the image."""
    if strength <= 0:
        return rgb
    sepia_kernel = np.array(
        [
            [0.393, 0.769, 0.189],
            [0.349, 0.686, 0.168],
            [0.272, 0.534, 0.131],
        ],
        dtype=np.float32,
    )
    img_f = rgb.astype(np.float32)
    sepia = np.clip(img_f @ sepia_kernel.T, 0, 255)
    blended = img_f * (1.0 - strength) + sepia * strength
    return np.clip(blended, 0, 255).astype(np.uint8)


def apply_matte_fade(rgb: np.ndarray, fade: float = 0.0) -> np.ndarray:
    """Lift deep shadows slightly for a soft editorial lookbook finish."""
    if fade <= 0:
        return rgb
    lift = 255.0 * fade * 0.25
    faded = rgb.astype(np.float32) * (1.0 - fade * 0.18) + lift
    return np.clip(faded, 0, 255).astype(np.uint8)


def apply_vignette(rgb: np.ndarray, strength: float = 0.0) -> np.ndarray:
    """Apply a subtle radial studio spotlight vignette."""
    if strength <= 0:
        return rgb
    h, w = rgb.shape[:2]
    y_idx, x_idx = np.ogrid[:h, :w]
    cx, cy = w / 2.0, h / 2.0
    max_dist = np.hypot(cx, cy) or 1.0
    dist = np.hypot(x_idx - cx, y_idx - cy) / max_dist
    mask = 1.0 - strength * (dist ** 2)
    mask = np.clip(mask, 0.25, 1.0)[:, :, None]
    return np.clip(rgb.astype(np.float32) * mask, 0, 255).astype(np.uint8)


def enhance_image(
    pil_image: Image.Image,
    brightness: float = 1.0,
    contrast: float = 1.0,
    saturation: float = 1.0,
    warmth: int = 0,
    sharpness: float = 1.0,
    clahe_clip: float = 2.0,
    clarity: float = 0.0,
    vignette: float = 0.0,
    matte_fade: float = 0.0,
    sepia: float = 0.0,
    auto_wb: bool = False,
) -> Image.Image:
    """Apply advertisement-ready colour, lighting, and detail enhancements."""
    rgb = np.array(pil_image.convert("RGB"))

    if auto_wb:
        rgb = auto_white_balance(rgb)

    if clahe_clip > 0:
        rgb = apply_clahe(rgb, clip_limit=clahe_clip)

    if clarity > 0:
        rgb = apply_clarity(rgb, amount=clarity)

    if warmth != 0:
        img_f = rgb.astype(np.int16)
        img_f[:, :, 0] = np.clip(img_f[:, :, 0] + warmth, 0, 255)
        img_f[:, :, 2] = np.clip(img_f[:, :, 2] - warmth, 0, 255)
        rgb = img_f.astype(np.uint8)

    result = Image.fromarray(rgb)
    if brightness != 1.0:
        result = ImageEnhance.Brightness(result).enhance(brightness)
    if contrast != 1.0:
        result = ImageEnhance.Contrast(result).enhance(contrast)
    if saturation != 1.0:
        result = ImageEnhance.Color(result).enhance(saturation)
    if sharpness != 1.0:
        result = ImageEnhance.Sharpness(result).enhance(sharpness)

    final_rgb = np.array(result)
    if sepia > 0:
        final_rgb = apply_sepia_tint(final_rgb, strength=sepia)
    if matte_fade > 0:
        final_rgb = apply_matte_fade(final_rgb, fade=matte_fade)
    if vignette > 0:
        final_rgb = apply_vignette(final_rgb, strength=vignette)

    return Image.fromarray(final_rgb)


def _keep_main_subject(alpha: np.ndarray, min_area_ratio: float = 0.08) -> np.ndarray:
    """Remove disconnected background clutter while keeping the main product."""
    binary = (alpha > 20).astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if num_labels <= 1:
        return alpha

    areas = stats[1:, cv2.CC_STAT_AREA]
    max_area = int(areas.max())
    min_keep_area = max(1, int(max_area * min_area_ratio))

    keep_mask = np.zeros_like(alpha, dtype=np.uint8)
    for idx in range(1, num_labels):
        if stats[idx, cv2.CC_STAT_AREA] >= min_keep_area:
            keep_mask[labels == idx] = 255

    return cv2.bitwise_and(alpha, keep_mask)


def _refine_alpha(
    alpha: np.ndarray,
    sharp_edges: bool = True,
    mask_adjust_px: int = 0,
    fill_holes: bool = False,
) -> np.ndarray:
    """Refine cutout alpha: close pinholes, optionally fill interior holes or expand/contract edge."""
    kernel = np.ones((3, 3), np.uint8)
    cleaned = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, kernel, iterations=1)

    if fill_holes:
        h, w = cleaned.shape
        flood = cleaned.copy()
        ff_mask = np.zeros((h + 2, w + 2), np.uint8)
        cv2.floodFill(flood, ff_mask, (0, 0), 255)
        holes = cv2.bitwise_not(flood)
        cleaned = cv2.bitwise_or(cleaned, holes)

    if mask_adjust_px != 0:
        k_size = abs(mask_adjust_px) * 2 + 1
        adj_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_size, k_size))
        if mask_adjust_px > 0:
            cleaned = cv2.dilate(cleaned, adj_kernel, iterations=1)
        else:
            cleaned = cv2.erode(cleaned, adj_kernel, iterations=1)

    if sharp_edges:
        return np.where(cleaned >= 128, 255, 0).astype(np.uint8)
    return cv2.GaussianBlur(cleaned, (3, 3), 0)


def remove_background(
    pil_image: Image.Image,
    border_margin: float = 0.06,
    sensitivity: float = 18.0,
    sharp_edges: bool = True,
    keep_main_only: bool = True,
    mask_adjust_px: int = 0,
    fill_holes: bool = False,
) -> Image.Image:
    """Segment product foreground using LAB-seeded OpenCV GrabCut with sharp edges."""
    rgb = np.array(pil_image.convert("RGB"))
    orig_h, orig_w = rgb.shape[:2]
    if orig_w < 20 or orig_h < 20:
        raise RuntimeError("Image is too small for OpenCV segmentation.")

    # Work at <= 900px max dimension for fast, consistent GrabCut execution
    max_dim = max(orig_w, orig_h)
    scale = min(1.0, 900.0 / max_dim)
    if scale < 1.0:
        work_w = max(20, int(round(orig_w * scale)))
        work_h = max(20, int(round(orig_h * scale)))
        work_rgb = cv2.resize(rgb, (work_w, work_h), interpolation=cv2.INTER_AREA)
    else:
        work_w, work_h = orig_w, orig_h
        work_rgb = rgb

    bgr = cv2.cvtColor(work_rgb, cv2.COLOR_RGB2BGR)
    lab = cv2.cvtColor(work_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)

    # Spatial background model handles studio lighting gradients (left/right/top borders)
    left_bg = cv2.GaussianBlur(lab[:, :3, :].mean(axis=1, keepdims=True), (1, 31), 0)
    right_bg = cv2.GaussianBlur(lab[:, -3:, :].mean(axis=1, keepdims=True), (1, 31), 0)
    top_bg = cv2.GaussianBlur(lab[:3, :, :].mean(axis=0, keepdims=True), (31, 1), 0)
    dist = np.minimum(
        np.minimum(np.linalg.norm(lab - left_bg, axis=2), np.linalg.norm(lab - right_bg, axis=2)),
        np.linalg.norm(lab - top_bg, axis=2),
    )

    # Surface texture energy separates textured white/cream glazes from smooth studio walls
    gray = cv2.cvtColor(work_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    lap = np.abs(cv2.Laplacian(gray, cv2.CV_32F, ksize=3))
    texture = cv2.GaussianBlur(lap, (13, 13), 0)
    fg_score = dist + 0.85 * texture

    # Smooth elliptical center prior eliminates hard rectangular cut artifacts
    y_norm = (np.linspace(-1.0, 1.0, work_h, dtype=np.float32))[:, None]
    x_norm = (np.linspace(-1.0, 1.0, work_w, dtype=np.float32))[None, :]
    radial_dist = np.hypot(x_norm, y_norm)
    center_weight = np.clip(1.15 - 0.55 * radial_dist, 0.25, 1.15)
    weighted_score = fg_score * center_weight

    mask = np.full((work_h, work_w), cv2.GC_PR_BGD, dtype=np.uint8)
    mx = max(1, int(work_w * border_margin))
    my = max(1, int(work_h * border_margin))
    mask[:my, :] = cv2.GC_BGD
    mask[-my:, :] = cv2.GC_BGD
    mask[:, :mx] = cv2.GC_BGD
    mask[:, -mx:] = cv2.GC_BGD

    mask[my : work_h - my, mx : work_w - mx] = np.where(
        weighted_score[my : work_h - my, mx : work_w - mx] > sensitivity,
        cv2.GC_PR_FGD,
        cv2.GC_PR_BGD,
    )

    core_mask = (radial_dist < 0.55) & (weighted_score > sensitivity * 1.9)
    mask[core_mask] = cv2.GC_FGD

    bg_model = np.zeros((1, 65), np.float64)
    fg_model = np.zeros((1, 65), np.float64)
    has_fg = np.any((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD))
    has_bg = np.any((mask == cv2.GC_BGD) | (mask == cv2.GC_PR_BGD))

    if has_fg and has_bg:
        cv2.grabCut(bgr, mask, None, bg_model, fg_model, 8, cv2.GC_INIT_WITH_MASK)
    else:
        rect = (mx, my, max(1, work_w - 2 * mx), max(1, work_h - 2 * my))
        cv2.grabCut(bgr, mask, rect, bg_model, fg_model, 8, cv2.GC_INIT_WITH_RECT)

    alpha = np.where(
        (mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0
    ).astype(np.uint8)

    if keep_main_only:
        alpha = _keep_main_subject(alpha)
    alpha = _refine_alpha(
        alpha,
        sharp_edges=sharp_edges,
        mask_adjust_px=mask_adjust_px,
        fill_holes=fill_holes,
    )

    if (work_w, work_h) != (orig_w, orig_h):
        alpha = cv2.resize(alpha, (orig_w, orig_h), interpolation=cv2.INTER_LINEAR)
        if sharp_edges:
            alpha = np.where(alpha >= 128, 255, 0).astype(np.uint8)

    rgba = np.dstack((rgb, alpha))
    return Image.fromarray(rgba, mode="RGBA")


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    hex_clean = hex_color.lstrip("#")
    if len(hex_clean) != 6:
        return (255, 255, 255)
    return tuple(int(hex_clean[i : i + 2], 16) for i in (0, 2, 4))


def _create_studio_gradient(width: int, height: int) -> Image.Image:
    """Create a radial studio spotlight gradient from warm white to soft taupe."""
    y_idx, x_idx = np.ogrid[:height, :width]
    cx, cy = width / 2.0, height / 2.0
    max_dist = np.hypot(cx, cy) or 1.0
    dist = np.clip(np.hypot(x_idx - cx, y_idx - cy) / max_dist, 0.0, 1.0)
    center = np.array([255, 255, 255], dtype=np.float32)
    edge = np.array([224, 218, 208], dtype=np.float32)
    bg = center * (1.0 - dist[:, :, None]) + edge * dist[:, :, None]
    return Image.fromarray(bg.astype(np.uint8), mode="RGB").convert("RGBA")


def analyze_product_color(rgba_image: Image.Image) -> dict:
    """Detect dominant product colour and recommend a complementary surface backdrop."""
    arr = np.array(rgba_image.convert("RGBA"))
    alpha = arr[:, :, 3]
    fg_pixels = arr[:, :, :3][alpha > 128]
    if len(fg_pixels) < 20:
        h, w = arr.shape[:2]
        fg_pixels = arr[h // 4 : (3 * h) // 4, w // 4 : (3 * w) // 4, :3].reshape(-1, 3)

    mean_rgb = np.median(fg_pixels, axis=0).astype(np.uint8)
    hsv = cv2.cvtColor(mean_rgb.reshape(1, 1, 3), cv2.COLOR_RGB2HSV)[0, 0]
    hue, sat, val = int(hsv[0]), int(hsv[1]), int(hsv[2])
    hex_color = "#{:02X}{:02X}{:02X}".format(int(mean_rgb[0]), int(mean_rgb[1]), int(mean_rgb[2]))

    if val < 70:
        tone, rec = "Deep Charcoal / Dark", "Table: Sculptural Glass"
    elif sat < 45:
        tone, rec = "Neutral Stone / Cream", "Table: Fluted Walnut"
    elif hue < 28 or hue >= 165:
        tone, rec = "Warm Terracotta / Amber", "Table: Sage Linen & Terracotta"
    elif 28 <= hue < 85:
        tone, rec = "Botanical / Olive", "Table: Amber Studio Drape"
    else:
        tone, rec = "Cool Indigo / Teal", "Table: Smoked Glass & Oak"

    return {
        "hex": hex_color,
        "tone": tone,
        "recommended_backdrop": rec,
    }


def _create_wooden_table_backdrop(width: int, height: int) -> Image.Image:
    """Generate a warm studio wall + oak wooden tabletop surface."""
    horizon = int(height * 0.62)
    canvas = np.zeros((height, width, 3), dtype=np.float32)

    # Soft warm plaster wall above horizon
    y_wall = np.linspace(0.0, 1.0, horizon, dtype=np.float32)[:, None, None]
    wall_top = np.array([244, 239, 232], dtype=np.float32)
    wall_bot = np.array([222, 213, 201], dtype=np.float32)
    canvas[:horizon] = wall_top * (1.0 - y_wall) + wall_bot * y_wall

    # Warm oak wood grain below horizon
    table_h = height - horizon
    y_idx = np.linspace(0.0, 1.0, table_h, dtype=np.float32)[:, None]
    x_idx = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    grain = (
        np.sin(y_idx * 42.0 + np.sin(x_idx * 6.0) * 1.8) * 0.5
        + np.sin(y_idx * 95.0 + x_idx * 3.0) * 0.3
        + np.cos(x_idx * 18.0 + y_idx * 12.0) * 0.2
    )
    base_wood = np.array([178, 134, 94], dtype=np.float32)
    depth_shade = 0.86 + 0.14 * y_idx[:, :, None]
    wood = (base_wood * depth_shade) + grain[:, :, None] * 14.0
    # Subtle horizon shadow line
    wood[: max(2, table_h // 25)] *= 0.88
    canvas[horizon:] = np.clip(wood, 0, 255)
    return Image.fromarray(canvas.astype(np.uint8), mode="RGB").convert("RGBA")


def _create_marble_tile_backdrop(width: int, height: int) -> Image.Image:
    """Generate a minimalist wall + Carrara veined marble tile surface."""
    horizon = int(height * 0.62)
    canvas = np.zeros((height, width, 3), dtype=np.float32)

    y_wall = np.linspace(0.0, 1.0, horizon, dtype=np.float32)[:, None, None]
    canvas[:horizon] = np.array([242, 240, 237], dtype=np.float32) * (1.0 - y_wall * 0.08)

    table_h = height - horizon
    y_idx = np.linspace(0.0, 1.0, table_h, dtype=np.float32)[:, None]
    x_idx = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    vein = np.abs(np.sin(x_idx * 7.5 + y_idx * 10.0 + np.sin(x_idx * 14.0) * 0.8))
    vein = np.power(1.0 - vein, 5.0)
    marble = np.full((table_h, width, 3), [243, 241, 238], dtype=np.float32)
    marble -= vein[:, :, None] * np.array([42, 44, 48], dtype=np.float32)
    # Subtle tile grout lines
    tile_x = max(1, width // 3)
    marble[:, ::tile_x] *= 0.93
    marble[: max(2, table_h // 28)] *= 0.90
    canvas[horizon:] = np.clip(marble, 0, 255)
    return Image.fromarray(canvas.astype(np.uint8), mode="RGB").convert("RGBA")


def _create_grass_backdrop(width: int, height: int) -> Image.Image:
    """Generate a sunlit botanical bokeh background + soft natural grass base."""
    horizon = int(height * 0.58)
    canvas = np.zeros((height, width, 3), dtype=np.float32)

    # Sunlit sage-cream sky bokeh
    y_wall = np.linspace(0.0, 1.0, horizon, dtype=np.float32)[:, None, None]
    sky_top = np.array([229, 235, 222], dtype=np.float32)
    sky_bot = np.array([196, 211, 182], dtype=np.float32)
    canvas[:horizon] = sky_top * (1.0 - y_wall) + sky_bot * y_wall

    # Procedural grass texture with gentle depth blur
    grass_h = height - horizon
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 1, (grass_h, width)).astype(np.float32)
    blades = cv2.GaussianBlur(noise, (3, 15), sigmaX=0.8, sigmaY=4.0)
    y_idx = np.linspace(0.0, 1.0, grass_h, dtype=np.float32)[:, None, None]
    base_grass = np.array([104, 142, 78], dtype=np.float32) * (0.85 + 0.25 * y_idx)
    grass = base_grass + blades[:, :, None] * np.array([22, 28, 16], dtype=np.float32)
    canvas[horizon:] = np.clip(grass, 0, 255)
    blurred = cv2.GaussianBlur(canvas.astype(np.uint8), (7, 7), 0)
    return Image.fromarray(blurred, mode="RGB").convert("RGBA")


TABLE_SCENES = {
    "Table: Fluted Walnut": {
        "file": "table_walnut_fluted.jpg",
        "surface_x": 0.50,
        "surface_y": 0.45,
        "max_h_ratio": 0.38,
        "max_w_ratio": 0.48,
        "crop_bottom": 0.0,
    },
    "Table: Smoked Glass & Oak": {
        "file": "table_smoked_glass.png",
        "surface_x": 0.50,
        "surface_y": 0.34,
        "max_h_ratio": 0.32,
        "max_w_ratio": 0.44,
        "crop_bottom": 0.0,
    },
    "Table: Sculptural Glass": {
        "file": "table_sculptural_glass.jpg",
        "surface_x": 0.50,
        "surface_y": 0.38,
        "max_h_ratio": 0.34,
        "max_w_ratio": 0.45,
        "crop_bottom": 0.0,
    },
    "Table: Sage Linen & Terracotta": {
        "file": "table_sage_terracotta.jpg",
        "surface_x": 0.50,
        "surface_y": 0.53,
        "max_h_ratio": 0.44,
        "max_w_ratio": 0.46,
        "crop_bottom": 0.0,
    },
    "Table: Crimson Velvet": {
        "file": "table_crimson_velvet.jpg",
        "surface_x": 0.50,
        "surface_y": 0.54,
        "max_h_ratio": 0.44,
        "max_w_ratio": 0.50,
        "crop_bottom": 0.0,
    },
    "Table: Amber Studio Drape": {
        "file": "table_amber_drape.jpg",
        "surface_x": 0.44,
        "surface_y": 0.84,
        "max_h_ratio": 0.62,
        "max_w_ratio": 0.56,
        "crop": (0.0, 0.0, 0.0, 0.11),
    },
    "Grass: Sunlit Meadow": {
        "file": "grass_sunlit_meadow.jpg",
        "surface_x": 0.50,
        "surface_y": 0.74,
        "max_h_ratio": 0.46,
        "max_w_ratio": 0.54,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Grass: Picnic Lawn": {
        "file": "grass_picnic_lawn.jpg",
        "surface_x": 0.56,
        "surface_y": 0.82,
        "max_h_ratio": 0.48,
        "max_w_ratio": 0.52,
        "crop": (0.04, 0.04, 0.04, 0.04),
    },
    "Grass: Mountain Deck": {
        "file": "grass_mountain_deck.jpg",
        "surface_x": 0.50,
        "surface_y": 0.84,
        "max_h_ratio": 0.50,
        "max_w_ratio": 0.54,
        "crop": (0.03, 0.01, 0.01, 0.03),
    },
    "Grass: Botanical Podium": {
        "file": "grass_botanical_podium.jpg",
        "surface_x": 0.50,
        "surface_y": 0.74,
        "max_h_ratio": 0.48,
        "max_w_ratio": 0.50,
        "crop": (0.10, 0.09, 0.10, 0.09),
    },
    "Grass: Tea Valley Stone": {
        "file": "grass_tea_valley_stone.jpg",
        "surface_x": 0.50,
        "surface_y": 0.71,
        "max_h_ratio": 0.46,
        "max_w_ratio": 0.50,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: Raw Travertine Slab": {
        "file": "marble_travertine_slab.jpg",
        "surface_x": 0.54,
        "surface_y": 0.74,
        "max_h_ratio": 0.48,
        "max_w_ratio": 0.52,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: Limestone Arch & Palm": {
        "file": "marble_limestone_palm.jpg",
        "surface_x": 0.50,
        "surface_y": 0.78,
        "max_h_ratio": 0.48,
        "max_w_ratio": 0.48,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: Dark Slate & Foliage": {
        "file": "marble_dark_slate.jpg",
        "surface_x": 0.50,
        "surface_y": 0.76,
        "max_h_ratio": 0.48,
        "max_w_ratio": 0.52,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: Crimson Arch Podium": {
        "file": "marble_crimson_arch.jpg",
        "surface_x": 0.50,
        "surface_y": 0.80,
        "max_h_ratio": 0.50,
        "max_w_ratio": 0.48,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: White Blossom Podium": {
        "file": "marble_white_blossom.jpg",
        "surface_x": 0.50,
        "surface_y": 0.70,
        "max_h_ratio": 0.46,
        "max_w_ratio": 0.48,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: Jade & Gold Vein": {
        "file": "marble_jade_gold.jpg",
        "surface_x": 0.50,
        "surface_y": 0.78,
        "max_h_ratio": 0.58,
        "max_w_ratio": 0.65,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Grass: Sunlit Meadow": {
        "file": "grass_sunlit_meadow.jpg",
        "surface_x": 0.50,
        "surface_y": 0.74,
        "max_h_ratio": 0.46,
        "max_w_ratio": 0.54,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Grass: Picnic Lawn": {
        "file": "grass_picnic_lawn.jpg",
        "surface_x": 0.56,
        "surface_y": 0.82,
        "max_h_ratio": 0.48,
        "max_w_ratio": 0.52,
        "crop": (0.04, 0.04, 0.04, 0.04),
    },
    "Grass: Mountain Deck": {
        "file": "grass_mountain_deck.jpg",
        "surface_x": 0.50,
        "surface_y": 0.84,
        "max_h_ratio": 0.50,
        "max_w_ratio": 0.54,
        "crop": (0.03, 0.01, 0.01, 0.03),
    },
    "Grass: Botanical Podium": {
        "file": "grass_botanical_podium.jpg",
        "surface_x": 0.50,
        "surface_y": 0.74,
        "max_h_ratio": 0.48,
        "max_w_ratio": 0.50,
        "crop": (0.10, 0.09, 0.10, 0.09),
    },
    "Grass: Tea Valley Stone": {
        "file": "grass_tea_valley_stone.jpg",
        "surface_x": 0.50,
        "surface_y": 0.71,
        "max_h_ratio": 0.46,
        "max_w_ratio": 0.50,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: Raw Travertine Slab": {
        "file": "marble_travertine_slab.jpg",
        "surface_x": 0.54,
        "surface_y": 0.74,
        "max_h_ratio": 0.48,
        "max_w_ratio": 0.52,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: Limestone Arch & Palm": {
        "file": "marble_limestone_palm.jpg",
        "surface_x": 0.50,
        "surface_y": 0.78,
        "max_h_ratio": 0.48,
        "max_w_ratio": 0.48,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: Dark Slate & Foliage": {
        "file": "marble_dark_slate.jpg",
        "surface_x": 0.50,
        "surface_y": 0.76,
        "max_h_ratio": 0.48,
        "max_w_ratio": 0.52,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: Crimson Arch Podium": {
        "file": "marble_crimson_arch.jpg",
        "surface_x": 0.50,
        "surface_y": 0.80,
        "max_h_ratio": 0.50,
        "max_w_ratio": 0.48,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: White Blossom Podium": {
        "file": "marble_white_blossom.jpg",
        "surface_x": 0.50,
        "surface_y": 0.70,
        "max_h_ratio": 0.46,
        "max_w_ratio": 0.48,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
    "Marble: Jade & Gold Vein": {
        "file": "marble_jade_gold.jpg",
        "surface_x": 0.50,
        "surface_y": 0.78,
        "max_h_ratio": 0.58,
        "max_w_ratio": 0.65,
        "crop": (0.0, 0.0, 0.0, 0.0),
    },
}


def _load_cropped_scene(scene_name: str) -> Image.Image:
    spec = TABLE_SCENES[scene_name]
    backdrop_path = Path(__file__).resolve().parent.parent / "assets" / "backdrops" / spec["file"]
    img = Image.open(backdrop_path).convert("RGBA")
    cl, ct, cr, cb = spec.get("crop", (0.0, 0.0, 0.0, spec.get("crop_bottom", 0.0)))
    if cl or ct or cr or cb:
        x1 = int(img.width * cl)
        y1 = int(img.height * ct)
        x2 = max(x1 + 10, int(img.width * (1.0 - cr)))
        y2 = max(y1 + 10, int(img.height * (1.0 - cb)))
        img = img.crop((x1, y1, x2, y2))
    return img


def _load_table_backdrop(scene_name: str, width: int, height: int) -> Image.Image:
    img = _load_cropped_scene(scene_name)
    return ImageOps.fit(img, (width, height), method=Image.Resampling.LANCZOS)


def _place_on_table_scene(fg_rgba: Image.Image, scene_name: str, add_shadow: bool = True) -> Image.Image:
    """Scale and anchor a product cutout onto a curated table or grass scene photograph."""
    spec = TABLE_SCENES[scene_name]
    raw_bg = _load_cropped_scene(scene_name)

    # Render at crisp studio resolution (900px max side) matching the table aspect ratio
    scale = min(1.0, 900.0 / max(raw_bg.width, raw_bg.height))
    canvas_w = max(200, int(round(raw_bg.width * scale)))
    canvas_h = max(200, int(round(raw_bg.height * scale)))
    bg = raw_bg.resize((canvas_w, canvas_h), Image.Resampling.LANCZOS)

    alpha = fg_rgba.split()[3]
    bbox = alpha.getbbox()
    trimmed = fg_rgba.crop(bbox) if bbox else fg_rgba

    max_pw = max(40, int(canvas_w * spec["max_w_ratio"]))
    max_ph = max(40, int(canvas_h * spec["max_h_ratio"]))
    trimmed.thumbnail((max_pw, max_ph), Image.Resampling.LANCZOS)

    anchor_x = int(canvas_w * spec["surface_x"])
    anchor_y = int(canvas_h * spec["surface_y"])
    paste_x = max(0, min(canvas_w - trimmed.width, anchor_x - trimmed.width // 2))
    paste_y = max(8, anchor_y - trimmed.height)

    if add_shadow:
        # Soft elliptical contact shadow right beneath the item's base on the table
        base_w = max(24, int(trimmed.width * 0.72))
        base_h = max(10, int(trimmed.height * 0.12))
        contact = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        cdraw = ImageDraw.Draw(contact)
        cx = paste_x + trimmed.width // 2
        cy = paste_y + trimmed.height
        cdraw.ellipse(
            [cx - base_w // 2, max(0, cy - base_h // 2), cx + base_w // 2, min(canvas_h, cy + base_h // 2)],
            fill=(20, 15, 10, 130),
        )
        contact = contact.filter(ImageFilter.GaussianBlur(radius=max(6, base_h // 2)))
        bg.paste(contact, (0, 0), contact)

    bg.paste(trimmed, (paste_x, paste_y), trimmed)
    return bg


def _build_backdrop_canvas(
    width: int,
    height: int,
    backdrop_type: str,
    custom_color: str = "#FFFFFF",
    fg_rgba: Image.Image | None = None,
) -> Image.Image:
    resolved = backdrop_type
    if backdrop_type == "Auto (Colour-Matched)" and fg_rgba is not None:
        resolved = analyze_product_color(fg_rgba)["recommended_backdrop"]

    if resolved in TABLE_SCENES:
        return _load_table_backdrop(resolved, width, height)
    if resolved == "Transparent":
        return Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if resolved == "Pure White":
        return Image.new("RGBA", (width, height), (255, 255, 255, 255))
    if resolved == "Warm Cream":
        return Image.new("RGBA", (width, height), (245, 239, 230, 255))
    if resolved == "Soft Studio Gradient":
        return _create_studio_gradient(width, height)
    if resolved == "Wooden Table":
        return _create_wooden_table_backdrop(width, height)
    if resolved == "Marble Tile":
        return _create_marble_tile_backdrop(width, height)
    if resolved == "Natural Grass":
        return _create_grass_backdrop(width, height)

    r, g, b = _hex_to_rgb(custom_color)
    return Image.new("RGBA", (width, height), (r, g, b, 255))


def apply_backdrop(
    rgba_image: Image.Image,
    backdrop_type: str = "Transparent",
    custom_color: str = "#FFFFFF",
    add_shadow: bool = True,
) -> Image.Image:
    """Place an RGBA cutout onto a studio or surface backdrop with grounded shadows."""
    fg = rgba_image.convert("RGBA")
    if backdrop_type == "Transparent":
        return fg
    resolved = backdrop_type
    if backdrop_type == "Auto (Colour-Matched)":
        resolved = analyze_product_color(fg)["recommended_backdrop"]
    if resolved in TABLE_SCENES:
        return _place_on_table_scene(fg, resolved, add_shadow=add_shadow)

    width, height = fg.size
    bg = _build_backdrop_canvas(width, height, backdrop_type, custom_color, fg_rgba=fg)

    if add_shadow:
        alpha = fg.split()[3]
        shadow_alpha = alpha.point(lambda p: int(p * 0.34))
        shadow = Image.new("RGBA", (width, height), (30, 25, 20, 0))
        shadow.putalpha(shadow_alpha)
        blur_radius = max(4, min(width, height) // 40)
        offset_x = max(4, width // 80)
        offset_y = max(6, height // 50)
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=blur_radius))
        bg.paste(shadow, (offset_x, offset_y), shadow)

        # Grounded contact shadow at the product's base for surface scenes
        alpha_arr = np.array(alpha)
        ys, xs = np.where(alpha_arr > 128)
        if len(xs) > 0:
            x1, x2 = int(xs.min()), int(xs.max())
            y2 = int(ys.max())
            base_w = max(12, int((x2 - x1) * 0.72))
            base_h = max(6, height // 24)
            cx = (x1 + x2) // 2
            contact = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            cdraw = ImageDraw.Draw(contact)
            cdraw.ellipse(
                [cx - base_w // 2, max(0, y2 - base_h // 2), cx + base_w // 2, min(height, y2 + base_h // 2)],
                fill=(25, 20, 15, 110),
            )
            contact = contact.filter(ImageFilter.GaussianBlur(radius=max(4, base_h // 2)))
            bg.paste(contact, (0, 0), contact)

    bg.paste(fg, (0, 0), fg)
    return bg


def frame_aspect_ratio(
    image: Image.Image,
    ratio_label: str = "Original",
    backdrop_type: str = "Transparent",
    custom_color: str = "#FFFFFF",
) -> Image.Image:
    """Fit and center the product image onto a target advertisement aspect ratio."""
    target_size = ASPECT_RATIOS.get(ratio_label)
    if not target_size:
        return image

    target_w, target_h = target_size
    src = image.convert("RGBA")
    canvas = _build_backdrop_canvas(target_w, target_h, backdrop_type, custom_color, fg_rgba=src)

    inner_w = int(target_w * 0.88)
    inner_h = int(target_h * 0.88)
    src.thumbnail((inner_w, inner_h), Image.Resampling.LANCZOS)
    paste_x = (target_w - src.width) // 2
    paste_y = (target_h - src.height) // 2
    canvas.paste(src, (paste_x, paste_y), src)
    return canvas


def _load_font(size: int):
    font_candidates = (
        "arialbd.ttf",
        "arial.ttf",
        "DejaVuSans-Bold.ttf",
        "DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    )
    for font_name in font_candidates:
        try:
            return ImageFont.truetype(font_name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


AD_TEMPLATES = [
    "Minimalist Price Tag",
    "Instagram Story Card",
    "WhatsApp Catalogue Tile",
]


def create_promo_card(
    image: Image.Image,
    product_name: str,
    price: float,
    category: str,
    artisan_name: str,
    template: str = "Minimalist Price Tag",
    contact_handle: str = "",
) -> Image.Image:
    """Render an advertisement card in one of the curated social/marketplace templates."""
    base = image.convert("RGB")
    width, height = base.size
    title_text = product_name.strip() or "Handcrafted Artisan Product"
    price_text = f"INR {price:,.0f}" if price > 0 else "Handcrafted"
    subtitle_parts = [category]
    if artisan_name.strip():
        subtitle_parts.append(f"By {artisan_name.strip()}")
    if contact_handle.strip():
        subtitle_parts.append(contact_handle.strip())
    subtitle_text = "  •  ".join(subtitle_parts)

    if template == "Instagram Story Card":
        pad = max(24, int(width * 0.06))
        top_h = max(72, int(height * 0.14))
        bot_h = max(110, int(height * 0.22))
        card = Image.new("RGB", (width + pad * 2, height + top_h + bot_h), (244, 239, 233))
        card.paste(base, (pad, top_h))
        draw = ImageDraw.Draw(card)
        kicker_font = _load_font(max(13, int(top_h * 0.24)))
        title_font = _load_font(max(20, int(bot_h * 0.26)))
        sub_font = _load_font(max(14, int(bot_h * 0.17)))

        kicker = f"ARTISAN ATELIER  •  {category.upper()}"
        draw.text((pad, int(top_h * 0.38)), kicker, fill=(139, 109, 92), font=kicker_font)
        draw.text((pad, top_h + height + int(bot_h * 0.22)), title_text, fill=(44, 42, 40), font=title_font)
        draw.text((pad, top_h + height + int(bot_h * 0.56)), subtitle_text, fill=(122, 116, 110), font=sub_font)
        price_bbox = draw.textbbox((0, 0), price_text, font=title_font)
        price_w = price_bbox[2] - price_bbox[0]
        draw.text((width + pad - price_w, top_h + height + int(bot_h * 0.22)), price_text, fill=(139, 109, 92), font=title_font)
        return card

    if template == "WhatsApp Catalogue Tile":
        footer_h = max(105, int(height * 0.22))
        card = Image.new("RGB", (width, height + footer_h), (255, 255, 255))
        card.paste(base, (0, 0))
        draw = ImageDraw.Draw(card)
        draw.rectangle([(0, height), (width, height + footer_h)], fill=(139, 109, 92))
        pad_x = max(20, int(width * 0.04))
        title_font = _load_font(max(19, int(footer_h * 0.28)))
        sub_font = _load_font(max(13, int(footer_h * 0.18)))
        draw.text((pad_x, height + int(footer_h * 0.18)), title_text, fill=(255, 250, 244), font=title_font)
        draw.text((pad_x, height + int(footer_h * 0.56)), subtitle_text, fill=(244, 234, 224), font=sub_font)
        price_bbox = draw.textbbox((0, 0), price_text, font=title_font)
        price_w = price_bbox[2] - price_bbox[0]
        badge_x1 = width - pad_x - price_w - 22
        badge_y1 = height + int(footer_h * 0.20)
        draw.rounded_rectangle([(badge_x1, badge_y1), (width - pad_x, badge_y1 + int(footer_h * 0.44))], radius=16, fill=(44, 42, 40))
        draw.text((badge_x1 + 11, badge_y1 + 6), price_text, fill=(244, 239, 233), font=title_font)
        return card

    # Default: Minimalist Price Tag
    footer_h = max(90, int(height * 0.18))
    card = Image.new("RGB", (width, height + footer_h), (250, 247, 242))
    card.paste(base, (0, 0))

    draw = ImageDraw.Draw(card)
    draw.rectangle([(0, height), (width, height + footer_h)], fill=(44, 42, 40))

    pad_x = max(20, int(width * 0.04))
    title_font = _load_font(max(18, int(footer_h * 0.28)))
    sub_font = _load_font(max(13, int(footer_h * 0.18)))

    draw.text((pad_x, height + int(footer_h * 0.18)), title_text, fill=(255, 250, 244), font=title_font)
    draw.text((pad_x, height + int(footer_h * 0.58)), subtitle_text, fill=(214, 199, 184), font=sub_font)

    price_bbox = draw.textbbox((0, 0), price_text, font=title_font)
    price_w = price_bbox[2] - price_bbox[0]
    draw.text(
        (width - pad_x - price_w, height + int(footer_h * 0.28)),
        price_text,
        fill=(244, 185, 106),
        font=title_font,
    )
    return card


def image_to_png_bytes(pil_image: Image.Image) -> bytes:
    buffer = BytesIO()
    pil_image.save(buffer, format="PNG")
    return buffer.getvalue()
