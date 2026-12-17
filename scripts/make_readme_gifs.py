"""Regenerate the animated README GIFs in docs/assets/.

Requires Pillow (in requirements-dev.txt):
    python scripts/make_readme_gifs.py

Numbers shown come from the seeded demo: 10,000 transactions, schema
primary_key=user_id / timestamp_columns=[created_at], and 357 outlier
values flagged in `amount` by the 3xIQR rule. Re-run the demo and update
these if the demo data ever changes.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs" / "assets"

BG = (13, 17, 23)
PANEL = (22, 27, 34)
BORDER = (48, 54, 61)
TEXT = (230, 237, 243)
MUTED = (139, 148, 158)
ACCENT = (88, 166, 255)
GREEN = (63, 185, 80)
AMBER = (210, 153, 34)

FONT_DIRS = [Path("/usr/share/fonts/truetype/dejavu")]


def font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    name = (
        "DejaVuSansMono-Bold.ttf" if mono and bold
        else "DejaVuSansMono.ttf" if mono
        else "DejaVuSans-Bold.ttf" if bold
        else "DejaVuSans.ttf"
    )
    for directory in FONT_DIRS:
        path = directory / name
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def rounded(draw, box, fill, outline, width=2, radius=14):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def centered(draw, cx, y, text, fnt, fill=TEXT):
    bbox = draw.textbbox((0, 0), text, font=fnt)
    draw.text((cx - (bbox[2] - bbox[0]) / 2, y), text, font=fnt, fill=fill)


def arrow(draw, x1, y, x2, color):
    draw.line([(x1, y), (x2 - 8, y)], fill=color, width=3)
    draw.polygon([(x2, y), (x2 - 10, y - 6), (x2 - 10, y + 6)], fill=color)


STAGES = [
    ("Load", ["CSV / JSON /", "Parquet / API"]),
    ("Detect schema", ["Claude, or", "heuristics"]),
    ("Transform", ["timestamps, trim,", "stable row hash"]),
    ("Detect anomalies", ["IQR outliers,", "null checks"]),
    ("Explain", ["Claude, or", "count summary"]),
]
CAPTIONS = [
    "Demo input: 10,000 seeded synthetic transactions",
    "primary_key = user_id    timestamp_columns = [created_at]",
    "Strings trimmed, timestamps parsed, _row_hash stable across runs",
    "357 outlier values flagged in 'amount' (3xIQR rule)",
    "No key? You still get: \"Found 357 outlier values in 'amount'...\"",
]


def how_it_works_frame(active: int) -> Image.Image:
    img = Image.new("RGB", (900, 400), BG)
    draw = ImageDraw.Draw(img)
    centered(draw, 450, 26, "How it works", font(30, bold=True))
    centered(draw, 450, 66, "LLM-assisted ETL, with a deterministic fallback at every AI step",
             font(17), MUTED)
    box_w, box_h, gap, top = 156, 130, 22, 130
    x = (900 - (5 * box_w + 4 * gap)) // 2
    for i, (title, lines) in enumerate(STAGES):
        bx = x + i * (box_w + gap)
        is_active = i == active
        done = i < active
        outline = ACCENT if is_active else GREEN if done else BORDER
        rounded(draw, (bx, top, bx + box_w, top + box_h),
                (28, 38, 54) if is_active else PANEL, outline,
                width=3 if is_active else 2)
        centered(draw, bx + box_w / 2, top + 16, str(i + 1),
                 font(20, bold=True), ACCENT if is_active else MUTED)
        # wrap title if needed
        words, title_lines, current = title.split(), [], ""
        for word in words:
            trial = f"{current} {word}".strip()
            if draw.textlength(trial, font=font(17, bold=True)) > box_w - 16 and current:
                title_lines.append(current)
                current = word
            else:
                current = trial
        title_lines.append(current)
        ty = top + 48
        for line in title_lines:
            centered(draw, bx + box_w / 2, ty, line, font(17, bold=True))
            ty += 22
        for line in lines:
            centered(draw, bx + box_w / 2, ty + 2, line, font(14), MUTED)
            ty += 19
        if i < 4:
            arrow(draw, bx + box_w + 3, top + box_h // 2, bx + box_w + gap - 3,
                  ACCENT if i < active else BORDER)
    rounded(draw, (70, 300, 830, 362), PANEL, BORDER)
    centered(draw, 450, 318, CAPTIONS[active], font(17, mono=True), TEXT)
    return img


def fallback_frame(step: int) -> Image.Image:
    img = Image.new("RGB", (900, 380), BG)
    draw = ImageDraw.Draw(img)
    centered(draw, 450, 24, "The LLM is optional, on purpose", font(28, bold=True))
    centered(draw, 450, 62, "Every Claude call has a deterministic fallback. The pipeline never stops.",
             font(16), MUTED)
    # left: with key
    rounded(draw, (60, 110, 420, 300), PANEL, GREEN if step >= 1 else BORDER,
            width=3 if step == 1 else 2)
    centered(draw, 240, 126, "With ANTHROPIC_API_KEY", font(18, bold=True), GREEN)
    for j, line in enumerate(["Claude detects the schema,", "names the business domain,", "and explains anomalies", "in plain English."]):
        centered(draw, 240, 162 + j * 26, line, font(16))
    # right: without
    rounded(draw, (480, 110, 840, 300), PANEL, AMBER if step >= 2 else BORDER,
            width=3 if step == 2 else 2)
    centered(draw, 660, 126, "No key, or API error", font(18, bold=True), AMBER)
    for j, line in enumerate(["Heuristics detect the schema.", "Anomalies get a summary built", "from the counts themselves.", "Same output shape, no crash."]):
        centered(draw, 660, 162 + j * 26, line, font(16))
    caption = [
        "Two paths, one pipeline",
        "Best case: Claude does the reading and the explaining",
        "Worst case: you still get a schema, transforms, and anomaly counts",
    ][step]
    centered(draw, 450, 322, caption, font(17, mono=True))
    return img


def save_gif(frames, path, durations):
    frames[0].save(
        path, save_all=True, append_images=frames[1:],
        duration=durations, loop=0, optimize=True,
    )
    print(f"wrote {path} ({path.stat().st_size:,} bytes)")


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    save_gif([how_it_works_frame(i) for i in range(5)],
             ASSETS / "how-it-works.gif", [1100, 1100, 1100, 1100, 1600])
    save_gif([fallback_frame(i) for i in range(3)],
             ASSETS / "fallback.gif", [1000, 1300, 1700])


if __name__ == "__main__":
    main()
