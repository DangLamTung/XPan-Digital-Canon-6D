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
CURVE 0,11 32,29 64,58 96,75 128,111 160,156 192,173 224,189 255,242
CURVE_R 0,16 32,37 64,70 96,105 128,134 160,167 192,202 224,233 255,255
CURVE_G 0,6 32,26 64,55 96,87 128,118 160,155 192,193 224,221 255,254
CURVE_B 0,11 32,38 64,65 96,97 128,125 160,154 192,188 224,217 255,250
SAT 70
HUE_SAT 0,42,0,30,101,94,101,99,90,29,55,69,73,78,79,75,76,75,76,78,78,81,84,84,84,85,85,85,83,82,80,81,81,82,83,82,83,87,87,87,88,90,90,90,93,94,94,25
HUE_ROT +11.7,+6.2,+3.6,+0.8,-1.1,-0.7,-0.9,-3.8,+3.7,+28.3,+4.5,-7.3,-6.3,-8.2,-10.2,-12.6,-15.3,-15.2,-15.1,-14.6,-14.1,-13.3,-12.3,-11.5,+3.5,+4.3,+4.8,+5.1,+5.2,+5.4,+5.4,+5.8,+6.3,+6.0,+5.7,+5.6,+3.7,+3.9,+4.2,+4.4,+4.6,+6.1,+7.4,+8.6,+10.1,+11.1,+12.3,+12.7
HUE_LUM 103,103,103,103,99,98,95,95,96,103,104,104,102,103,103,103,103,105,106,104,104,104,102,103,102,101,101,99,100,101,100,99,98,99,100,102,95,97,96,97,98,97,96,95,96,98,101,103
SPLIT_MID 2,-1,0
SPLIT_HI 0,1,1
SPLIT_HI 0,1,1
HALATION  24 238 10
HAL_TINT  255,80,40
GRAIN     8
GRAIN_SIZE 10

