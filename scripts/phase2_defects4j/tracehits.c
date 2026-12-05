/* Independent streaming check of an efl-dataset-v3 traces.bin (uncompressed, on stdin).
 * usage: zstd -dc --long=27 traces.bin.zst | tracehits N_POINTS LUT_FILE
 * LUT_FILE: lines "point_id location_index" (location_index < 64).
 * Output: one line per unique trace: "<index>\t<length>\t<location bitmask as decimal>",
 * then "OK <U> <I>" or "ERROR <message>". Checks magic, version, width, total length, id range 1..N.
 * Build: gcc -O2 -o tracehits tracehits.c */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int rd(void *p, size_t n) { return fread(p, 1, n, stdin) == n; }

int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "usage: tracehits N LUT\n"); return 2; }
    uint64_t n = strtoull(argv[1], 0, 10);
    uint64_t *lut = calloc(n + 1, sizeof(uint64_t));
    FILE *f = fopen(argv[2], "r");
    if (!f || !lut) { printf("ERROR lut\n"); return 1; }
    unsigned long long p; unsigned loc;
    while (fscanf(f, "%llu %u", &p, &loc) == 2)
        if (p >= 1 && p <= n && loc < 64) lut[p] |= 1ULL << loc;
    fclose(f);
    char magic[4]; uint32_t ver, w; uint64_t u, total;
    if (!rd(magic, 4) || memcmp(magic, "EFLT", 4) || !rd(&ver, 4) || ver != 3 || !rd(&w, 4) || (w != 2 && w != 4)
        || !rd(&u, 8) || !rd(&total, 8)) { printf("ERROR header\n"); return 1; }
    uint64_t *len = malloc((u ? u : 1) * sizeof(uint64_t));
    if (u && !rd(len, u * 8)) { printf("ERROR lengths\n"); return 1; }
    uint64_t sum = 0;
    for (uint64_t i = 0; i < u; i++) sum += len[i];
    if (sum != total) { printf("ERROR length sum %llu != %llu\n", (unsigned long long)sum, (unsigned long long)total); return 1; }
    enum { CH = 1 << 20 };
    unsigned char *buf = malloc((size_t)CH * w);
    uint64_t t = 0, left = u ? len[0] : 0, mask = 0, bad = 0;
    while (t < u && left == 0) { printf("%llu\t0\t0\n", (unsigned long long)t); t++; left = t < u ? len[t] : 0; }
    uint64_t remaining = total;
    while (remaining) {
        size_t k = remaining < CH ? (size_t)remaining : CH;
        if (!rd(buf, k * w)) { printf("ERROR short ids\n"); return 1; }
        for (size_t j = 0; j < k; j++) {
            uint32_t id = w == 2 ? (uint32_t)(buf[2 * j] | buf[2 * j + 1] << 8)
                                 : (uint32_t)buf[4 * j] | (uint32_t)buf[4 * j + 1] << 8 | (uint32_t)buf[4 * j + 2] << 16 | (uint32_t)buf[4 * j + 3] << 24;
            if (id < 1 || id > n) bad++; else mask |= lut[id];
            if (--left == 0) {
                printf("%llu\t%llu\t%llu\n", (unsigned long long)t, (unsigned long long)len[t], (unsigned long long)mask);
                mask = 0; t++;
                left = t < u ? len[t] : 0;
                while (t < u && left == 0) { printf("%llu\t0\t0\n", (unsigned long long)t); t++; left = t < u ? len[t] : 0; }
            }
        }
        remaining -= k;
    }
    if (fgetc(stdin) != EOF) { printf("ERROR trailing bytes\n"); return 1; }
    if (bad) { printf("ERROR %llu ids out of range\n", (unsigned long long)bad); return 1; }
    printf("OK %llu %llu\n", (unsigned long long)u, (unsigned long long)total);
    return 0;
}
