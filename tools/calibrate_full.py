#!/usr/bin/env python3
"""Full recipe optimiser, engine in the loop.

Phase 1: 9 knots on CURVE and on CURVE_R/G/B, SAT, SPLIT_SH/MID/HI  (45 numbers)
Phase 2: hue sectors in 12 arcs -> HUE_SAT/HUE_ROT/HUE_LUM           (36 numbers)

Everything is scored by rendering through ship3/grade_jpeg, so the number the
optimiser improves is the number eval_gt_stock.py reports. Integer parameters
are rounded only when the .fs is written, so the optimiser sees the rounding.
"""
import argparse, os, re, subprocess, sys, tempfile
import numpy as np
from PIL import Image
from scipy.optimize import minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare_film_stocks import srgb_to_lab, ciede2000

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRADE = os.path.join(ROOT, "magiclantern/modules/film_sim/se/hosttest/grade_jpeg")
KX = [0, 32, 64, 96, 128, 160, 192, 224, 255]


def parse(text):
    d = {"raw": text, "curves": {}, "sat": 100.0, "split": {}, "hue": {}}
    for line in text.splitlines():
        t = line.split()
        if not t:
            continue
        k = t[0]
        if k in ("CURVE", "CURVE_R", "CURVE_G", "CURVE_B"):
            pts = [(int(a), int(b)) for a, b in re.findall(r"(\d+),(\d+)", line)]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            d["curves"][k] = list(np.interp(KX, xs, ys)) if len(xs) > 1 else ys * 9
        elif k == "SAT":
            d["sat"] = float(t[1])
        elif k in ("SPLIT_SH", "SPLIT_MID", "SPLIT_HI"):
            d["split"][k] = [int(v) for v in re.findall(r"-?\d+", line)[:3]]
        elif k in ("HUE_SAT", "HUE_ROT", "HUE_LUM"):
            d["hue"][k] = [float(v) for v in t[1].split(",")]
    return d


def pack(d):
    x = []
    for k in ("CURVE", "CURVE_R", "CURVE_G", "CURVE_B"):
        x += list(d["curves"].get(k, KX))
    x.append(d["sat"])
    for k in ("SPLIT_SH", "SPLIT_MID", "SPLIT_HI"):
        x += d["split"].get(k, [0, 0, 0])
    for k in ("HUE_SAT", "HUE_ROT", "HUE_LUM"):
        x += d["hue"].get(k, [100] * 48 if k != "HUE_ROT" else [0.0] * 48)
    return np.array(x, dtype=float)


def write_fs(d, x, path):
    i = 0
    out = []
    curves = {}
    for k in ("CURVE", "CURVE_R", "CURVE_G", "CURVE_B"):
        ys = np.clip(x[i:i + 9], 0, 255)
        i += 9
        ys = np.maximum.accumulate(np.round(ys))
        curves[k] = ys
    sat = float(np.clip(x[i], 0, 200)); i += 1
    split = {}
    for k in ("SPLIT_SH", "SPLIT_MID", "SPLIT_HI"):
        split[k] = [int(round(np.clip(v, -16, 16))) for v in x[i:i + 3]]
        i += 3
    hue = {}
    for k in ("HUE_SAT", "HUE_ROT", "HUE_LUM"):
        hue[k] = x[i:i + 48]; i += 48

    for line in d["raw"].splitlines():
        t = line.split()
        if not t:
            out.append(line); continue
        k = t[0]
        if k in curves:
            out.append(k + " " + " ".join("%d,%d" % (KX[j], int(curves[k][j])) for j in range(9)))
        elif k == "SAT":
            out.append("SAT %d" % int(round(sat)))
        elif k in split:
            out.append("%s %d,%d,%d" % (k, *split[k]))
        elif k in hue:
            vals = hue[k]
            if k == "HUE_ROT":
                out.append(k + " " + ",".join(("%+.1f" % v) for v in vals))
            else:
                out.append(k + " " + ",".join(str(int(round(np.clip(v, 0, 255)))) for v in vals))
        else:
            out.append(line)
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", required=True)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--gt", required=True)
    ap.add_argument("--src", default="batch110b")
    ap.add_argument("--limit", type=int, default=4)
    ap.add_argument("--maxfev", type=int, default=1200)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    base = parse(open(os.path.join(ROOT, "magiclantern/modules/film_sim/films", a.fs)).read())
    pairs = []
    for n in sorted(os.listdir(os.path.join(ROOT, a.gt))):
        s = os.path.join(ROOT, a.src, n)
        if os.path.exists(s):
            pairs.append((s, os.path.join(ROOT, a.gt, n)))
    pairs = pairs[:a.limit]
    tmp = tempfile.mkdtemp(prefix="calibfull_")
    fs = os.path.join(tmp, "cand.fs")
    cache = {"n": 0}

    def loss(x):
        cache["n"] += 1
        write_fs(base, x, fs)
        vals = []
        for k, (s, g) in enumerate(pairs):
            out = os.path.join(tmp, "o%d.jpg" % k)
            r = subprocess.run([GRADE, s, fs, out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode != 0:
                return 99.0
            im = Image.open(out).convert("RGB")
            o = Image.open(s).getexif().get(274, 1)
            if o == 8: im = im.transpose(Image.ROTATE_90)
            elif o == 3: im = im.transpose(Image.ROTATE_180)
            elif o == 6: im = im.transpose(Image.ROTATE_270)
            A = srgb_to_lab(np.asarray(im.resize((384, 256)), dtype=np.float64))
            B = srgb_to_lab(np.asarray(Image.open(g).convert("RGB").resize((384, 256)), dtype=np.float64))
            vals.append(np.median(ciede2000(A, B)))
        # circular smoothness on the hue tables; curves already monotonic
        pen = 0.0
        hs = x[46 + 9:]
        for off in (0, 48, 96):
            v = hs[off:off + 48]
            if len(v) == 48:
                pen += np.sum((np.roll(v, -1) - v) ** 2)
        # 0.0008 made the smoothness term ~12 dE00, four times the colour
        # error it was supposed to regularise, so the optimiser spent its budget
        # fighting the penalty: a run that finished at 15.27 had a real colour
        # score of 3.2 on the same frames.
        v = float(np.mean(vals) + 0.00002 * pen)
        if cache["n"] % 50 == 0:
            print("  eval %d: %.3f" % (cache["n"], v), flush=True)
        return v

    x0 = pack(base)
    print("start %.3f" % loss(x0), flush=True)
    res = minimize(loss, x0, method="Powell",
                   options={"maxfev": a.maxfev, "xtol": 0.05, "ftol": 0.01})
    print("end   %.3f  (%d evals)" % (res.fun, cache["n"]), flush=True)
    write_fs(base, res.x, a.out)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
