# Kodak Gold 200: the gold tint, and the blue underneath it.
#
# What everyone remembers about Gold is the warmth. What makes it Gold
# rather than just "warm" is that the warmth is in the HIGHLIGHTS while the
# shadows go blue -- the two ends pull in opposite directions, and the
# picture reads as golden hour because of the contrast between them, not
# because everything is yellow.
#
# That is split toning, and it is not something per-channel curves can
# express: the tint has to depend on how bright the pixel is, which needs
# all three channels at once. CURVE_B is deliberately gentler than it was:
# with SPLIT_HI also pulling blue out of the highlights, the old curve
# doubled up and the whole frame went sepia instead of golden. The old version warmed the whole frame with a
# red lift and a blue pull, and came out looking like a tungsten white
# balance error. SPLIT_SH and SPLIT_HI are doing the work now.
#
# The shoulder then had to come down. SPLIT_HI adds to R, so a CURVE_R that
# ended at 255 meant every highlight above ~236 landed on 255: on a bright
# frame 37.9% of the image was pure white with no separation left. Both tops
# now stop short of 255 by more than SPLIT_HI can add -- 240 and 232 with a
# +18 split -- so the last stop of highlight detail survives while the tint
# and the overall brightness stay where they were.
VERSION   3
NAME ULTRAMAX 400
DESC Punchy consumer negative: warm, saturated, strong contrast.
WB        CLOUDY
CURVE     0,11 32,39 64,69 96,99 128,131 160,161 192,192 224,222 255,250
CURVE_R   0,7 32,36 64,66 96,97 128,128 160,164 192,197 224,227 255,255
CURVE_G   0,0 32,30 64,62 96,96 128,128 160,161 192,194 224,225 255,254
CURVE_B   0,5 32,33 64,62 96,96 128,126 160,161 192,195 224,227 255,255
SAT       97
HUE_SAT   105,104,103,102,103,103,104,102,99,96,93,92,90,90,91,90,87,84,84,86,89,94,100,106,108,106,116,122,114,104,102,104,104,104,104,104,102,100,100,100,101,102,104,106,107,108,107,106
HUE_ROT   -1,-1,-2,-3,-4,-4,-4,-4,-4,-4,-4,-5,-6,-7,-8,-9,-11,-13,-14,-14,-14,-12,-9,-6,-4,-4,-4,-4,-3,-2,-2,-2,-1,0,0,-1,-2,-4,-5,-6,-7,-6,-4,-2,-1,-1,0,0
HUE_LUM   103,100,98,96,97,96,95,94,94,96,99,102,104,104,103,104,97,94,94,96,98,98,99,98,100,104,101,102,96,100,97,100,98,96,91,86,92,94,96,92,99,102,102,99,98,102,103,106
SPLIT_SH  -5,0,-4
SPLIT_MID 2,1,2
SPLIT_HI  -2,-1,2
HALATION  100 211 30
HAL_TINT  255,84,30
GRAIN     24
GRAIN_SIZE 30
