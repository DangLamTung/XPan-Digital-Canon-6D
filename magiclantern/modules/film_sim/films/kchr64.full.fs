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
CURVE 0,0 32,13 64,48 96,68 128,131 160,141 192,180 224,219 255,255
CURVE_R 0,17 32,38 64,70 96,101 128,133 160,169 192,199 224,238 255,255
CURVE_G 0,0 32,24 64,56 96,77 128,120 160,156 192,187 224,221 255,251
CURVE_B 0,18 32,36 64,65 96,97 128,122 160,156 192,184 224,220 255,252
SAT 98
HUE_SAT 106,103,99,112,100,102,101,100,102,55,70,76,78,77,76,75,75,76,77,79,80,81,82,84,85,85,84,84,83,81,81,81,81,82,83,84,86,86,86,87,86,87,88,91,92,93,93,51
HUE_ROT +29.9,+17.9,+7.0,+2.4,+0.8,+0.6,+1.0,+1.6,+27.2,+55.8,+26.0,+16.0,+5.3,-3.2,-7.6,-11.6,-13.4,-14.2,-14.1,-14.2,-13.7,-12.9,-12.2,-11.5,+3.5,+4.3,+4.8,+5.1,+5.2,+5.4,+5.4,+5.8,+6.3,+6.0,+5.7,+5.6,+3.7,+3.9,+4.2,+4.4,+4.6,+6.1,+7.4,+8.6,+10.1,+11.1,+12.3,+12.7
HUE_LUM 103,103,103,103,99,98,95,95,96,103,104,104,102,103,103,103,103,105,106,104,104,104,102,103,102,101,101,99,100,101,100,99,98,99,100,102,95,97,96,97,98,97,96,95,96,98,101,103
SPLIT_MID -1,0,2
SPLIT_HI -1,1,2
SPLIT_HI -1,1,2
HALATION  24 238 10
HAL_TINT  255,80,40
GRAIN     8
GRAIN_SIZE 10

