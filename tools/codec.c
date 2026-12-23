/* The three GBA BIOS compression formats, packed the way the original tools did it: packing what was unpacked from the ROM
   gives the original bytes back. Compiled on demand by tools/codec.py. Every packer returns the packed size; dst must hold
   2 * n + 1024 bytes. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static uint32_t header(uint8_t *dst, int type, uint32_t n)
{
    dst[0] = type; dst[1] = n; dst[2] = n >> 8; dst[3] = n >> 16;
    return 4;
}

static uint32_t align4(uint8_t *dst, uint32_t p)
{
    while (p & 3) dst[p++] = 0;
    return p;
}

/* LZ77: always the longest match (3 to 18 bytes), the nearest one if several are as long, never at distance 1 */
uint32_t lz_pack(const uint8_t *src, uint32_t n, uint8_t *dst)
{
    uint32_t p = header(dst, 0x10, n), i = 0, flag = 0, bit = 0;
    int32_t *head = malloc(65536 * 4), *prev = malloc((n + 1) * 4);
    memset(head, -1, 65536 * 4);
#define HASH(q) ((uint16_t)((src[q] | src[(q) + 1] << 8) * 31 + src[(q) + 2] * 7919))
    uint32_t added = 0;
    while (i < n) {
        if (!bit) { flag = p; dst[p++] = 0; bit = 8; }
        bit--;
        uint32_t best = 0, dist = 0, max = n - i < 18 ? n - i : 18;
        if (max >= 3) {
            for (; added + 2 <= i; added++) { prev[added] = head[HASH(added)]; head[HASH(added)] = added; }
            for (int32_t c = head[HASH(i)]; c >= 0 && i - c <= 4096; c = prev[c]) {
                uint32_t l = 0;
                while (l < max && src[c + l] == src[i + l]) l++;
                if (l > best) { best = l; dist = i - c; if (l == max) break; }
            }
        }
        if (best >= 3) {
            dst[flag] |= 1 << bit;
            dst[p++] = (best - 3) << 4 | (dist - 1) >> 8;
            dst[p++] = dist - 1;
            i += best;
        } else dst[p++] = src[i++];
    }
    free(head); free(prev);
    return align4(dst, p);
}

/* run lengths: runs of 3 to 130 bytes, everything else in pieces of up to 128 */
uint32_t rle_pack(const uint8_t *src, uint32_t n, uint8_t *dst)
{
    uint32_t p = header(dst, 0x30, n), i = 0;
    while (i < n) {
        uint32_t r = 1;
        while (i + r < n && r < 130 && src[i + r] == src[i]) r++;
        if (r >= 3) { dst[p++] = 0x80 | (r - 3); dst[p++] = src[i]; i += r; continue; }
        uint32_t s = i;
        while (i < n && i - s < 128 && !(i + 2 < n && src[i] == src[i + 1] && src[i] == src[i + 2])) i++;
        dst[p++] = i - s - 1;
        memcpy(dst + p, src + s, i - s);
        p += i - s;
    }
    return align4(dst, p);
}

/* Huffman, 8 bits per symbol. The tree is built over all 256 values, unused ones too, and ties go to the lower node number */
uint32_t huff_pack(const uint8_t *src, uint32_t n, uint8_t *dst)
{
    uint32_t w[511] = {0}, code[256] = {0}, p = header(dst, 0x28, n);
    int kid[511][2], live[511], len[256] = {0}, cnt = 256, queue[1024], pos[1024], qh = 0, qt = 0;
    uint8_t tree[1024] = {0};
    for (uint32_t i = 0; i < n; i++) w[src[i]]++;
    for (int i = 0; i < 511; i++) { live[i] = i < 256; kid[i][0] = kid[i][1] = -1; }
    while (cnt < 511) {
        int m[2];
        for (int k = 0; k < 2; k++) {
            m[k] = -1;
            for (int i = 0; i < cnt; i++) if (live[i] && (m[k] < 0 || w[i] < w[m[k]])) m[k] = i;
            live[m[k]] = 0;
        }
        int swap = w[m[1]] > w[m[0]];                   /* the heavier one goes to the left */
        kid[cnt][0] = m[swap]; kid[cnt][1] = m[!swap];
        w[cnt] = w[m[0]] + w[m[1]];
        live[cnt++] = 1;
    }
    /* breadth first: node byte = distance to its two children, 0x80 / 0x40 = left / right child is a value. A part of the
       tree that no byte uses is only written along its right side */
    uint32_t next = 2, last = 1;
    queue[qt] = 510; pos[qt++] = 1;
    while (qh < qt) {
        int node = queue[qh], at = pos[qh++], c = next;
        uint32_t off = (c - (at & ~1) - 2) / 2;
        if (off > 63) return 0;                         /* the format cannot say this */
        next += 2;
        tree[at] = off;
        for (int k = 0; k < 2; k++) {
            int q = kid[node][k];
            if (!w[node] && !k) { if (q < 256) tree[at] |= 0x80; continue; }
            if (q < 256) { tree[at] |= k ? 0x40 : 0x80; tree[c + k] = q; }
            else { queue[qt] = q; pos[qt++] = c + k; }
            last = c + k;
        }
        if (last < next - 1) last = next - 1;
    }
    /* codes */
    int st[1024], sp = 0; uint32_t sc[1024]; int sl[1024];
    st[0] = 510; sc[0] = 0; sl[0] = 0; sp = 1;
    while (sp) {
        sp--;
        int q = st[sp], l = sl[sp]; uint32_t c = sc[sp];
        if (q < 256) { code[q] = c; len[q] = l; continue; }
        if (!w[q]) continue;
        for (int k = 0; k < 2; k++) { st[sp] = kid[q][k]; sc[sp] = c << 1 | k; sl[sp] = l + 1; sp++; }
    }
    uint32_t size = (last + 4) & ~3u;
    tree[0] = size / 2 - 1;
    memcpy(dst + p, tree, size);
    p += size;
    uint32_t acc = 0, bits = 0;
    for (uint32_t i = 0; i < n; i++)
        for (int b = len[src[i]] - 1; b >= 0; b--) {
            acc = acc << 1 | (code[src[i]] >> b & 1);
            if (++bits == 32) { memcpy(dst + p, &acc, 4); p += 4; acc = bits = 0; }
        }
    if (bits) { acc <<= 32 - bits; memcpy(dst + p, &acc, 4); p += 4; }
    return p;
}

/* any of the three, from the header; returns the bytes read, 0 if the data is damaged */
uint32_t unpack(const uint8_t *src, uint32_t avail, uint8_t *dst)
{
    uint32_t n = src[1] | src[2] << 8 | src[3] << 16, p = 4, o = 0;
    if (src[0] == 0x10) {
        while (o < n) {
            uint8_t f = src[p++];
            for (int b = 7; b >= 0 && o < n; b--) {
                if (p >= avail) return 0;
                if (f >> b & 1) {
                    uint32_t l = (src[p] >> 4) + 3, d = ((src[p] & 15) << 8 | src[p + 1]) + 1;
                    p += 2;
                    if (d > o) return 0;
                    for (; l && o < n; l--, o++) dst[o] = dst[o - d];
                } else dst[o++] = src[p++];
            }
        }
    } else if (src[0] == 0x30) {
        while (o < n) {
            if (p >= avail) return 0;
            uint8_t f = src[p++];
            if (f & 0x80) { for (int l = (f & 127) + 3; l && o < n; l--) dst[o++] = src[p]; p++; }
            else for (int l = (f & 127) + 1; l && o < n; l--) dst[o++] = src[p++];
        }
    } else if (src[0] == 0x28) {
        uint32_t t = 4, at = 1, bits = 0, acc = 0;
        p = t + 2 * (src[4] + 1);
        while (o < n) {
            if (!bits) { if (p + 4 > avail) return 0; memcpy(&acc, src + p, 4); p += 4; bits = 32; }
            uint32_t b = acc >> 31, v = src[t + at], c = (at & ~1u) + (v & 63) * 2 + 2 + b;
            acc <<= 1; bits--;
            if (v & (b ? 0x40 : 0x80)) { dst[o++] = src[t + c]; at = 1; } else at = c;
        }
    } else return 0;
    return (p + 3) & ~3u;
}
