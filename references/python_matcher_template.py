from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


FONT_CANDIDATES = (
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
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
class WindowBounds:
    title: str
    left: int
    top: int
    width: int
    height: int


@dataclass(frozen=True)
class CaptureContext:
    screenshot_path: Path
    window: WindowBounds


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


def enable_windows_dpi_awareness() -> None:
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def find_target_window(
    title_keywords: tuple[str, ...] | list[str],
    *,
    exact_title: str | None = None,
    exclude_keywords: tuple[str, ...] | list[str] = (),
    activate: bool = True,
    settle_seconds: float = 1.0,
) -> WindowBounds | None:
    if sys.platform.startswith("win"):
        return _find_windows_target_window(
            title_keywords,
            exact_title=exact_title,
            exclude_keywords=exclude_keywords,
            activate=activate,
            settle_seconds=settle_seconds,
        )
    if sys.platform == "darwin":
        return _find_macos_target_window(
            title_keywords,
            exact_title=exact_title,
            exclude_keywords=exclude_keywords,
            activate=activate,
            settle_seconds=settle_seconds,
        )
    return None


def _find_windows_target_window(
    title_keywords: tuple[str, ...] | list[str],
    *,
    exact_title: str | None,
    exclude_keywords: tuple[str, ...] | list[str],
    activate: bool,
    settle_seconds: float,
) -> WindowBounds | None:
    try:
        import pygetwindow as gw
    except ImportError as exc:
        raise RuntimeError("Windows window capture needs: pip install pygetwindow pyautogui") from exc

    raw_windows = []
    if exact_title:
        raw_windows.extend(gw.getWindowsWithTitle(exact_title))
    else:
        for keyword in title_keywords:
            raw_windows.extend(gw.getWindowsWithTitle(keyword))

    seen: set[object] = set()
    candidates = []
    for window in raw_windows:
        window_id = getattr(window, "_hWnd", id(window))
        if window_id in seen:
            continue
        seen.add(window_id)

        title = window.title or ""
        if exact_title and title != exact_title:
            continue
        if not exact_title and not any(keyword in title for keyword in title_keywords):
            continue
        if any(keyword in title for keyword in exclude_keywords):
            continue
        if window.width <= 0 or window.height <= 0:
            continue
        candidates.append(window)

    if not candidates:
        return None

    window = max(candidates, key=lambda item: item.width * item.height)
    if window.isMinimized:
        window.restore()
    if activate:
        try:
            window.activate()
        except Exception:
            pass
        time.sleep(settle_seconds)

    return WindowBounds(
        title=window.title,
        left=int(window.left),
        top=int(window.top),
        width=int(window.width),
        height=int(window.height),
    )


def _find_macos_target_window(
    title_keywords: tuple[str, ...] | list[str],
    *,
    exact_title: str | None,
    exclude_keywords: tuple[str, ...] | list[str],
    activate: bool,
    settle_seconds: float,
) -> WindowBounds | None:
    rows = _list_macos_windows()
    candidates = []
    for row in rows:
        app_name, title, left, top, width, height = row
        searchable_title = f"{app_name} {title}"
        if exact_title and title != exact_title and app_name != exact_title:
            continue
        if not exact_title and not any(keyword in searchable_title for keyword in title_keywords):
            continue
        if any(keyword in searchable_title for keyword in exclude_keywords):
            continue
        if width <= 0 or height <= 0:
            continue
        candidates.append(row)

    if not candidates:
        return None

    app_name, title, left, top, width, height = max(candidates, key=lambda item: item[4] * item[5])
    if activate:
        subprocess.run(
            ["osascript", "-e", f'tell application "{app_name}" to activate'],
            capture_output=True,
            text=True,
            check=False,
        )
        time.sleep(settle_seconds)

    return WindowBounds(
        title=title or app_name,
        left=left,
        top=top,
        width=width,
        height=height,
    )


def _list_macos_windows() -> list[tuple[str, str, int, int, int, int]]:
    script = r'''
tell application "System Events"
    set output to ""
    repeat with proc in application processes
        if background only of proc is false then
            set procName to name of proc
            repeat with win in windows of proc
                try
                    set winName to name of win
                    set winPosition to position of win
                    set winSize to size of win
                    set output to output & procName & tab & winName & tab & (item 1 of winPosition as text) & tab & (item 2 of winPosition as text) & tab & (item 1 of winSize as text) & tab & (item 2 of winSize as text) & linefeed
                end try
            end repeat
        end if
    end repeat
    return output
end tell
'''
    proc = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"macOS window enumeration failed: {proc.stderr.strip()}")

    rows = []
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) != 6:
            continue
        try:
            rows.append((parts[0], parts[1], int(parts[2]), int(parts[3]), int(parts[4]), int(parts[5])))
        except ValueError:
            continue
    return rows


def _capture_pyautogui_region(output_path: Path, window: WindowBounds) -> Path:
    try:
        import pyautogui
    except ImportError as exc:
        raise RuntimeError("Window screenshot capture needs: pip install pyautogui") from exc

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image = pyautogui.screenshot(region=(window.left, window.top, window.width, window.height))
    image.save(output_path)
    return output_path


def capture_window_screenshot(output_path: Path, window: WindowBounds) -> Path:
    if sys.platform == "darwin":
        output_path.parent.mkdir(parents=True, exist_ok=True)
        region = f"{window.left},{window.top},{window.width},{window.height}"
        proc = subprocess.run(["screencapture", "-x", "-R", region, str(output_path)], capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"macOS window screenshot failed: {proc.stderr.strip()}")
        return output_path

    return _capture_pyautogui_region(output_path, window)


def capture_for_matching(
    output_path: Path,
    *,
    window_title_keywords: tuple[str, ...] | list[str] = (),
    exact_window_title: str | None = None,
    exclude_window_keywords: tuple[str, ...] | list[str] = (),
) -> CaptureContext:
    if not (window_title_keywords or exact_window_title):
        raise RuntimeError("window capture needs window_title_keywords or exact_window_title")
    if not (sys.platform.startswith("win") or sys.platform == "darwin"):
        raise RuntimeError(f"window capture is only implemented for Windows/macOS: {sys.platform}")

    enable_windows_dpi_awareness()
    window = find_target_window(
        window_title_keywords,
        exact_title=exact_window_title,
        exclude_keywords=exclude_window_keywords,
    )
    if window is None:
        expected = exact_window_title or ", ".join(window_title_keywords)
        raise RuntimeError(f"target window not found: {expected}")

    return CaptureContext(capture_window_screenshot(output_path, window), window)


def screen_point_from_window_match(
    result: MatchResult,
    window: WindowBounds,
    *,
    offset_x: int = 0,
    offset_y: int = 0,
) -> tuple[int, int]:
    return window.left + result.center_x + offset_x, window.top + result.center_y + offset_y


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
