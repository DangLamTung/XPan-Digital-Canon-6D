#!/usr/bin/env python3
"""Fit a .fs recipe to a Dehancer corpus with the real engine in the loop.

Every score comes from rendering the recipe through
magiclantern/modules/film_sim/se/hosttest/grade_jpeg -- the same engine the
camera and the develop use -- so the number this optimiser improves is the
number eval_gt_stock.py reports. Nothing is modelled in numpy except the
colour difference.

    ./tools/calibrate_stock.py --stock "Velvia 50" --fs velvia.fs \
        --gt gt2048/Velvia_50/images --limit 3 --rounds 2

Knobs, all applied to the .fs text itself:
  * master CURVE  y' = 255*(y/255)**g
  * CURVE_R/G/B   same, one gamma per channel
  * SAT           multiplied
  * SPLIT_HI/SH   scaled
"""
import argparse, os, re, statistics as st, subprocess, sys, tempfile
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare_film_stocks import srgb_to_lab, ciede2000

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRADE = os.path.join(ROOT, "magiclantern", "modules", "film_sim", "se", "hosttest", "grade_jpeg")


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def curve_y(line):
    """'CURVE_R   0,0 52,33 ...' -> [(0,0),(52,33),...]"""
    pts = re.findall(r"(\d+),(\d+)", line)
    return [(int(a), int(b)) for a, b in pts]


def curve_line(name, pts):
    return name + " " + " ".join("%d,%d" % (x, y) for x, y in pts)


def apply_knobs(base_text, k):
    """k = dict(g_master, g_r, g_g, g_b, sat, hi, sh)"""
    out = []
    for line in base_text.splitlines():
        if not line.strip():
            out.append(line)
            continue
        key = line.split()[0]
        if key in ("CURVE", "CURVE_R", "CURVE_G", "CURVE_B"):
            g = {"CURVE": k["g_master"], "CURVE_R": k["g_r"],
                 "CURVE_G": k["g_g"], "CURVE_B": k["g_b"]}[key]
            pts = curve_y(line)
            pts = [(x, int(round(255.0 * (max(0, y) / 255.0) ** g))) for x, y in pts]
            pts = [(x, min(255, max(0, y))) for x, y in pts]
            out.append(curve_line(key, pts))
        elif key == "SAT":
            v = float(line.split()[1])
            out.append("SAT %d" % int(round(min(200.0, max(0.0, v * k["sat"])))))
        elif key in ("SPLIT_HI", "SPLIT_SH"):
            vals = [int(v) for v in re.findall(r"-?\d+", line)[:3]]
            s = k["hi"] if key == "SPLIT_HI" else k["sh"]
            vals = [int(round(min(16, max(-16, v * s)))) for v in vals]
            out.append("%s %d,%d,%d" % (key, vals[0], vals[1], vals[2]))
        else:
            out.append(line)
    return "\n".join(out) + "\n"


def render(src, fs_path, out_path):
    r = subprocess.run([GRADE, src, fs_path, out_path],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r.returncode == 0 and os.path.exists(out_path)


def frame_dE(ours, gt, src=None):
    im = Image.open(ours).convert("RGB")
    # The camera writes portrait frames as landscape pixels plus EXIF
    # orientation; grade_jpeg ignores EXIF. Comparing them sideways scores ~30
    # instead of ~4, which is what made the first run report 20.6.
    if src:
        o = Image.open(src).getexif().get(274, 1)
        if o == 8:
            im = im.transpose(Image.ROTATE_90)
        elif o == 3:
            im = im.transpose(Image.ROTATE_180)
        elif o == 6:
            im = im.transpose(Image.ROTATE_270)
    a = np.asarray(im.resize((640, 428)), dtype=np.float64)
    b = np.asarray(Image.open(gt).convert("RGB").resize((640, 428)), dtype=np.float64)
    return float(np.median(ciede2000(srgb_to_lab(a), srgb_to_lab(b))))


def score(base_text, knobs, pairs, tmpdir, tag):
    fs = os.path.join(tmpdir, "cand_%s.fs" % tag)
    txt = apply_knobs(base_text, knobs)
    with open(fs, "w") as f:
        f.write(txt)
    vals = []
    for i, (src, gt) in enumerate(pairs):
        out = os.path.join(tmpdir, "out_%s_%d.jpg" % (tag, i))
        if not render(src, fs, out):
            return 999.0
        vals.append(frame_dE(out, gt, src))
    return float(np.mean(vals)) if vals else 999.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", required=True)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--gt", required=True, help="folder of reference images")
    ap.add_argument("--src", default="batch110b")
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    fs_path = os.path.join(ROOT, "magiclantern", "modules", "film_sim", "films", a.fs)
    base = read_text(fs_path)
    gts = sorted(os.listdir(a.gt))
    pairs = []
    for g in gts:
        s = os.path.join(ROOT, a.src, g)
        if os.path.exists(s):
            pairs.append((s, os.path.join(a.gt, g)))
    pairs = pairs[:a.limit]
    if not pairs:
        print("no frame pairs matched between %s and %s" % (a.src, a.gt))
        return 1
    print("stock %s: %d frame(s) in the loop" % (a.stock, len(pairs)))

    knobs = dict(g_master=1.0, g_r=1.0, g_g=1.0, g_b=1.0, sat=1.0, hi=1.0, sh=1.0)
    tmpdir = tempfile.mkdtemp(prefix="calib_")
    best = score(base, knobs, pairs, tmpdir, "init")
    print("start   dE00 %.3f" % best)

    steps = dict(g_master=0.06, g_r=0.06, g_g=0.06, g_b=0.06, sat=0.06, hi=0.10, sh=0.10)
    for rnd in range(a.rounds):
        improved = False
        for k in list(knobs):
            for sign in (+1, -1):
                trial = dict(knobs)
                trial[k] = knobs[k] + sign * steps[k]
                if trial[k] <= 0.2:
                    continue
                v = score(base, trial, pairs, tmpdir, "%s%s" % (k, sign))
                if v < best - 1e-3:
                    best, knobs, improved = v, trial, True
                    print("  %s %+0.3f -> %.3f" % (k, sign * steps[k], v))
        if not improved:
            for k in steps:
                steps[k] *= 0.5
        print("round %d: dE00 %.3f  %s" % (rnd + 1, best, knobs))

    out_path = a.out or fs_path.replace(".fs", ".cal.fs")
    with open(out_path, "w") as f:
        f.write(apply_knobs(base, knobs))
    print("wrote %s (dE00 %.3f, was %.3f at start)" % (out_path, best, score(base, dict(g_master=1, g_r=1, g_g=1, g_b=1, sat=1, hi=1, sh=1), pairs, tmpdir, "reinit")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
