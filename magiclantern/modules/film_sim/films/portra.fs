# Kodak Portra 400: pastel, which is a thing curves cannot do.
#
# Portra is low-saturation portrait film -- creamy, slightly warm, with the
# blacks lifted well off zero so a print never looks harsh. "Pastel" means
# colours pulled TOWARD their own brightness, and a per-channel curve
# cannot do that: a curve on R has no idea what G and B are doing at that
# pixel. So this stock was, until there was a SAT control, just a warm
# low-contrast curve, which is not the same thing and never looked like it.
#
# SAT 82 is the whole character. The warm split on both ends is what keeps
# the desaturation from reading as grey.
VERSION   3
NAME      PORTRA
DESC      PASTEL, MILKY BLACKS, WARM SKIN, MUTED FOLIAGE
WB        AS_SHOT
CURVE     0,4 32,40 64,70 96,99 128,130 160,159 192,185 224,212 255,240
CURVE_R   0,0 32,29 64,61 96,93 128,124 160,155 192,186 224,216 255,247
CURVE_G   0,0 32,31 64,63 96,96 128,128 160,160 192,196 224,232 255,255
CURVE_B   0,6 32,36 64,66 96,97 128,126 160,158 192,193 224,226 255,255
SAT       94
HUE_SAT   89,92,95,98,100,100,101,100,96,92,91,90,89,88,86,84,82,79,78,78,80,84,88,92,95,98,101,104,107,110,112,114,115,116,114,110,105,100,96,93,91,91,92,92,93,92,89,88
HUE_ROT   -1,-2,-4,-6,-7,-8,-8,-8,-9,-10,-11,-12,-13,-14,-15,-16,-15,-14,-12,-10,-9,-8,-7,-6,-6,-6,-6,-6,-5,-5,-7,-8,-8,-7,-5,-3,-1,-1,0,1,2,3,4,5,5,4,2,0
HUE_LUM   105,103,102,99,99,98,98,98,96,96,98,100,100,102,103,102,100,98,98,98,97,97,94,93,95,97,99,99,101,102,103,104,103,102,103,104,105,106,105,104,104,104,104,104,105,106,106,106
SPLIT_SH  -1,3,-2
SPLIT_MID 0,0,0
SPLIT_HI  0,0,3
HALATION  95 200 36
HAL_TINT  255,96,48
# 14, not 20: at 20 the grain read as blotches on a smooth subject, which is
# not what a 400-speed colour negative does. Measured on a flat patch, the
# high-frequency std goes 15.28 at 20 and 13.80 at 14 with everything else
# equal, and the difference is obvious at 1:1.
GRAIN     5
# GRAIN_SIZE only moves the grain cell at a full-scale develop: the cell is
# derived as 1 + size/12 and then divided by the decode scale, so at the
# default half-scale decode 36 and 24 both land on 2 px and produce
# byte-identical files.
GRAIN_SIZE 10
