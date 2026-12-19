#!/usr/bin/env python3
"""Draw the ShiftDeck nameplate (image 57100) from packages/nameplate.txt into packages/dashboard.zip.

Usage: python3 set_nameplate.py [--repo REPO_ROOT] [--text TEXT] [--preview PNG]

Replaces ShiftDeck/ShiftDeck_ALL_Images.zip's 57100.png and updates its SHA256SUMS entry so
stage-payload.py still verifies the package. The ShiftDeck.xml must already contain the
nameplate image (model 73), which the SAMMAK build added. Safe to run repeatedly.
"""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).with_name("fonts") / "Roboto-VF.ttf"
BLUE, LINE = "#7bd2ff", "#42556a"
WIDTH, HEIGHT, MAX_TEXT = 350, 42, 330
TRACKING = 6
NAMEPLATE_ID = "57100.png"


def font(size):
    f = ImageFont.truetype(str(FONT), size)
    f.set_variation_by_axes([700, 75])  # weight 700, width 75 (condensed)
    return f


def render(text):
    image = Image.new("RGBA", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    size = 44
    while True:  # shrink until the name fits the image width
        f = font(size)
        widths = [draw.textlength(c, font=f) for c in text]
        total = sum(widths) + TRACKING * (len(text) - 1)
        if total <= MAX_TEXT or size <= 14:
            break
        size -= 1
    if total > MAX_TEXT:
        raise SystemExit(f"'{text}' is too long to fit; use fewer characters")
    x = WIDTH / 2 - total / 2
    for c, w in zip(text, widths):
        draw.text((x, 2), c, font=f, fill=BLUE, anchor="lt")
        x += w + TRACKING
    draw.line((75, 40, 275, 40), fill=LINE, width=2)
    return image


def png(image):
    data = BytesIO()
    image.save(data, format="PNG", optimize=True)
    return data.getvalue()


def rewrite_zip(source, replace):
    out = BytesIO()
    with ZipFile(BytesIO(source)) as zin, ZipFile(out, "w", ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = replace.get(info.filename, zin.read(info.filename))
            zout.writestr(info, data, ZIP_DEFLATED)
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--text")
    parser.add_argument("--preview", type=Path, help="also save the nameplate as a PNG")
    args = parser.parse_args()
    text = (args.text or (args.repo / "packages/nameplate.txt").read_text()).strip()
    if not text or "\n" in text:
        raise SystemExit("The name must be one non-empty line")
    image = render(text)
    if args.preview:
        image.save(args.preview)

    package = args.repo / "packages/dashboard.zip"
    original = package.read_bytes()
    with ZipFile(BytesIO(original)) as archive:
        images = archive.read("ShiftDeck/ShiftDeck_ALL_Images.zip")
        sums = archive.read("SHA256SUMS").decode()
        if 'imageId="57100"' not in archive.read("ShiftDeck/ShiftDeck.xml").decode():
            raise SystemExit("ShiftDeck.xml has no nameplate image; apply the SAMMAK layout first")
    new_images = rewrite_zip(images, {NAMEPLATE_ID: png(image)})
    digest = sha256(new_images).hexdigest()
    rows = []
    for row in sums.splitlines():
        old, name = row.split("  ", 1)
        rows.append(f"{digest if name == 'ShiftDeck/ShiftDeck_ALL_Images.zip' else old}  {name}")
    updated = rewrite_zip(original, {
        "ShiftDeck/ShiftDeck_ALL_Images.zip": new_images,
        "SHA256SUMS": ("\n".join(rows) + "\n").encode(),
    })
    package.write_bytes(updated)
    print(f"Nameplate set to {text!r} in {package}")


if __name__ == "__main__":
    main()
