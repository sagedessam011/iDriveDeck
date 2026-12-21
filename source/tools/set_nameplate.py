#!/usr/bin/env python3
"""Put the ShiftDeck name from packages/nameplate.txt into the rev bar pictures of packages/dashboard.zip.

The name sits above the rev bar. It is dim at idle, fills left to right with the bar's colours as
RPM rises (full at FULL_RPM) and turns red in the bar's red pictures, which the app shows once
RPM reaches the shift target.

Usage: python3 set_nameplate.py [--repo REPO_ROOT] [--text TEXT] [--preview PNG]

Safe to run repeatedly: the layout and name are regenerated from the same model IDs.
It also updates ShiftDeck.xml (taller bar picture, no separate name picture, no SHIFT banner) and the
SHA256SUMS entries, so stage-payload.py still verifies the package.
"""
import argparse
import re
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).with_name("fonts") / "Roboto-VF.ttf"

SWEEP_BASE, SWEEP_STEPS = 56400, 128          # 129 normal pictures, then 129 red ones
SWEEP_ALERT = SWEEP_BASE + SWEEP_STEPS + 1
SHIFT_ON = "55915.png"                        # the "SHIFT" banner; blanked so it cannot cover the name
OLD_NAMEPLATE = "57100.png"                   # the earlier fixed nameplate, now unused

BAR_W, BAR_H = 1104, 76                       # the original rev bar picture
NAME_H = 48                                   # height of the strip added above it
FULL_RPM = 6500                               # the name is completely filled at this RPM
MAX_RPM = 8000                                # the bar's full scale
MAX_TEXT_W, TRACKING = 640, 12
BAR_Y_OLD, BAR_Y_NEW = 248, 248 - NAME_H

DIM, RED = (111, 137, 164, 255), (255, 69, 72, 255)
RAMP = ("#1db3f4", "#20aff9", "#24aefc", "#32aafa", "#637fff", "#637bff", "#ff6868", "#ff4548")


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) + (255,)


def font(size):
    f = ImageFont.truetype(str(FONT), size)
    f.set_variation_by_axes([700, 75])        # bold, condensed
    return f


def name_layers(text):
    """Return (dim, filled, red, x0, x1): full-size RGBA layers of the name strip."""
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    size = 46
    while True:
        f = font(size)
        widths = [probe.textlength(c, font=f) for c in text]
        total = sum(widths) + TRACKING * (len(text) - 1)
        if total <= MAX_TEXT_W or size <= 16:
            break
        size -= 1
    if total > MAX_TEXT_W:
        raise SystemExit(f"'{text}' is too long to fit; use fewer characters")
    mask = Image.new("L", (BAR_W, NAME_H), 0)
    draw = ImageDraw.Draw(mask)
    x = BAR_W / 2 - total / 2
    x0 = int(x)
    for c, w in zip(text, widths):
        draw.text((x, NAME_H / 2), c, font=f, fill=255, anchor="lm")
        x += w + TRACKING
    x1 = int(x - TRACKING) + 1

    def solid(color):
        layer = Image.new("RGBA", mask.size, color)
        layer.putalpha(mask)
        return layer

    # Each column takes the colour the rev bar shows at the RPM where the name reaches it.
    grad = Image.new("RGBA", mask.size)
    gd = ImageDraw.Draw(grad)
    for col in range(BAR_W):
        t = min(1.0, max(0.0, (col - x0) / max(1, x1 - x0)))
        seg = int(t * FULL_RPM / MAX_RPM * 16)
        gd.line([(col, 0), (col, NAME_H)], fill=rgb(RAMP[min(7, seg // 2)]))
    grad.putalpha(mask)
    return solid(DIM), grad, solid(RED), x0, x1


def segmented_bar(step, alert):
    bar = Image.new("RGBA", (BAR_W, BAR_H))
    draw = ImageDraw.Draw(bar)
    for i in range(40):
        x = 2 + i * 27
        color = "#542d30" if i >= 32 else "#202630"
        if i * SWEEP_STEPS < step * 40:
            color = RED if alert else RAMP[i // 5]
        draw.polygon([(x, 2), (x+20, 2), (x+32, 73), (x+12, 73)], fill=color)
    return bar


def gallery_assets(replace, names):
    white, muted = "#f0f4fb", "#a5b7cc"

    def panel():
        im = Image.new("RGBA", (266, 106))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, 265, 105), 9, "#1c1e22", "#404651", 2)
        return im, d

    for ident, unit in ((55916, "mph"), (56660, "km/h")):
        im, d = panel()
        d.text((18, 11), "ROAD SPEED", muted, font(24))
        d.text((140, 49), unit, white, font(38))
        replace[f"{ident}.png"] = png(im)

    # The distributed plugin and the source-built one use different target IDs.
    for base, targets in ((55880, (5800, 6000, 6250, 6500, 6700)),
                          (57000, range(6000, 8001, 100))):
        for i, target in enumerate(targets):
            im, d = panel()
            d.text((18, 11), "SHIFT TARGET", muted, font(24))
            d.text((18, 46), f"{target} RPM", white, font(42))
            replace[f"{base+i}.png"] = png(im)

    for count in range(14):
        im = Image.new("RGBA", (1104, 34))
        d = ImageDraw.Draw(im)
        for i in range(12):
            x = 192 + i*61
            color = "#383c43" if i >= count else RED if count == 13 else "#63e6ac"
            d.rectangle((x, 10, x+46, 21), color)
        replace[f"{55866+count}.png"] = png(im)

    im = Image.new("RGBA", (200, 32))
    ImageDraw.Draw(im).text((100, 0), "ENGINE RPM", muted, font(23), anchor="mt")
    replace["55917.png"] = png(im)
    im = Image.new("RGBA", (1104, 49))
    d = ImageDraw.Draw(im)
    for i in range(9):
        d.text((12+i*135, 6), str(i), muted, font(22), anchor="mt")
    d.text((1067, 8), "×1000", muted, font(15), anchor="rt")
    replace["55918.png"] = png(im)
    if "55919.png" in names:
        replace["55919.png"] = png(Image.new("RGBA", (1104, 49)))


def gallery_layout(xml):
    # Retain model bindings, options and the vehicle's native header.
    boxes = {55: (52, 18, 1104, 34), 66: (52, 324, 1104, 49),
             68: (52, 239, 1104, 9), 56: (890, 77, 266, 106), 64: (52, 77, 266, 106),
             65: (504, 169, 200, 32)}
    boxes.update({70+i: (70+i*37, 126, 35, 47) for i in range(3)})
    boxes.update({60+i: (476+i*64, 58, 64, 100) for i in range(4)})
    def position(match):
        body = match.group()
        for key, value in zip((20, 21, 9, 10), boxes[int(match[1])]):
            body = re.sub(rf'(<property id="{key}" value=")\d+(")', rf'\g<1>{value}\2', body)
        return body
    return re.sub(r'<image id="\d+" model="(56|6[0-5]|7[0-2])">.*?</image>', position, xml, flags=re.S)


def frame(bar, step, alert, layers):
    dim, grad, red, x0, x1 = layers
    if alert:
        strip = red
    else:
        strip = dim.copy()
        fill = int(x0 + min(1.0, step * MAX_RPM / SWEEP_STEPS / FULL_RPM) * (x1 - x0))
        if step and fill > 0:
            box = (0, 0, min(BAR_W, fill), NAME_H)
            strip.paste(grad.crop(box), box)
    out = Image.new("RGBA", (BAR_W, NAME_H + BAR_H), (0, 0, 0, 0))
    out.paste(strip, (0, 0))
    out.paste(bar, (0, NAME_H))
    return out


def png(image):
    data = BytesIO()
    image.save(data, format="PNG", optimize=True)
    return data.getvalue()


def rewrite_zip(source, replace, drop=()):
    out = BytesIO()
    with ZipFile(BytesIO(source)) as zin, ZipFile(out, "w", ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename in drop:
                continue
            zout.writestr(info, replace.get(info.filename, zin.read(info.filename)), ZIP_DEFLATED)
    return out.getvalue()


def patch_xml(xml):
    def block(match):
        body = match.group(0)
        body = re.sub(r'(<property id="21" value=")\d+(")', rf"\g<1>{BAR_Y_NEW}\2", body)
        return re.sub(r'(<property id="10" value=")\d+(")', rf"\g<1>{NAME_H + BAR_H}\2", body)

    xml, n = re.subn(r'<image id="200" model="54">.*?</image>', block, xml, flags=re.S)
    if n != 1:
        raise SystemExit("ShiftDeck.xml has no rev bar picture (image 200); unexpected layout")
    xml = re.sub(r'\n[ \t]*<image id="219" model="73">.*?</image>', "", xml, flags=re.S)
    return re.sub(r'\n[ \t]*<imageIdModel id="73" imageId="57100" />', "", xml)


def preview(images_zip, xml, path):
    """Filmstrip of the ShiftDeck screen at several RPM values, built from the patched package."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml)
    models = {e.get("id"): e.get("imageId") for e in root.iter("imageIdModel")}
    comps = []
    for e in root.find(".//hmiState[@id='100']").iter("image"):
        p = {x.get("id"): int(x.get("value")) for x in e.iter("property")
             if x.get("value").lstrip("-").isdigit()}
        comps.append((e.get("model"), p))
    z = ZipFile(BytesIO(images_zip))
    target = FULL_RPM
    tiles = []
    for rpm in (0, 2000, 3500, 5000, 6200, 6500):
        shift = rpm >= target
        step = round(rpm * SWEEP_STEPS / MAX_RPM)
        approach = rpm - (target - 2000)
        lights = 13 if shift else (approach * 12 // 2000 if approach > 0 else 0)
        digits = str(rpm).center(4)
        ids = {"54": (SWEEP_ALERT if shift else SWEEP_BASE) + step, "55": 55866 + lights}
        ids["64"] = 56660
        for i, c in enumerate(str(round(rpm / 72)).ljust(3)):
            ids[str(70+i)] = 55890 + (11 if c == " " else int(c))
        for i, c in enumerate(digits):
            ids[str(60 + i)] = 55890 + (11 if c == " " else int(c)) + (12 if shift and c != " " else 0)
        canvas = Image.new("RGBA", (1280, 378), "#05070b")
        for model, p in comps:
            name = f"{ids.get(model, models[model])}.png"
            if name not in z.namelist():
                continue
            im = Image.open(BytesIO(z.read(name))).convert("RGBA")
            if im.size != (p["9"], p["10"]):
                im = im.resize((p["9"], p["10"]))
            canvas.alpha_composite(im, (p["20"], p["21"] - 10))
        ImageDraw.Draw(canvas).text((16, 4), f"{rpm} RPM", fill="#8fa3b8", font=font(24))
        tiles.append(canvas.crop((0, 0, 1280, 378)).resize((640, 189)))
    sheet = Image.new("RGB", (1280, 189 * 3), "#05070b")
    for i, t in enumerate(tiles):
        sheet.paste(t.convert("RGB"), ((i % 2) * 640, (i // 2) * 189))
    sheet.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--text")
    parser.add_argument("--preview", type=Path, help="also save a filmstrip of the screen at several RPM values")
    args = parser.parse_args()
    text = (args.text or (args.repo / "packages/nameplate.txt").read_text()).strip()
    if not text or "\n" in text:
        raise SystemExit("The name must be one non-empty line")
    layers = name_layers(text)

    package = args.repo / "packages/dashboard.zip"
    original = package.read_bytes()
    with ZipFile(BytesIO(original)) as archive:
        images = archive.read("ShiftDeck/ShiftDeck_ALL_Images.zip")
        xml = archive.read("ShiftDeck/ShiftDeck.xml").decode()
        sums = archive.read("SHA256SUMS").decode()

    replace = {}
    with ZipFile(BytesIO(images)) as z:
        for step in range(SWEEP_STEPS + 1):
            for alert in (False, True):
                ident = (SWEEP_ALERT if alert else SWEEP_BASE) + step
                bar = segmented_bar(step, alert)
                replace[f"{ident}.png"] = png(frame(bar, step, alert, layers))
        gallery_assets(replace, z.namelist())
        banner = Image.open(BytesIO(z.read(SHIFT_ON)))
        replace[SHIFT_ON] = png(Image.new("RGBA", banner.size, (0, 0, 0, 0)))
        drop = (OLD_NAMEPLATE,) if OLD_NAMEPLATE in z.namelist() else ()
    new_images = rewrite_zip(images, replace, drop)
    new_xml = gallery_layout(patch_xml(xml)).encode()
    if args.preview:
        preview(new_images, new_xml.decode(), args.preview)

    digests = {
        "ShiftDeck/ShiftDeck_ALL_Images.zip": sha256(new_images).hexdigest(),
        "ShiftDeck/ShiftDeck.xml": sha256(new_xml).hexdigest(),
    }
    rows = []
    for row in sums.splitlines():
        old, name = row.split("  ", 1)
        rows.append(f"{digests.get(name, old)}  {name}")
    package.write_bytes(rewrite_zip(original, {
        "ShiftDeck/ShiftDeck_ALL_Images.zip": new_images,
        "ShiftDeck/ShiftDeck.xml": new_xml,
        "SHA256SUMS": ("\n".join(rows) + "\n").encode(),
    }))
    print(f"Name set to {text!r} in {package}")


if __name__ == "__main__":
    main()
