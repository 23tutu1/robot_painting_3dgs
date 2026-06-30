#!/usr/bin/env python3
"""Create a short-segment robotic painting simulation from real GS channels."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHANNEL_DIR = PROJECT_ROOT / "outputs" / "gs_render"
PAINT_DIR = PROJECT_ROOT / "outputs" / "painting"
FIGURE_DIR = PROJECT_ROOT / "outputs" / "figures"


@dataclass
class Stroke:
    start: tuple[int, int]
    end: tuple[int, int]
    color: tuple[int, int, int]
    width: int
    layer: int
    score: float


PALETTE_RGB = [
    (0, 0, 0),
    (110, 110, 110),
    (190, 45, 40),
    (230, 190, 45),
    (45, 85, 175),
    (120, 75, 45),
    (45, 125, 70),
]


def load_channels():
    import cv2
    import numpy as np

    required = ("rgb.png", "depth.npy", "normal.png", "mask.png")
    missing = [name for name in required if not (CHANNEL_DIR / name).is_file()]
    if missing:
        raise FileNotFoundError("Missing real GS channels: " + ", ".join(missing))

    rgb = cv2.cvtColor(
        cv2.imread(str(CHANNEL_DIR / "rgb.png")), cv2.COLOR_BGR2RGB
    )
    depth = np.load(CHANNEL_DIR / "depth.npy", allow_pickle=False).squeeze()
    normal = cv2.cvtColor(
        cv2.imread(str(CHANNEL_DIR / "normal.png")), cv2.COLOR_BGR2RGB
    )
    mask = cv2.imread(str(CHANNEL_DIR / "mask.png"), cv2.IMREAD_GRAYSCALE) > 0
    if rgb is None or normal is None or mask is None:
        raise ValueError("One or more channel images cannot be decoded.")
    if rgb.shape[:2] != depth.shape[:2] or rgb.shape[:2] != normal.shape[:2]:
        raise ValueError("RGB, depth, normal, and mask must have matching dimensions.")
    return rgb, depth.astype("float32"), normal, mask


def quantize(rgb, mask):
    import numpy as np

    palette = np.asarray(PALETTE_RGB, dtype=np.float32)
    pixels = rgb.astype(np.float32)
    distances = ((pixels[:, :, None, :] - palette[None, None, :, :]) ** 2).sum(3)
    labels = distances.argmin(2)
    target = palette[labels].astype(np.uint8)
    target[~mask] = 255
    return target, labels


def geometry_importance(depth, normal, mask):
    import cv2
    import numpy as np

    valid_depth = np.where(mask & np.isfinite(depth), depth, 0)
    scale = np.percentile(valid_depth[mask], 95) - np.percentile(
        valid_depth[mask], 5
    )
    depth_norm = valid_depth / max(float(scale), 1e-6)
    depth_edge = cv2.magnitude(
        cv2.Sobel(depth_norm, cv2.CV_32F, 1, 0),
        cv2.Sobel(depth_norm, cv2.CV_32F, 0, 1),
    )
    normal_float = normal.astype(np.float32) / 127.5 - 1.0
    normal_var = sum(
        cv2.magnitude(
            cv2.Sobel(normal_float[:, :, channel], cv2.CV_32F, 1, 0),
            cv2.Sobel(normal_float[:, :, channel], cv2.CV_32F, 0, 1),
        )
        for channel in range(3)
    )
    boundary = cv2.morphologyEx(
        mask.astype(np.uint8) * 255,
        cv2.MORPH_GRADIENT,
        np.ones((3, 3), np.uint8),
    ).astype(np.float32) / 255.0

    def robust_normalize(value):
        high = np.percentile(value[mask], 95)
        return np.clip(value / max(float(high), 1e-6), 0, 1)

    importance = (
        0.4 * robust_normalize(depth_edge)
        + 0.35 * robust_normalize(normal_var)
        + 0.25 * boundary
    )
    importance[~mask] = 0
    return importance


def make_strokes(target, labels, importance, mask, spacing: int):
    import cv2
    import numpy as np

    height, width = mask.shape
    gray = cv2.cvtColor(target, cv2.COLOR_RGB2GRAY)
    outline = cv2.Canny(gray, 50, 130) > 0
    strokes: list[Stroke] = []

    for y in range(spacing // 2, height, spacing):
        for x in range(spacing // 2, width, spacing):
            if not mask[y, x]:
                continue
            color = PALETTE_RGB[int(labels[y, x])]
            score = float(importance[y, x])
            if outline[y, x] or score > 0.75:
                layer, angle, length, stroke_color = 0, 0.0, spacing, PALETTE_RGB[0]
            elif score < 0.2:
                layer, angle, length, stroke_color = 1, 0.0, spacing + 4, color
            elif gray[y, x] < 100:
                layer, angle, length, stroke_color = 2, -0.65, spacing, color
            elif score > 0.45:
                layer, angle, length, stroke_color = 3, 0.65, spacing, color
            else:
                layer, angle, length, stroke_color = 4, -0.25, spacing // 2, color
            dx = int(np.cos(angle) * length / 2)
            dy = int(np.sin(angle) * length / 2)
            start = (max(0, x - dx), max(0, y - dy))
            end = (min(width - 1, x + dx), min(height - 1, y + dy))
            strokes.append(Stroke(start, end, stroke_color, 2, layer, score))

    strokes.sort(key=lambda stroke: (stroke.layer, -stroke.score))
    return strokes


def render_strokes(strokes, shape, count=None):
    import cv2
    import numpy as np

    canvas = np.full((*shape, 3), 255, dtype=np.uint8)
    for stroke in strokes[:count]:
        cv2.line(
            canvas,
            stroke.start,
            stroke.end,
            stroke.color,
            stroke.width,
            cv2.LINE_AA,
        )
    return canvas


def save_rgb(path, image):
    import cv2

    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), cv2.cvtColor(image, cv2.COLOR_RGB2BGR))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stroke-spacing", type=int, default=9)
    parser.add_argument("--max-strokes", type=int, default=12000)
    args = parser.parse_args()

    try:
        import cv2
        import numpy as np

        rgb, depth, normal, mask = load_channels()
    except (ImportError, FileNotFoundError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    target, labels = quantize(rgb, mask)
    importance = geometry_importance(depth, normal, mask)
    strokes = make_strokes(target, labels, importance, mask, args.stroke_spacing)
    strokes = strokes[: args.max_strokes]
    final = render_strokes(strokes, mask.shape)

    PAINT_DIR.mkdir(parents=True, exist_ok=True)
    progress_dir = PAINT_DIR / "progress"
    save_rgb(PAINT_DIR / "palette_target.png", target)
    save_rgb(
        PAINT_DIR / "geometry_importance.png",
        np.repeat((importance * 255).astype(np.uint8)[:, :, None], 3, axis=2),
    )
    save_rgb(
        PAINT_DIR / "candidate_strokes.png",
        render_strokes(strokes, mask.shape, min(len(strokes), 2500)),
    )
    save_rgb(PAINT_DIR / "selected_strokes.png", final)
    save_rgb(PAINT_DIR / "final_robotic_painting.png", final)

    for percent in (0, 25, 50, 75, 100):
        count = round(len(strokes) * percent / 100)
        save_rgb(
            progress_dir / f"progress_{percent:03d}.png",
            render_strokes(strokes, mask.shape, count),
        )

    panels = [rgb, target]
    importance_rgb = cv2.applyColorMap(
        (importance * 255).astype(np.uint8), cv2.COLORMAP_INFERNO
    )
    panels.extend([cv2.cvtColor(importance_rgb, cv2.COLOR_BGR2RGB), final])
    figure = np.concatenate(panels, axis=1)
    save_rgb(FIGURE_DIR / "basic_3dgs_robot_painting_result.png", figure)
    print(f"Generated {len(strokes)} ordered short-segment strokes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
