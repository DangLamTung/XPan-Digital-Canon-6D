/* The stock's white balance must survive the recipe: 800T is tungsten and
 * carries three sensor gains, 50D is daylight and carries none. */
#include <stdio.h>
#include <string.h>
#include "stock.h"
#include "wb.h"

static int load(const char *path, se_stock *s)
{
    static char buf[8192];
    FILE *f = fopen(path, "rb");
    if (!f) { printf("FAIL: cannot open %s\n", path); return 0; }
    int n = (int)fread(buf, 1, sizeof buf - 1, f);
    fclose(f);
    buf[n > 0 ? n : 0] = 0;
    if (se_stock_parse(buf, (size_t)n, s) != SE_OK) {
        printf("FAIL: %s did not parse\n", path);
        return 0;
    }
    return 1;
}

int main(void)
{
    se_stock s;
    int r = 0, g = 0, b = 0, fail = 0;

    if (!load("../../films/800T.fs", &s)) return 1;
    if (!se_stock_wb_gains(&s, &r, &g, &b)) {
        puts("FAIL: 800T carries no gains"); fail = 1;
    } else if (r != 640 || g != 1024 || b != 1720) {
        printf("FAIL: 800T gains %d/%d/%d, want 640/1024/1720\n", r, g, b); fail = 1;
    }
    if (se_stock_wb(&s, 0) != SE_WB_TUNGSTEN) {
        printf("FAIL: 800T wb preset %d, want tungsten\n", se_stock_wb(&s, 0)); fail = 1;
    }

    if (!load("../../films/50D.fs", &s)) return 1;
    if (se_stock_wb_gains(&s, &r, &g, &b)) {
        printf("FAIL: 50D carries gains %d/%d/%d but is daylight\n", r, g, b); fail = 1;
    }
    if (se_stock_wb(&s, 0) != SE_WB_DAYLIGHT) {
        printf("FAIL: 50D wb preset %d, want daylight\n", se_stock_wb(&s, 0)); fail = 1;
    }

    if (fail) return 1;
    printf("ok: 800T tungsten R640 G1024 B1720, 50D daylight without gains\n");
    return 0;
}
