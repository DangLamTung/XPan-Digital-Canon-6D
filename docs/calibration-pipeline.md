# Calibration pipeline, and what in it is verified

## What exists in this repository

| piece | path | state |
|---|---|---|
| the bake the camera runs | `se/hosttest/ship3` (12 × 17 × 17 YUV lattice) | exists, used by the evaluator |
| scorer | `tools/eval_gt_stock.py` (`--stock --fs --gt --out`) | exists, writes `metrics.json` |
| engine-in-the-loop fitter | `tools/calibrate_stock.py` | **new**: 7 knobs, hill climb |
| Fujifilm reference LUTs | `test_suite/fuji_luts_abpy/*.cube` | exists |
| real Fuji frames | `test_suite/fuji_real/` | exists |
| benchmark runner | `test_suite/run_benchmark.py` | exists |
| Dehancer corpora | `gt2048/<stock>/images` + `colorchecker.jpg` | 28 stocks |

## Order the tables apply in (from `se/engine/look.c`)

1. `CURVE` — master tone, before everything
2. `CURVE_R`, `CURVE_G`, `CURVE_B` — per-channel tone
3. `SAT` + 48 hue sectors (`HUE_SAT`, `HUE_ROT`, `HUE_LUM`)
4. `SPLIT_SH`, `SPLIT_MID`, `SPLIT_HI`

Because `CURVE` runs first, raising it for a 0 EV match moves the operating
point of every later stage. That is the mechanism behind a high `L-only` error
after an EV normalisation done on `CURVE` alone.

## What has actually been measured, and stored

`renders/stocks/*/metrics.json` holds the only reproducible scores: 20 stocks,
format `corpus_101 {n, mean, median, pass5, skin}`. Anything not in those files
is not reproducible from the repository, including several numbers that have
circulated in notes (EKT25 5.56, C200 4.77, SUPRA 4.69) — those three recipes
exist in `films/` but **have no stored measurement**.

## What `tools/calibrate_stock.py` does today

Renders the recipe through `ship3` for N frames of a corpus, scores with
CIEDE2000, and hill-climbs seven knobs written straight into the `.fs` text:
master gamma, per-channel gamma (×3), `SAT`, `SPLIT_HI`, `SPLIT_SH`.

Measured on Velvia 50:

```
fit on 8 frames     5.43 -> 3.54
re-scored on 102    4.18   (was 4.41 in metrics.json)
```

So the loop works and generalises weakly: 0.23 of real improvement. The search
is the limitation, not the measurement.

## The next step, in order

1. Widen the parameterisation to 9 free knots on all four curves, `SPLIT_*` per
   channel, and `SAT`; optimise with Powell/SLSQP instead of hill climb.
2. Fit 48 hue sectors in a second phase, with circular smoothing.
3. Re-score on the full corpus after each phase and keep a recipe only if the
   stored number improves.

A note on integer parameters: `HUE_SAT` steps of 1 are invisible to Powell at
its default step, so the optimiser must scale them (×14 / ×8 / ×10) before
rounding to int, or it will not move at all.
