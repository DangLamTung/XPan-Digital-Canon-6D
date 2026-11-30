# Kodak Kodachrome 64: deep reds, dark blue shadows, rich mids.
#
# Kodachrome's look is mostly its cyan dye: blue is pulled hard (B curve
# 64,56 and 128,118) while red sits 6-8 levels high through the middle.  That
# is the "deep reds, dark blue shadows" everyone describes, and it is a pair of
# curves, not a global temperature.  ROT +8 on red toward orange keeps skin
# from going pink against all that red.
#
VERSION   3
NAME      KODACHROME 64
DESC      DEEP REDS, DARK BLUE SHADOWS, RICH MIDS
WB        DAYLIGHT
CURVE     0,4 32,35 64,67 96,99 128,133 160,167 192,197 224,228 255,255
CURVE_R   0,23 32,46 64,74 96,104 128,134 160,164 192,196 224,226 255,255
CURVE_G   0,0 32,26 64,58 96,89 128,122 160,155 192,188 224,222 255,255
CURVE_B   0,24 32,47 64,72 96,99 128,128 160,157 192,187 224,219 255,251
SAT       96
HUE_SAT   97,100,101,100,100,100,98,94,90,86,83,80,77,76,77,78,78,78,77,78,79,80,82,84,86,86,85,84,84,84,83,82,81,81,82,83,84,86,88,90,91,92,92,92,93,94,94,94
HUE_ROT   8,4,1,0,0,0,0,0,-1,-4,-4,-4,-5,-6,-7,-8,-9,-10,-11,-12,-12,-10,-10,-12,-2,4,6,6,5,5,5,6,6,6,5,4,3,3,4,5,6,7,8,9,10,10,10,10
HUE_LUM   102,102,102,102,100,100,97,96,97,100,100,102,102,104,104,104,104,104,103,102,102,103,102,102,102,102,102,101,102,102,101,100,99,98,97,100,99,98,96,95,93,94,96,97,99,100,101,102
SPLIT_SH  -2,-2,-1
SPLIT_MID -1,1,2
SPLIT_HI  5,0,3
HALATION  24 238 10
HAL_TINT  255,80,40
GRAIN     8
GRAIN_SIZE 10

