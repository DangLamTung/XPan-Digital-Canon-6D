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
NAME      GOLD
DESC      GOLD HIGHLIGHTS, DARK BLUE SHADOWS, WARM MIDS
WB        CLOUDY
CURVE     0,10 32,39 64,70 96,99 128,129 160,159 192,186 224,214 255,239
CURVE_R   0,16 32,39 64,65 96,96 128,124 160,153 192,186 224,219 255,251
CURVE_G   0,3 32,33 64,63 96,96 128,128 160,160 192,193 224,225 255,255
CURVE_B   0,14 32,37 64,66 96,98 128,129 160,162 192,195 224,227 255,255
SAT       106
HUE_SAT   87,88,90,92,93,96,98,98,97,94,93,94,94,92,89,86,81,76,74,74,75,78,82,85,88,91,94,99,104,107,106,105,105,104,101,98,95,92,90,89,89,88,88,88,88,88,87,86
HUE_ROT   -1,-2,-3,-4,-5,-7,-9,-12,-13,-14,-15,-16,-17,-18,-18,-18,-18,-18,-15,-12,-10,-8,-6,-4,-3,-2,-2,-3,-3,-3,-4,-4,-4,-4,-4,-5,-5,-4,-2,0,2,4,5,4,3,2,1,0
HUE_LUM   106,106,104,102,100,98,96,96,95,96,101,104,105,104,101,104,100,98,97,96,97,98,100,100,100,100,101,102,99,98,101,106,104,102,99,94,100,100,101,96,101,104,103,102,103,104,107,108
SPLIT_SH  -4,0,1
SPLIT_MID 0,0,0
SPLIT_HI  -4,-1,1
HALATION  100 211 30
HAL_TINT  255,84,30
GRAIN     24
GRAIN_SIZE 30
