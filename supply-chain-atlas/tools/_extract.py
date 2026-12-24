"""PDF text and image OCR on the Mac, through tools/extract.swift (PDFKit and Vision).

The binary is compiled on first use into tools/.bin/ (git ignores it) and rebuilt
when the Swift source changes. Nothing here sends a file to a model.

    from _extract import pdf_text, ocr_boxes, ocr_rows
"""
import os
import re
import subprocess
from collections import namedtuple

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "extract.swift")
BIN = os.path.join(HERE, ".bin", "extract")

Box = namedtuple("Box", "x0 y0 x1 y1 conf text")


def _binary():
    if not os.path.exists(BIN) or os.path.getmtime(BIN) < os.path.getmtime(SRC):
        os.makedirs(os.path.dirname(BIN), exist_ok=True)
        subprocess.run(["swiftc", "-O", "-o", BIN, SRC], check=True)
    return BIN


def _run(mode, path, *extra):
    r = subprocess.run([_binary(), mode, path, *extra], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip())
    return r.stdout


def pdf_text(path):
    """List of page texts."""
    return _run("pdf", path).split("\f")


def ocr_boxes(path, scale=1):
    """Text boxes in the image. scale > 1 OCRs an upscaled copy (better on small digits);
    boxes stay in the original image's pixels."""
    out = []
    for line in _run("ocr", path, *([str(scale)] if scale != 1 else [])).splitlines():
        geo, _, text = line.partition("\t")
        x0, y0, x1, y1, conf = geo.split()
        out.append(Box(float(x0), float(y0), float(x1), float(y1), float(conf), text.strip()))
    return out


def crop(path, box, out, pad=6):
    """Save a strip of the image (x0, y0, x1, y1 in pixels) for a person to look at."""
    x0, y0, x1, y1 = [int(v) for v in box]
    subprocess.run(["sips", "-c", str(y1 - y0 + 2 * pad), str(x1 - x0 + 2 * pad),
                    "--cropOffset", str(max(0, y0 - pad)), str(max(0, x0 - pad)), path, "--out", out],
                   check=True, capture_output=True)
    return out


def ocr_rows(boxes, tol=0.6):
    """Group boxes into rows: boxes whose vertical centres are within tol x (median
    box height) of the row's centre. Each row is sorted left to right."""
    if not boxes:
        return []
    hs = sorted(b.y1 - b.y0 for b in boxes)
    lim = hs[len(hs) // 2] * tol
    rows = []
    for b in sorted(boxes, key=lambda b: (b.y0 + b.y1) / 2):
        c = (b.y0 + b.y1) / 2
        if rows and abs(c - rows[-1][0]) <= lim:
            rows[-1][1].append(b)
            n = len(rows[-1][1])
            rows[-1][0] += (c - rows[-1][0]) / n
        else:
            rows.append([c, [b]])
    return [sorted(r[1], key=lambda b: b.x0) for r in rows]


NUM = re.compile(r"^\(?-?[\d,]*\.?\d+%?\)?$")


def number(s):
    """'19,300' -> 19300.0, '36.0%' -> 0.36, '(1.2%)' -> -0.012; None if not a number."""
    t = s.replace(" ", "")
    if re.search(r"\d", t):
        t = t.replace("O", "0")
    if not NUM.match(t):
        return None
    neg = t.startswith("(") or t.startswith("-")
    t = t.strip("()-")
    pct = t.endswith("%")
    v = float(t.rstrip("%").replace(",", ""))
    v = v / 100 if pct else v
    return -v if neg else v
