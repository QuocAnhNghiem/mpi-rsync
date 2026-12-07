#define _POSIX_C_SOURCE 200809L

#include "algo/hash.h"

#include <stdio.h>
#include <string.h>

void rolling_init(RollingChecksum *rc, const uint8_t *data, size_t len)
{
    uint32_t sum = 0;
    uint32_t weighted = 0;

    for (size_t pos = 0; pos < len; ++pos) {
        sum += data[pos];
        weighted += sum;
    }
    rc->a = (uint16_t)sum;
    rc->b = (uint16_t)weighted;
    rc->window_len = (uint32_t)len;
}

void rolling_slide(RollingChecksum *rc, uint8_t out_byte, uint8_t in_byte)
{
    /* Conversion to uint16_t reduces each result modulo 65536. */
    rc->a = (uint16_t)((uint32_t)rc->a - out_byte + in_byte);
    rc->b = (uint16_t)((uint32_t)rc->b - rc->window_len * out_byte + rc->a);
}

uint32_t rolling_digest(const RollingChecksum *rc)
{
    return ((uint32_t)rc->b << 16) | rc->a;
}

uint32_t rolling_compute(const uint8_t *data, size_t len)
{
    RollingChecksum rc;
    rolling_init(&rc, data, len);
    return rolling_digest(&rc);
}

static const uint32_t round_constants[64] = {
    0x428a2f98U, 0x71374491U, 0xb5c0fbcfU, 0xe9b5dba5U,
    0x3956c25bU, 0x59f111f1U, 0x923f82a4U, 0xab1c5ed5U,
    0xd807aa98U, 0x12835b01U, 0x243185beU, 0x550c7dc3U,
    0x72be5d74U, 0x80deb1feU, 0x9bdc06a7U, 0xc19bf174U,
    0xe49b69c1U, 0xefbe4786U, 0x0fc19dc6U, 0x240ca1ccU,
    0x2de92c6fU, 0x4a7484aaU, 0x5cb0a9dcU, 0x76f988daU,
    0x983e5152U, 0xa831c66dU, 0xb00327c8U, 0xbf597fc7U,
    0xc6e00bf3U, 0xd5a79147U, 0x06ca6351U, 0x14292967U,
    0x27b70a85U, 0x2e1b2138U, 0x4d2c6dfcU, 0x53380d13U,
    0x650a7354U, 0x766a0abbU, 0x81c2c92eU, 0x92722c85U,
    0xa2bfe8a1U, 0xa81a664bU, 0xc24b8b70U, 0xc76c51a3U,
    0xd192e819U, 0xd6990624U, 0xf40e3585U, 0x106aa070U,
    0x19a4c116U, 0x1e376c08U, 0x2748774cU, 0x34b0bcb5U,
    0x391c0cb3U, 0x4ed8aa4aU, 0x5b9cca4fU, 0x682e6ff3U,
    0x748f82eeU, 0x78a5636fU, 0x84c87814U, 0x8cc70208U,
    0x90befffaU, 0xa4506cebU, 0xbef9a3f7U, 0xc67178f2U
};

static uint32_t rotate_right(uint32_t word, unsigned int count)
{
    return (word >> count) | (word << (32U - count));
}

static uint32_t load_be32(const uint8_t *bytes)
{
    return ((uint32_t)bytes[0] << 24) | ((uint32_t)bytes[1] << 16) |
           ((uint32_t)bytes[2] << 8) | (uint32_t)bytes[3];
}

static void sha256_transform(Sha256Ctx *ctx, const uint8_t block[64])
{
    uint32_t words[64];
    uint32_t work[8];

    for (size_t pos = 0; pos < 16; ++pos)
        words[pos] = load_be32(block + 4 * pos);

    for (size_t pos = 16; pos < 64; ++pos) {
        uint32_t first = words[pos - 15];
        uint32_t second = words[pos - 2];
        uint32_t sigma0 = rotate_right(first, 7) ^ rotate_right(first, 18) ^
                          (first >> 3);
        uint32_t sigma1 = rotate_right(second, 17) ^ rotate_right(second, 19) ^
                          (second >> 10);
        words[pos] = words[pos - 16] + sigma0 + words[pos - 7] + sigma1;
    }

    memcpy(work, ctx->state, sizeof work);
    for (size_t round = 0; round < 64; ++round) {
        uint32_t upper = rotate_right(work[4], 6) ^ rotate_right(work[4], 11) ^
                         rotate_right(work[4], 25);
        uint32_t choose = (work[4] & work[5]) ^ (~work[4] & work[6]);
        uint32_t lower = rotate_right(work[0], 2) ^ rotate_right(work[0], 13) ^
                         rotate_right(work[0], 22);
        uint32_t majority = (work[0] & work[1]) ^ (work[0] & work[2]) ^
                            (work[1] & work[2]);
        uint32_t temp1 = work[7] + upper + choose +
                         round_constants[round] + words[round];
        uint32_t temp2 = lower + majority;

        work[7] = work[6];
        work[6] = work[5];
        work[5] = work[4];
        work[4] = work[3] + temp1;
        work[3] = work[2];
        work[2] = work[1];
        work[1] = work[0];
        work[0] = temp1 + temp2;
    }
    for (size_t pos = 0; pos < 8; ++pos)
        ctx->state[pos] += work[pos];
}

void sha256_init(Sha256Ctx *ctx)
{
    static const uint32_t initial[8] = {
        0x6a09e667U, 0xbb67ae85U, 0x3c6ef372U, 0xa54ff53aU,
        0x510e527fU, 0x9b05688cU, 0x1f83d9abU, 0x5be0cd19U
    };
    memcpy(ctx->state, initial, sizeof initial);
    ctx->bitlen = 0;
    ctx->buflen = 0;
}

void sha256_update(Sha256Ctx *ctx, const uint8_t *data, size_t len)
{
    ctx->bitlen += (uint64_t)len * 8U;
    while (len != 0) {
        size_t room = sizeof ctx->buffer - ctx->buflen;
        size_t take = len < room ? len : room;

        memcpy(ctx->buffer + ctx->buflen, data, take);
        ctx->buflen += take;
        data += take;
        len -= take;
        if (ctx->buflen == sizeof ctx->buffer) {
            sha256_transform(ctx, ctx->buffer);
            ctx->buflen = 0;
        }
    }
}

void sha256_final(Sha256Ctx *ctx, uint8_t out[SHA256_DIGEST_LEN])
{
    /* The length field describes the message before padding. */
    ctx->buffer[ctx->buflen++] = 0x80;
    if (ctx->buflen > 56) {
        memset(ctx->buffer + ctx->buflen, 0, 64 - ctx->buflen);
        sha256_transform(ctx, ctx->buffer);
        ctx->buflen = 0;
    }
    memset(ctx->buffer + ctx->buflen, 0, 56 - ctx->buflen);
    for (size_t pos = 0; pos < 8; ++pos)
        ctx->buffer[63 - pos] = (uint8_t)(ctx->bitlen >> (8 * pos));
    sha256_transform(ctx, ctx->buffer);

    for (size_t pos = 0; pos < SHA256_DIGEST_LEN; ++pos)
        out[pos] = (uint8_t)(ctx->state[pos / 4] >> (24 - 8 * (pos % 4)));
}

void sha256_buffer(const uint8_t *data, size_t len,
                   uint8_t out[SHA256_DIGEST_LEN])
{
    Sha256Ctx ctx;
    sha256_init(&ctx);
    sha256_update(&ctx, data, len);
    sha256_final(&ctx, out);
}

int sha256_file(const char *path, uint8_t out[SHA256_DIGEST_LEN])
{
    FILE *input = fopen(path, "rb");
    uint8_t buffer[16384];
    Sha256Ctx ctx;
    size_t count;
    int failed;

    if (input == NULL)
        return -1;
    sha256_init(&ctx);
    while ((count = fread(buffer, 1, sizeof buffer, input)) != 0)
        sha256_update(&ctx, buffer, count);
    failed = ferror(input);
    if (fclose(input) != 0 || failed)
        return -1;
    sha256_final(&ctx, out);
    return 0;
}

void sha256_to_hex(const uint8_t digest[SHA256_DIGEST_LEN], char hex_out[65])
{
    static const char digits[] = "0123456789abcdef";
    for (size_t pos = 0; pos < SHA256_DIGEST_LEN; ++pos) {
        hex_out[2 * pos] = digits[digest[pos] >> 4];
        hex_out[2 * pos + 1] = digits[digest[pos] & 15U];
    }
    hex_out[64] = '\0';
}
