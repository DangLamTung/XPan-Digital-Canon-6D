#!/usr/bin/env python3
"""2-phase CIEDE2000 re-calibration through ship3 (12x17x17 YUV422) at 0 EV Canon metering.

Targets all 102 matched Canon 6D frames (batch110b/ <-> gt2048/<stock>/images/)
lifted to 0.00 EV Canon metering (gt_0EV), optimizing curves, channel balance,
split toning, saturation, and 48-sector HSL directly through the on-camera lattice.
"""

import argparse
import math
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[5]
SHIP3 = ROOT / "magiclantern/modules/film_sim/se/hosttest/ship3"
FILMS_DIR = ROOT / "magiclantern/modules/film_sim/films"
BATCH110B = ROOT / "batch110b"
GT2048 = ROOT / "gt2048"

KNOTS_9 = [0, 32, 64, 96, 128, 160, 192, 224, 255]

ALL_28_STOCKS = [
    ("Portra 400",     "portra.fs",  "Portra_400"),
    ("Portra 160",     "P160.fs",    "Portra_160"),
    ("Portra 160 NC",  "P160NC.fs",  "Portra_160NC"),
    ("Portra 160 VC",  "P160VC.fs",  "Portra_160VC"),
    ("Portra 800",     "P800.fs",    "Portra_800"),
    ("Gold 200",       "gold.fs",    "Gold_200"),
    ("ColorPlus 200",  "CP200.fs",   "Color_Plus_200"),
    ("Ektar 100",      "EK100.fs",   "Ektar_100"),
    ("Ektachrome E100","E100.fs",    "Ektachrome_E100"),
    ("Kodachrome 64",  "KCHR64.fs",  "Kodachrome_64"),
    ("Pro 400H",       "400H.fs",    "Pro_400H"),
    ("Superia 200",    "SUP200.fs",  "Fujicolor_Superia_200_+_3513"),
    ("Provia 100F",    "provia.fs",  "Provia_100F"),
    ("Velvia 50",      "velvia.fs",  "Velvia_50"),
    ("Velvia 100",     "V100.fs",    "Velvia_100"),
    ("Cinestill 50D",  "50D.fs",     "Cinestill_50D"),
    ("Cinestill 800T", "800T.fs",    "Cinestill_800T"),
    ("Acros 100",      "acros.fs",   "Acros_100"),
    ("Ilford HP5 400", "HP5.fs",     "HP5_400"),
    ("Ilford XP2 400", "XP2.fs",     "XP2_400"),
    ("Fujicolor C200", "C200.fs",    "Fujicolor_C200_+_3513"),
    ("Aerocolor IV",   "AERO.fs",    "Kodak_Aerocolor_IV_125"),
    ("Double-X 5222",  "DX5222.fs",  "Kodak_Double-X_5222"),
    ("Ektar 25",       "EKT25.fs",   "Kodak_Ektar_25_+_Endura"),
    ("Plus-X 125",     "PLUSX.fs",   "Kodak_Plus-X_Pan_125"),
    ("Pro Image 100",  "PROIMG.fs",  "Kodak_Pro_Image_100"),
    ("Supra 100",      "SUPRA.fs",   "Kodak_Supra_100_+_2383"),
    ("Ultramax 400",   "UMAX.fs",    "Kodak_Ultramax_400_+_Endura"),
]

TARGET_21 = [
    "EKT25.fs", "C200.fs", "SUPRA.fs", "UMAX.fs", "velvia.fs", "AERO.fs", "V100.fs",
    "PROIMG.fs", "gold.fs", "SUP200.fs", "50D.fs", "EK100.fs", "provia.fs", "800T.fs",
    "KCHR64.fs", "portra.fs", "PLUSX.fs", "P160.fs", "E100.fs", "400H.fs", "P800.fs",
]

# Fast float32 LUTs for sRGB -> linear & sRGB -> Lab
_U8_F = np.arange(256, dtype=np.float32) / 255.0
_SRGB_TO_LIN_LUT = np.where(_U8_F <= 0.04045, _U8_F / 12.92, ((_U8_F + 0.055) / 1.055) ** 2.4).astype(np.float32)


def lin_luma_u8(u8: np.ndarray) -> np.ndarray:
    lin = _SRGB_TO_LIN_LUT[u8]
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


def srgb_u8_to_lab_f32(u8: np.ndarray) -> np.ndarray:
    lin = _SRGB_TO_LIN_LUT[u8]
    r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = (0.2126729 * r + 0.7151522 * g + 0.0721750 * b) / 1.00000
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    delta_cube = (6.0 / 29.0) ** 3
    factor = 1.0 / (3.0 * (6.0 / 29.0) ** 2)
    fx = np.where(x > delta_cube, np.cbrt(x), factor * x + 4.0 / 29.0)
    fy = np.where(y > delta_cube, np.cbrt(y), factor * y + 4.0 / 29.0)
    fz = np.where(z > delta_cube, np.cbrt(z), factor * z + 4.0 / 29.0)
    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    bb = 200.0 * (fy - fz)
    return np.stack([L, a, bb], axis=-1)


def ciede2000_f32(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]
    C1 = np.hypot(a1, b1)
    C2 = np.hypot(a2, b2)
    C_bar = 0.5 * (C1 + C2)
    C7 = C_bar ** 7
    G = 0.5 * (1.0 - np.sqrt(C7 / (C7 + (25.0 ** 7) + 1e-12)))
    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = np.hypot(a1p, b1)
    C2p = np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360.0
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360.0
    dLp = L2 - L1
    dCp = C2p - C1p
    dh = h2p - h1p
    mask = (C1p * C2p) > 1e-6
    dhp = np.where(mask, np.where(np.abs(dh) <= 180.0, dh, np.where(dh > 180.0, dh - 360.0, dh + 360.0)), 0.0)
    dHp = 2.0 * np.sqrt(C1p * C2p) * np.sin(np.radians(0.5 * dhp))
    L_bar_p = 0.5 * (L1 + L2)
    C_bar_p = 0.5 * (C1p + C2p)
    hsum = h1p + h2p
    h_bar_p = np.where(
        ~mask, hsum,
        np.where(np.abs(h1p - h2p) <= 180.0, 0.5 * hsum,
                 np.where(hsum < 360.0, 0.5 * (hsum + 360.0), 0.5 * (hsum - 360.0)))
    )
    T = (1.0
         - 0.17 * np.cos(np.radians(h_bar_p - 30.0))
         + 0.24 * np.cos(np.radians(2.0 * h_bar_p))
         + 0.32 * np.cos(np.radians(3.0 * h_bar_p + 6.0))
         - 0.20 * np.cos(np.radians(4.0 * h_bar_p - 63.0)))
    d_theta = 30.0 * np.exp(-(((h_bar_p - 275.0) / 25.0) ** 2))
    Cp7 = C_bar_p ** 7
    R_C = 2.0 * np.sqrt(Cp7 / (Cp7 + (25.0 ** 7) + 1e-12))
    L50 = (L_bar_p - 50.0) ** 2
    S_L = 1.0 + (0.015 * L50) / np.sqrt(20.0 + L50)
    S_C = 1.0 + 0.045 * C_bar_p
    S_H = 1.0 + 0.015 * C_bar_p * T
    R_T = -np.sin(np.radians(2.0 * d_theta)) * R_C
    tL = dLp / S_L
    tC = dCp / S_C
    tH = dHp / S_H
    return np.sqrt(np.maximum(tL * tL + tC * tC + tH * tH + R_T * tC * tH, 0.0))


def build_mosaic(paths, tw, th, cols=10):
    rows = math.ceil(len(paths) / cols)

    def load_one(p):
        im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        im = im.resize((tw, th), Image.BILINEAR)
        return np.asarray(im, dtype=np.uint8)

    with ThreadPoolExecutor(max_workers=8) as ex:
        tiles = list(ex.map(load_one, paths))
    canvas = np.zeros((rows * th, cols * tw, 3), dtype=np.uint8)
    mask = np.zeros((rows * th, cols * tw), dtype=bool)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        canvas[r * th:(r + 1) * th, c * tw:(c + 1) * tw] = t
        mask[r * th:(r + 1) * th, c * tw:(c + 1) * tw] = True
    return canvas, mask


def lift_gt_to_0ev(gt_u8: np.ndarray, valid_mask: np.ndarray, target_med_lin: float) -> np.ndarray:
    """Find a single power-gamma g_gt in sRGB so median linear luma matches Canon 6D."""
    gt_v = gt_u8[valid_mask]
    gt_f_v = np.clip(gt_v.astype(np.float32) / 255.0, 0.0, 1.0)
    lo, hi = 0.25, 2.00
    for _ in range(20):
        mid = 0.5 * (lo + hi)
        cand_v = np.clip((gt_f_v ** mid) * 255.0 + 0.5, 0, 255).astype(np.uint8)
        med = float(np.median(lin_luma_u8(cand_v)))
        if med < target_med_lin:
            hi = mid
        else:
            lo = mid
    g_gt = 0.5 * (lo + hi)
    gt_f = np.clip(gt_u8.astype(np.float32) / 255.0, 0.0, 1.0)
    return np.clip((gt_f ** g_gt) * 255.0 + 0.5, 0, 255).astype(np.uint8)


def resample_curve_9(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    out = [int(round(float(np.interp(k, xs, ys)))) for k in KNOTS_9]
    for i in range(1, 9):
        if out[i] < out[i - 1]:
            out[i] = out[i - 1]
    return [max(0, min(255, v)) for v in out]


def parse_fs(path: Path):
    """Parse .fs recipe, preserving non-tuned header/extra lines."""
    lines = path.read_text().splitlines()
    raw = {}
    extra_lines = []
    meta_lines = []
    tuned_keys = {
        "CURVE", "CURVE_R", "CURVE_G", "CURVE_B",
        "SAT", "HUE_SAT", "HUE_ROT", "HUE_LUM",
        "SPLIT_SH", "SPLIT_MID", "SPLIT_HI",
    }
    in_header = True
    for line in lines:
        s = line.strip()
        if in_header and (not s or s.startswith("#") or s.split()[0] in ("VERSION", "NAME", "DESC", "WB")):
            meta_lines.append(line)
            continue
        in_header = False
        if not s or s.startswith("#"):
            extra_lines.append(line)
            continue
        parts = s.split(None, 1)
        key = parts[0]
        val = parts[1].strip() if len(parts) > 1 else ""
        if key in tuned_keys:
            # Keep last occurrence if duplicate (e.g. KCHR64 duplicate SPLIT_HI)
            raw[key] = val
        else:
            extra_lines.append(line)

    def p_curve(k, default):
        if k not in raw:
            return list(default)
        pts = []
        for tok in raw[k].split():
            x, y = tok.split(",")
            pts.append((int(round(float(x))), int(round(float(y)))))
        return resample_curve_9(pts)

    def p_hue(k, default_val):
        if k not in raw:
            return [default_val] * 48
        vals = [int(round(float(v))) for v in raw[k].split(",") if v.strip()]
        if len(vals) == 48:
            return vals
        if len(vals) == 0:
            return [default_val] * 48
        # Resample linearly to 48
        idx = np.arange(48) * (len(vals) / 48.0)
        v_ext = vals + [vals[0]]
        return [int(round(v_ext[int(math.floor(x))] * (1 - (x % 1)) + v_ext[int(math.floor(x)) + 1] * (x % 1))) for x in idx]

    def p_split(k):
        if k not in raw:
            return [0, 0, 0]
        vals = [int(round(float(v))) for v in raw[k].split(",")]
        return (vals + [0, 0, 0])[:3]

    sat = int(round(float(raw.get("SAT", "100"))))
    rec = {
        "meta_lines": meta_lines,
        "extra_lines": extra_lines,
        "CURVE": p_curve("CURVE", KNOTS_9),
        "CURVE_R": p_curve("CURVE_R", KNOTS_9),
        "CURVE_G": p_curve("CURVE_G", KNOTS_9),
        "CURVE_B": p_curve("CURVE_B", KNOTS_9),
        "SAT": sat,
        "HUE_SAT": p_hue("HUE_SAT", 100),
        "HUE_ROT": p_hue("HUE_ROT", 0),
        "HUE_LUM": p_hue("HUE_LUM", 100),
        "SPLIT_SH": p_split("SPLIT_SH"),
        "SPLIT_MID": p_split("SPLIT_MID"),
        "SPLIT_HI": p_split("SPLIT_HI"),
    }
    return rec


def format_fs(rec) -> str:
    out = list(rec["meta_lines"])
    for k in ("CURVE", "CURVE_R", "CURVE_G", "CURVE_B"):
        pts = " ".join(f"{x},{y}" for x, y in zip(KNOTS_9, rec[k]))
        out.append(f"{k:<9s} {pts}")
    out.append(f"{'SAT':<9s} {rec['SAT']}")
    if rec["SAT"] > 0:
        for k in ("HUE_SAT", "HUE_ROT", "HUE_LUM"):
            out.append(f"{k:<9s} " + ",".join(str(v) for v in rec[k]))
    for k in ("SPLIT_SH", "SPLIT_MID", "SPLIT_HI"):
        out.append(f"{k:<9s} " + ",".join(str(v) for v in rec[k]))
    out.extend(rec["extra_lines"])
    return "\n".join(out) + "\n"


def clamp_monotonic(arr):
    for i in range(len(arr)):
        arr[i] = max(0, min(255, int(arr[i])))
        if i > 0 and arr[i] < arr[i - 1]:
            arr[i] = arr[i - 1]


def smooth_pen_curve(ys):
    a = np.asarray(ys, dtype=np.float64)
    d2 = a[2:] - 2.0 * a[1:-1] + a[:-2]
    return float(np.sum(d2 * d2))


def smooth_pen_hue(vals):
    a = np.asarray(vals, dtype=np.float64)
    d2 = np.roll(a, -1) - 2.0 * a + np.roll(a, 1)
    return float(np.sum(d2 * d2))


def read_ppm_rgb(path: Path) -> np.ndarray:
    with open(path, "rb") as f:
        magic = f.readline().strip()
        assert magic == b"P6", f"Bad PPM magic: {magic}"
        line = f.readline()
        while line.startswith(b"#"):
            line = f.readline()
        w, h = map(int, line.split())
        maxv = int(f.readline().strip())
        assert maxv == 255
        data = f.read(w * h * 3)
    return np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3)


def make_band_kernels(n_bands, radius):
    kernels = []
    stride = 48.0 / n_bands
    for b in range(n_bands):
        center = b * stride
        w = np.zeros(48, dtype=np.float64)
        for s in range(48):
            d = abs(s - center)
            d = min(d, 48.0 - d)
            if d < radius:
                w[s] = 0.5 * (1.0 + math.cos(math.pi * d / radius))
        kernels.append(w)
    return kernels


def eval_validation(rec_text, fs_tmp: Path, src_val_ppm: Path, out_val_ppm: Path,
                    white_ppm: Path, out_w_ppm: Path, val_mask: np.ndarray,
                    src_val_med: float, src_val_p98: float, gt_val_ev_lab: np.ndarray):
    fs_tmp.write_text(rec_text)
    subprocess.run([str(SHIP3), str(src_val_ppm), str(fs_tmp), str(out_val_ppm)], check=True, stdout=subprocess.DEVNULL)
    out_arr = read_ppm_rgb(out_val_ppm)
    out_v = out_arr[val_mask]
    ol = lin_luma_u8(out_v)
    med_ev = math.log2(max(float(np.median(ol)), 1e-6) / max(src_val_med, 1e-6))
    p98_ev = math.log2(max(float(np.percentile(ol, 98)), 1e-6) / max(src_val_p98, 1e-6))
    lo = srgb_u8_to_lab_f32(out_v)
    de = ciede2000_f32(lo, gt_val_ev_lab)

    lge_L = lo.copy()
    lge_L[..., 0] = gt_val_ev_lab[..., 0]
    de_L = float(ciede2000_f32(lo, lge_L).mean())

    lge_C = gt_val_ev_lab.copy()
    lge_C[..., 0] = lo[..., 0]
    de_C = float(ciede2000_f32(lo, lge_C).mean())

    subprocess.run([str(SHIP3), str(white_ppm), str(fs_tmp), str(out_w_ppm)], check=True, stdout=subprocess.DEVNULL)
    w_rgb = read_ppm_rgb(out_w_ppm)[8, 8]
    w_y = int(round(0.2126 * w_rgb[0] + 0.7152 * w_rgb[1] + 0.0722 * w_rgb[2]))

    return {
        "ev_de_mean": float(de.mean()),
        "ev_de_p95": float(np.percentile(de, 95)),
        "de_L": de_L,
        "de_C": de_C,
        "med_ev": med_ev,
        "p98_ev": p98_ev,
        "white_y": w_y,
    }


def recalibrate_stock(stock_item, frames, opt_src_ppm, opt_sub_mask, src_opt_med, src_opt_p98,
                      val_src_ppm, val_mask, src_val_med, src_val_p98, white_ppm, apply_changes: bool):
    name, fs_name, gt_dir = stock_item
    t0 = time.time()
    fs_path = FILMS_DIR / fs_name
    orig_text = fs_path.read_text()

    gt_paths = [GT2048 / gt_dir / "images" / f for f in frames]
    gt_opt_m, _ = build_mosaic(gt_paths, 48, 32)
    gt_opt_ev = lift_gt_to_0ev(gt_opt_m, opt_sub_mask[0], src_opt_med)
    gt_opt_sub_lab = srgb_u8_to_lab_f32(gt_opt_ev[opt_sub_mask[1]])

    gt_val_m, _ = build_mosaic(gt_paths, 72, 48)
    gt_val_ev = lift_gt_to_0ev(gt_val_m, val_mask, src_val_med)
    gt_val_ev_lab = srgb_u8_to_lab_f32(gt_val_ev[val_mask])

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        cand_fs = tmp / "cand.fs"
        out_opt_ppm = tmp / "out_opt.ppm"
        out_val_ppm = tmp / "out_val.ppm"
        out_w_ppm = tmp / "out_w.ppm"

        bef = eval_validation(orig_text, cand_fs, val_src_ppm, out_val_ppm, white_ppm, out_w_ppm,
                              val_mask, src_val_med, src_val_p98, gt_val_ev_lab)

        rec = parse_fs(fs_path)
        is_bw = (rec["SAT"] == 0)
        eval_count = 0

        ev_weight = [1]  # 1 during phase 1/2, tighter during phase 3

        def loss_fn(r):
            nonlocal eval_count
            eval_count += 1
            cand_fs.write_text(format_fs(r))
            subprocess.run([str(SHIP3), str(opt_src_ppm), str(cand_fs), str(out_opt_ppm)],
                           check=True, stdout=subprocess.DEVNULL)
            out_arr = read_ppm_rgb(out_opt_ppm)
            out_sub = out_arr[opt_sub_mask[1]]
            ol = lin_luma_u8(out_sub)
            med_ev = math.log2(max(float(np.median(ol)), 1e-6) / max(src_opt_med, 1e-6))
            p98_ev = math.log2(max(float(np.percentile(ol, 98)), 1e-6) / max(src_opt_p98, 1e-6))
            lo = srgb_u8_to_lab_f32(out_sub)
            de = ciede2000_f32(lo, gt_opt_sub_lab)
            mean_de = float(de.mean())
            p95_de = float(np.percentile(de, 95))
            if ev_weight[0] == 1:
                ev_pen = 20.0 * max(0.0, abs(med_ev) - 0.020) ** 2 + 1.5 * abs(med_ev)
            else:
                ev_pen = 60.0 * max(0.0, abs(med_ev) - 0.012) ** 2 + 4.0 * abs(med_ev)
            p98_pen = 80.0 * max(0.0, p98_ev - 0.00) ** 2
            sp = 0.0004 * smooth_pen_curve(r["CURVE"])
            if not is_bw:
                sp += 0.0004 * (smooth_pen_curve(r["CURVE_R"]) + smooth_pen_curve(r["CURVE_G"]) + smooth_pen_curve(r["CURVE_B"]))
                sp += 0.0003 * smooth_pen_hue(r["HUE_SAT"]) + 0.0010 * smooth_pen_hue(r["HUE_ROT"]) + 0.0005 * smooth_pen_hue(r["HUE_LUM"])
            return mean_de + 0.05 * p95_de + ev_pen + p98_pen + sp

        best_loss = loss_fn(rec)

        def optimize_curves_and_split(steps):
            nonlocal best_loss
            curve_keys = ["CURVE"] if is_bw else ["CURVE", "CURVE_R", "CURVE_G", "CURVE_B"]
            for step in steps:
                # Curves
                for ck in curve_keys:
                    for idx in range(9):
                        old_arr = list(rec[ck])
                        for d in (step, -step):
                            rec[ck] = list(old_arr)
                            rec[ck][idx] += d
                            clamp_monotonic(rec[ck])
                            if rec[ck] == old_arr:
                                continue
                            l = loss_fn(rec)
                            if l < best_loss - 1e-5:
                                best_loss = l
                                old_arr = list(rec[ck])
                                break
                        else:
                            rec[ck] = old_arr
                # Split tone
                for sk in ("SPLIT_SH", "SPLIT_MID", "SPLIT_HI"):
                    for idx in range(3):
                        old_v = rec[sk][idx]
                        for d in (step, -step):
                            nv = max(-45, min(45, old_v + d))
                            if nv == old_v:
                                continue
                            rec[sk][idx] = nv
                            l = loss_fn(rec)
                            if l < best_loss - 1e-5:
                                best_loss = l
                                old_v = nv
                                break
                        else:
                            rec[sk][idx] = old_v
                # SAT
                if not is_bw:
                    old_s = rec["SAT"]
                    for d in (step, -step):
                        ns = max(30, min(180, old_s + d))
                        if ns == old_s:
                            continue
                        rec["SAT"] = ns
                        l = loss_fn(rec)
                        if l < best_loss - 1e-5:
                            best_loss = l
                            break
                        rec["SAT"] = old_s

        # Phase 1: Tone, Channel Curves, Split-Tone, SAT (two passes to resolve CURVE vs RGB coupling)
        optimize_curves_and_split([10, 5, 2, 1])
        optimize_curves_and_split([4, 2, 1])

        # Phase 2: 48-sector HSL (Coarse 12 bands -> Fine 24 bands)
        if not is_bw:
            kernels_12 = make_band_kernels(12, 4.0)
            kernels_24 = make_band_kernels(24, 2.0)
            phases = [
                (kernels_12, [("HUE_SAT", [12, 6, 3, 1], 30, 180),
                              ("HUE_ROT", [6, 3, 1], -35, 35),
                              ("HUE_LUM", [8, 4, 2, 1], 60, 140)]),
                (kernels_24, [("HUE_SAT", [6, 3, 1], 30, 180),
                              ("HUE_ROT", [3, 1], -35, 35),
                              ("HUE_LUM", [4, 2, 1], 60, 140)]),
            ]
            for kernels, specs in phases:
                for hk, hsteps, lo_b, hi_b in specs:
                    for step in hsteps:
                        for w in kernels:
                            old_h = list(rec[hk])
                            for d in (step, -step):
                                cand_h = [max(lo_b, min(hi_b, int(round(old_h[s] + d * w[s])))) for s in range(48)]
                                if cand_h == old_h:
                                    continue
                                rec[hk] = cand_h
                                l = loss_fn(rec)
                                if l < best_loss - 1e-5:
                                    best_loss = l
                                    old_h = cand_h
                                    break
                            else:
                                rec[hk] = old_h

        # Phase 3: Tight EV polish on tone + split + SAT
        ev_weight[0] = 2
        best_loss = loss_fn(rec)
        optimize_curves_and_split([4, 2, 1])

        cand_text = format_fs(rec)
        aft = eval_validation(cand_text, cand_fs, val_src_ppm, out_val_ppm, white_ppm, out_w_ppm,
                              val_mask, src_val_med, src_val_p98, gt_val_ev_lab)

    accepted = (
        aft["ev_de_mean"] < bef["ev_de_mean"]
        and abs(aft["med_ev"]) <= 0.03
        and aft["p98_ev"] <= 0.02
    )
    if apply_changes and accepted:
        fs_path.write_text(cand_text)

    dt = time.time() - t0
    return {
        "name": name, "fs_name": fs_name,
        "bef": bef, "aft": aft,
        "accepted": accepted, "evals": eval_count, "sec": dt,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stocks", nargs="*", help="Subset of .fs basenames (e.g. EKT25 C200) or 'all21'")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--apply", action="store_true", help="Write accepted .fs recipes")
    parser.add_argument("--eval-all28", action="store_true", help="Evaluate all 28 stocks on 102 images after run")
    args = parser.parse_args()

    ref_files = sorted(p.name for p in (GT2048 / "Portra_400/images").glob("*.jpg"))
    frames = [f for f in ref_files if (BATCH110B / f).exists()]
    assert len(frames) == 102, f"Expected 102 frames, found {len(frames)}"

    src_paths = [BATCH110B / f for f in frames]
    opt_src_m, opt_mask = build_mosaic(src_paths, 48, 32)
    opt_sub = np.zeros_like(opt_mask)
    opt_sub[::2, ::2] = opt_mask[::2, ::2]
    src_opt_med = float(np.median(lin_luma_u8(opt_src_m[opt_mask])))
    src_opt_p98 = float(np.percentile(lin_luma_u8(opt_src_m[opt_mask]), 98))

    val_src_m, val_mask = build_mosaic(src_paths, 72, 48)
    src_val_med = float(np.median(lin_luma_u8(val_src_m[val_mask])))
    src_val_p98 = float(np.percentile(lin_luma_u8(val_src_m[val_mask]), 98))

    stock_map = {fs: item for item in ALL_28_STOCKS for fs in (item[1], item[1].replace(".fs", ""))}
    if not args.stocks or args.stocks == ["all21"]:
        targets = [stock_map[s] for s in TARGET_21]
    else:
        targets = [stock_map[s] for s in args.stocks]

    with tempfile.TemporaryDirectory() as shared_td:
        std = Path(shared_td)
        opt_src_ppm = std / "opt_src.ppm"
        val_src_ppm = std / "val_src.ppm"
        white_ppm = std / "white.ppm"
        Image.fromarray(opt_src_m).save(opt_src_ppm, format="PPM")
        Image.fromarray(val_src_m).save(val_src_ppm, format="PPM")
        Image.fromarray(np.full((16, 16, 3), 255, dtype=np.uint8)).save(white_ppm, format="PPM")

        t_start = time.time()
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            results = list(ex.map(
                lambda item: recalibrate_stock(
                    item, frames, opt_src_ppm, (opt_mask, opt_sub), src_opt_med, src_opt_p98,
                    val_src_ppm, val_mask, src_val_med, src_val_p98, white_ppm, args.apply
                ),
                targets,
            ))

        print(f"\nCompleted {len(results)} stocks on {len(frames)} frames in {time.time() - t_start:.1f}s (apply={args.apply})")
        print("| Stock | File | EV-Match dE (bef->aft) | ColOnly dE (bef->aft) | L-only (bef->aft) | P95 (bef->aft) | MedEV | P98EV | W(Y) | Evals | OK |")
        print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
        for r in results:
            b, a = r["bef"], r["aft"]
            ok = "APPLY" if (args.apply and r["accepted"]) else ("PASS" if r["accepted"] else "REJECT")
            print(
                f"| {r['name']} | {r['fs_name']} | "
                f"{b['ev_de_mean']:.2f}->{a['ev_de_mean']:.2f} | "
                f"{b['de_C']:.2f}->{a['de_C']:.2f} | "
                f"{b['de_L']:.2f}->{a['de_L']:.2f} | "
                f"{b['ev_de_p95']:.2f}->{a['ev_de_p95']:.2f} | "
                f"{a['med_ev']:+.2f} | {a['p98_ev']:+.2f} | {a['white_y']} | {r['evals']} | {ok} |"
            )

        if args.eval_all28:
            def eval_one_28(item):
                name, fs_name, gt_dir = item
                fs_path = FILMS_DIR / fs_name
                gt_paths = [GT2048 / gt_dir / "images" / f for f in frames]
                gt_val_m, _ = build_mosaic(gt_paths, 72, 48)
                gt_val_ev = lift_gt_to_0ev(gt_val_m, val_mask, src_val_med)
                gt_val_ev_lab = srgb_u8_to_lab_f32(gt_val_ev[val_mask])
                with tempfile.TemporaryDirectory() as td2:
                    t2 = Path(td2)
                    res = eval_validation(
                        fs_path.read_text(), t2 / "f.fs", val_src_ppm, t2 / "out.ppm",
                        white_ppm, t2 / "w.ppm", val_mask, src_val_med, src_val_p98, gt_val_ev_lab
                    )
                return name, fs_name, res

            with ThreadPoolExecutor(max_workers=args.workers) as ex:
                all28 = list(ex.map(eval_one_28, ALL_28_STOCKS))
            all28.sort(key=lambda x: x[2]["ev_de_mean"])
            print("\n=== FULL 28-STOCK SCOREBOARD (102 FRAMES, 0 EV CANON-MATCHED) ===")
            print("| Stock | File | EV-Match dE | ColOnly dE | L-only dE | P95 dE | MedEV | P98EV | W(Y) |")
            print("|---|---|---:|---:|---:|---:|---:|---:|---:|")
            for name, fs_name, res in all28:
                print(
                    f"| {name} | {fs_name} | {res['ev_de_mean']:.2f} | {res['de_C']:.2f} | "
                    f"{res['de_L']:.2f} | {res['ev_de_p95']:.2f} | {res['med_ev']:+.2f} | "
                    f"{res['p98_ev']:+.2f} | {res['white_y']} |"
                )
            avg_de = float(np.mean([x[2]["ev_de_mean"] for x in all28]))
            avg_c = float(np.mean([x[2]["de_C"] for x in all28]))
            under3 = sum(1 for x in all28 if x[2]["ev_de_mean"] < 3.0)
            print(f"SUMMARY_28_102: avg_EVMatch={avg_de:.2f}, avg_ColOnly={avg_c:.2f}, under_3.0={under3}/28")


if __name__ == "__main__":
    main()
