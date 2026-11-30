#!/usr/bin/env python3
"""Render 4-scene Dehancer (0 EV) | Ours (12x17x17) | dE00 error map boards
and metrics.json for all 28 EV-normalized & re-calibrated analog/B&W stocks,
plus docs/img/dehancer_compare.jpg and renders/stocks/summary_28_stocks.json.
"""

import json
import math
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from recalib_ev0_ship3 import (
    BATCH110B,
    FILMS_DIR,
    GT2048,
    ROOT,
    SHIP3,
    build_mosaic,
    ciede2000_f32,
    eval_validation,
    lin_luma_u8,
    read_ppm_rgb,
    srgb_u8_to_lab_f32,
)

RENDERS_STOCKS = ROOT / "renders/stocks"
DOCS_COMPARE = ROOT / "docs/img/dehancer_compare.jpg"

# (Display Name, Folder Name, Brand, .fs file, gt2048 directory)
STOCKS_28 = [
    ("Portra 400",     "Portra-400",      "kodak",     "portra.fs",  "Portra_400"),
    ("Portra 160",     "Portra-160",      "kodak",     "P160.fs",    "Portra_160"),
    ("Portra 160NC",   "Portra-160NC",    "kodak",     "P160NC.fs",  "Portra_160NC"),
    ("Portra 160VC",   "Portra-160VC",    "kodak",     "P160VC.fs",  "Portra_160VC"),
    ("Portra 800",     "Portra-800",      "kodak",     "P800.fs",    "Portra_800"),
    ("Gold 200",       "Gold-200",        "kodak",     "gold.fs",    "Gold_200"),
    ("ColorPlus 200",  "ColorPlus-200",   "kodak",     "CP200.fs",   "Color_Plus_200"),
    ("Ektar 100",      "Ektar-100",       "kodak",     "EK100.fs",   "Ektar_100"),
    ("Ektachrome E100","Ektachrome-E100", "kodak",     "E100.fs",    "Ektachrome_E100"),
    ("Kodachrome 64",  "Kodachrome-64",   "kodak",     "KCHR64.fs",  "Kodachrome_64"),
    ("Pro 400H",       "Pro-400H",        "fujifilm",  "400H.fs",    "Pro_400H"),
    ("Superia 200",    "Superia-200",     "fujifilm",  "SUP200.fs",  "Fujicolor_Superia_200_+_3513"),
    ("Provia 100F",    "Provia-100F",     "fujifilm",  "provia.fs",  "Provia_100F"),
    ("Velvia 50",      "Velvia-50",       "fujifilm",  "velvia.fs",  "Velvia_50"),
    ("Velvia 100",     "Velvia-100",      "fujifilm",  "V100.fs",    "Velvia_100"),
    ("CineStill 50D",  "CineStill-50D",   "cinestill", "50D.fs",     "Cinestill_50D"),
    ("CineStill 800T", "CineStill-800T",  "cinestill", "800T.fs",    "Cinestill_800T"),
    ("Acros 100",      "Acros-100",       "fujifilm",  "acros.fs",   "Acros_100"),
    ("HP5 Plus",       "HP5-Plus",        "ilford",    "HP5.fs",     "HP5_400"),
    ("XP2 Super",      "XP2-Super",       "ilford",    "XP2.fs",     "XP2_400"),
    ("Fujicolor C200", "Fujicolor-C200",  "fujifilm",  "C200.fs",    "Fujicolor_C200_+_3513"),
    ("Aerocolor IV 125","Aerocolor-IV",   "kodak",     "AERO.fs",    "Kodak_Aerocolor_IV_125"),
    ("Double-X 5222",  "Double-X-5222",   "kodak",     "DX5222.fs",  "Kodak_Double-X_5222"),
    ("Ektar 25",       "Ektar-25",        "kodak",     "EKT25.fs",   "Kodak_Ektar_25_+_Endura"),
    ("Plus-X Pan 125", "Plus-X-125",      "kodak",     "PLUSX.fs",   "Kodak_Plus-X_Pan_125"),
    ("Pro Image 100",  "Pro-Image-100",   "kodak",     "PROIMG.fs",  "Kodak_Pro_Image_100"),
    ("Supra 100",      "Supra-100",       "kodak",     "SUPRA.fs",   "Kodak_Supra_100_+_2383"),
    ("Ultramax 400",   "Ultramax-400",    "kodak",     "UMAX.fs",    "Kodak_Ultramax_400_+_Endura"),
]

BOARD_SCENES = [
    ("001_IMG_6883.jpg", "portrait / skin"),
    ("015_IMG_8215.jpg", "portrait + umbrella"),
    ("018_IMG_1553.jpg", "sea + sky"),
    ("054_IMG_6176.jpg", "foliage / flowers"),
]

BAND_EDGES = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 1e9]
BAND_LABELS = ["0-1", "1-2", "2-3", "3-4", "4-5", "5-6", "6-8", "8-10", "10+"]
BAND_COLORS = np.array([
    [29, 53, 135],   # 0-1 deep blue
    [29, 134, 214],  # 1-2 blue
    [32, 158, 126],  # 2-3 teal
    [52, 168, 50],   # 3-4 green
    [142, 200, 36],  # 4-5 lime
    [231, 220, 41],  # 5-6 yellow
    [242, 154, 30],  # 6-8 orange
    [224, 76, 31],   # 8-10 red-orange
    [157, 11, 21],   # 10+ dark red
], dtype=np.uint8)


def load_fonts():
    cands = [
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for fp in cands:
        if Path(fp).exists():
            try:
                return (
                    ImageFont.truetype(fp, 20),
                    ImageFont.truetype(fp, 15),
                    ImageFont.truetype(fp, 13),
                )
            except Exception:
                pass
    d = ImageFont.load_default()
    return d, d, d


def make_heatmap(de_map: np.ndarray) -> Image.Image:
    bins = np.digitize(de_map, BAND_EDGES[1:-1], right=False)
    rgb = BAND_COLORS[bins]
    return Image.fromarray(rgb, mode="RGB")


def compute_gt_gamma(gt_u8: np.ndarray, valid_mask: np.ndarray, target_med_lin: float) -> float:
    gt_v = gt_u8[valid_mask]
    gt_f_v = np.clip(gt_v.astype(np.float32) / 255.0, 0.0, 1.0)
    lo, hi = 0.25, 2.00
    for _ in range(22):
        mid = 0.5 * (lo + hi)
        cand_v = np.clip((gt_f_v ** mid) * 255.0 + 0.5, 0, 255).astype(np.uint8)
        med = float(np.median(lin_luma_u8(cand_v)))
        if med < target_med_lin:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def draw_footer(draw, w, y_foot, font_sm):
    x = 12
    draw.text((x, y_foot), "dE00 band:", fill=(70, 70, 75), font=font_sm)
    x += 82
    for lbl, col in zip(BAND_LABELS, BAND_COLORS):
        draw.rectangle([x, y_foot + 2, x + 22, y_foot + 14], fill=tuple(int(c) for c in col), outline=(180, 180, 185))
        x += 26
        draw.text((x, y_foot), lbl, fill=(70, 70, 75), font=font_sm)
        x += 34
    right_txt = "columns: Dehancer (0 EV)  |  Ours (12x17x17)  |  dE00 error map"
    bbox = draw.textbbox((0, 0), right_txt, font=font_sm)
    rw = bbox[2] - bbox[0]
    draw.text((w - rw - 12, y_foot), right_txt, fill=(85, 85, 90), font=font_sm)


def render_one_stock(item, frames, src_boards, val_src_ppm, val_mask, src_val_med, src_val_p98, white_ppm):
    name, folder, brand, fs_name, gt_dir = item
    fs_path = FILMS_DIR / fs_name
    out_dir = RENDERS_STOCKS / folder
    out_dir.mkdir(parents=True, exist_ok=True)

    # Verify all 4 board scenes exist
    for fname, _ in BOARD_SCENES:
        assert (GT2048 / gt_dir / "images" / fname).exists(), f"Missing {gt_dir}/images/{fname}"

    gt_paths = [GT2048 / gt_dir / "images" / f for f in frames]
    gt_val_m, _ = build_mosaic(gt_paths, 72, 48)
    g_gt = compute_gt_gamma(gt_val_m, val_mask, src_val_med)
    gt_val_f = np.clip(gt_val_m.astype(np.float32) / 255.0, 0.0, 1.0)
    gt_val_ev = np.clip((gt_val_f ** g_gt) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    gt_val_ev_lab = srgb_u8_to_lab_f32(gt_val_ev[val_mask])

    font_hd, font_sub, font_sm = load_fonts()

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        # 102-frame metrics (all valid px + median/mean/p95)
        res = eval_validation(
            fs_path.read_text(), tmp / "f.fs", val_src_ppm, tmp / "val_out.ppm",
            white_ppm, tmp / "w.ppm", val_mask, src_val_med, src_val_p98, gt_val_ev_lab
        )
        out_val_v = read_ppm_rgb(tmp / "val_out.ppm")[val_mask]
        de_all = ciede2000_f32(srgb_u8_to_lab_f32(out_val_v), gt_val_ev_lab)
        ev_de_median = float(np.median(de_all))

        # Render 4 board rows (480x320)
        TW, TH, GAP, PAD = 480, 320, 8, 12
        W = PAD * 2 + TW * 3 + GAP * 2  # 1480
        HEADER_H = 38
        SUB_H = 24
        ROW_H = SUB_H + TH + 10
        FOOT_H = 28
        H = HEADER_H + ROW_H * len(BOARD_SCENES) + FOOT_H

        board = Image.new("RGB", (W, H), (255, 255, 255))
        draw = ImageDraw.Draw(board)
        hdr = (
            f"{name} (12x17x17 Lattice · {fs_name})  |  "
            f"102-frame EV-Match {res['ev_de_mean']:.2f} · ColOnly {res['de_C']:.2f} · P95 {res['ev_de_p95']:.2f}"
        )
        draw.text((PAD, 9), hdr, fill=(20, 20, 24), font=font_hd)

        board_metrics = []
        strip_row = None

        for r_idx, (fname, desc) in enumerate(BOARD_SCENES):
            src_im, src_ppm_p = src_boards[fname]
            gt_im = ImageOps.exif_transpose(Image.open(GT2048 / gt_dir / "images" / fname)).convert("RGB")
            gt_im = ImageOps.fit(gt_im, (TW, TH), method=Image.LANCZOS)
            gt_f = np.clip(np.asarray(gt_im, np.float32) / 255.0, 0.0, 1.0)
            gt_ev_arr = np.clip((gt_f ** g_gt) * 255.0 + 0.5, 0, 255).astype(np.uint8)
            gt_ev_im = Image.fromarray(gt_ev_arr)

            out_p = tmp / f"row_{r_idx}.ppm"
            subprocess.run([str(SHIP3), str(src_ppm_p), str(fs_path), str(out_p)], check=True, stdout=subprocess.DEVNULL)
            out_arr = read_ppm_rgb(out_p)
            out_im = Image.fromarray(out_arr)

            de_map = ciede2000_f32(srgb_u8_to_lab_f32(out_arr), srgb_u8_to_lab_f32(gt_ev_arr))
            hmap_im = make_heatmap(de_map)

            m_mean = float(de_map.mean())
            m_med = float(np.median(de_map))
            m_p90 = float(np.percentile(de_map, 90))
            board_metrics.append({
                "frame": fname,
                "desc": desc,
                "mean": round(m_mean, 2),
                "median": round(m_med, 2),
                "p90": round(m_p90, 2),
            })

            y_top = HEADER_H + r_idx * ROW_H
            sub_txt = f"{fname} ({desc}) · mean {m_mean:.2f} · median {m_med:.2f} · p90 {m_p90:.2f}"
            draw.text((PAD, y_top + 2), sub_txt, fill=(45, 45, 50), font=font_sub)

            y_img = y_top + SUB_H
            board.paste(gt_ev_im, (PAD, y_img))
            board.paste(out_im, (PAD + TW + GAP, y_img))
            board.paste(hmap_im, (PAD + (TW + GAP) * 2, y_img))

            if r_idx == 0 and fs_name == "provia.fs":
                strip_row = (sub_txt, gt_ev_im, out_im, hmap_im, board_metrics[0])

        draw_footer(draw, W, H - FOOT_H + 5, font_sm)
        board.save(out_dir / "board.jpg", format="JPEG", quality=92)

        if strip_row is not None:
            sub_txt, gt_ev_im, out_im, hmap_im, m0 = strip_row
            HS = HEADER_H + SUB_H + TH + 10 + FOOT_H
            strip = Image.new("RGB", (W, HS), (255, 255, 255))
            sd = ImageDraw.Draw(strip)
            sd.text((PAD, 9), hdr, fill=(20, 20, 24), font=font_hd)
            sd.text((PAD, HEADER_H + 2), sub_txt, fill=(45, 45, 50), font=font_sub)
            strip.paste(gt_ev_im, (PAD, HEADER_H + SUB_H))
            strip.paste(out_im, (PAD + TW + GAP, HEADER_H + SUB_H))
            strip.paste(hmap_im, (PAD + (TW + GAP) * 2, HEADER_H + SUB_H))
            draw_footer(sd, W, HS - FOOT_H + 5, font_sm)
            strip.save(DOCS_COMPARE, format="JPEG", quality=92)
            print(f"PROVIA_COMPARE_STRIP: {m0}")

        metrics = {
            "stock": name,
            "brand": brand,
            "fs": fs_name,
            "folder": folder,
            "corpus_102": {
                "n": len(frames),
                "ev_de_mean": round(res["ev_de_mean"], 2),
                "ev_de_median": round(ev_de_median, 2),
                "ev_de_p95": round(res["ev_de_p95"], 2),
                "col_only_mean": round(res["de_C"], 2),
                "l_only_mean": round(res["de_L"], 2),
                "med_ev": round(res["med_ev"], 3),
                "p98_ev": round(res["p98_ev"], 3),
                "white_y": int(res["white_y"]),
                "gt_0ev_gamma": round(g_gt, 4),
            },
            "board": board_metrics,
        }
        (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
        return metrics


def main():
    ref_files = sorted(p.name for p in (GT2048 / "Portra_400/images").glob("*.jpg"))
    frames = [f for f in ref_files if (BATCH110B / f).exists()]
    assert len(frames) == 102

    val_src_m, val_mask = build_mosaic([BATCH110B / f for f in frames], 72, 48)
    src_val_med = float(np.median(lin_luma_u8(val_src_m[val_mask])))
    src_val_p98 = float(np.percentile(lin_luma_u8(val_src_m[val_mask]), 98))

    with tempfile.TemporaryDirectory() as td:
        std = Path(td)
        val_src_ppm = std / "val_src.ppm"
        white_ppm = std / "white.ppm"
        Image.fromarray(val_src_m).save(val_src_ppm, format="PPM")
        Image.fromarray(np.full((16, 16, 3), 255, dtype=np.uint8)).save(white_ppm, format="PPM")

        src_boards = {}
        for fname, _ in BOARD_SCENES:
            im = ImageOps.exif_transpose(Image.open(BATCH110B / fname)).convert("RGB")
            im = ImageOps.fit(im, (480, 320), method=Image.LANCZOS)
            p = std / f"src_{fname}.ppm"
            im.save(p, format="PPM")
            src_boards[fname] = (im, p)

        with ThreadPoolExecutor(max_workers=6) as ex:
            all_metrics = list(ex.map(
                lambda item: render_one_stock(
                    item, frames, src_boards, val_src_ppm, val_mask, src_val_med, src_val_p98, white_ppm
                ),
                STOCKS_28,
            ))

    all_metrics.sort(key=lambda m: m["corpus_102"]["ev_de_mean"])
    (RENDERS_STOCKS / "summary_28_stocks.json").write_text(json.dumps(all_metrics, indent=2) + "\n")

    print(f"Rendered {len(all_metrics)} boards + metrics.json.")
    for m in all_metrics:
        c = m["corpus_102"]
        print(f"{m['stock']:<18} {m['fs']:<11} {m['brand']:<9} EV={c['ev_de_mean']:.2f} Col={c['col_only_mean']:.2f} P95={c['ev_de_p95']:.2f} MedEV={c['med_ev']:+.2f}")


if __name__ == "__main__":
    main()
