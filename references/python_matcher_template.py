from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


FONT_CANDIDATES = (
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
)


@dataclass(frozen=True)
class MatchRegion:
    x1: int
    y1: int
    x2: int
    y2: int


@dataclass(frozen=True)
class MatchResult:
    template_path: Path
    score: float
    center_x: int
    center_y: int
    top_left_x: int
    top_left_y: int
    width: int
    height: int
    region: MatchRegion | None = None


def create_run_dirs(debug_root: Path) -> dict[str, Path]:
    run_root = debug_root / datetime.now().strftime("%Y%m%d_%H%M%S")
    run_root.mkdir(parents=True, exist_ok=True)
    return {"run_root": run_root}


def make_region(width: int, height: int, *, x1: float, y1: float, x2: float, y2: float) -> MatchRegion:
    return MatchRegion(
        x1=max(0, int(width * x1)),
        y1=max(0, int(height * y1)),
        x2=min(width, int(width * x2)),
        y2=min(height, int(height * y2)),
    )


def image_size(image_path: Path) -> tuple[int, int]:
    image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"cannot read image: {image_path}")
    height, width = image.shape[:2]
    return width, height


def find_template(
    screenshot_path: Path,
    template_path: Path,
    *,
    threshold: float,
    region: MatchRegion | None = None,
) -> MatchResult | None:
    screenshot = cv2.imread(str(screenshot_path), cv2.IMREAD_COLOR)
    template = cv2.imread(str(template_path), cv2.IMREAD_COLOR)
    if screenshot is None:
        raise RuntimeError(f"cannot read screenshot: {screenshot_path}")
    if template is None:
        raise RuntimeError(f"cannot read template: {template_path}")

    haystack = screenshot
    offset_x = 0
    offset_y = 0
    if region is not None:
        haystack = screenshot[region.y1 : region.y2, region.x1 : region.x2]
        offset_x = region.x1
        offset_y = region.y1

    result = cv2.matchTemplate(haystack, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    if max_val < threshold:
        return None

    height, width = template.shape[:2]
    top_left_x = max_loc[0] + offset_x
    top_left_y = max_loc[1] + offset_y
    return MatchResult(
        template_path=template_path,
        score=float(max_val),
        center_x=top_left_x + width // 2,
        center_y=top_left_y + height // 2,
        top_left_x=top_left_x,
        top_left_y=top_left_y,
        width=width,
        height=height,
        region=region,
    )


def best_template_score(
    screenshot_path: Path,
    template_path: Path,
    *,
    region: MatchRegion | None = None,
) -> MatchResult:
    screenshot = cv2.imread(str(screenshot_path), cv2.IMREAD_COLOR)
    template = cv2.imread(str(template_path), cv2.IMREAD_COLOR)
    if screenshot is None:
        raise RuntimeError(f"cannot read screenshot: {screenshot_path}")
    if template is None:
        raise RuntimeError(f"cannot read template: {template_path}")

    haystack = screenshot
    offset_x = 0
    offset_y = 0
    if region is not None:
        haystack = screenshot[region.y1 : region.y2, region.x1 : region.x2]
        offset_x = region.x1
        offset_y = region.y1
    if template.shape[0] > haystack.shape[0] or template.shape[1] > haystack.shape[1]:
        return MatchResult(template_path, -1.0, 0, 0, 0, 0, template.shape[1], template.shape[0], region)

    result = cv2.matchTemplate(haystack, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    height, width = template.shape[:2]
    top_left_x = max_loc[0] + offset_x
    top_left_y = max_loc[1] + offset_y
    return MatchResult(
        template_path=template_path,
        score=float(max_val),
        center_x=top_left_x + width // 2,
        center_y=top_left_y + height // 2,
        top_left_x=top_left_x,
        top_left_y=top_left_y,
        width=width,
        height=height,
        region=region,
    )


def save_match_debug_image(
    screenshot_path: Path,
    result: MatchResult,
    output_path: Path | None = None,
) -> None:
    if output_path is None:
        output_path = screenshot_path
    screenshot = cv2.imread(str(screenshot_path), cv2.IMREAD_COLOR)
    template = cv2.imread(str(result.template_path), cv2.IMREAD_COLOR)
    if screenshot is None:
        raise RuntimeError(f"cannot read screenshot: {screenshot_path}")
    if template is None:
        raise RuntimeError(f"cannot read template: {result.template_path}")

    top_left = (result.top_left_x, result.top_left_y)
    bottom_right = (result.top_left_x + result.width, result.top_left_y + result.height)
    cv2.rectangle(screenshot, top_left, bottom_right, (0, 0, 255), 3)
    cv2.circle(screenshot, (result.center_x, result.center_y), 12, (0, 0, 255), -1)
    _draw_text(
        screenshot,
        f"{result.template_path.name} score={result.score:.3f} center=({result.center_x},{result.center_y})",
        result.top_left_x,
        max(8, result.top_left_y - 42),
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_path), screenshot)


def save_no_match_debug_image(
    screenshot_path: Path,
    template_path: Path,
    output_path: Path | None = None,
    *,
    region: MatchRegion | None,
    best_match: MatchResult,
    threshold: float,
) -> None:
    if output_path is None:
        output_path = screenshot_path
    screenshot = cv2.imread(str(screenshot_path), cv2.IMREAD_COLOR)
    template = cv2.imread(str(template_path), cv2.IMREAD_COLOR)
    if screenshot is None:
        raise RuntimeError(f"cannot read screenshot: {screenshot_path}")
    if template is None:
        raise RuntimeError(f"cannot read template: {template_path}")

    if region is not None:
        cv2.rectangle(screenshot, (region.x1, region.y1), (region.x2, region.y2), (0, 165, 255), 1)
    _draw_text(
        screenshot,
        f"未找到 {template_path.name} best_score={best_match.score:.3f} threshold={threshold:.3f}",
        30,
        40,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_path), screenshot)


def _draw_text(image: np.ndarray, text: str, x: int, y: int) -> None:
    font = _load_font(34)
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    pil_image = Image.fromarray(rgb)
    draw = ImageDraw.Draw(pil_image)
    draw.text((x, y), text, font=font, fill=(255, 0, 0), stroke_width=2, stroke_fill=(255, 255, 255))
    image[:] = cv2.cvtColor(np.asarray(pil_image), cv2.COLOR_RGB2BGR)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for font_path in FONT_CANDIDATES:
        if Path(font_path).exists():
            return ImageFont.truetype(font_path, size)
    return ImageFont.load_default()
