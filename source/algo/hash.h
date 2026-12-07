#ifndef MPI_RSYNC_CHECKSUM_H
#define MPI_RSYNC_CHECKSUM_H

#include <stddef.h>
#include <stdint.h>
#include "app/protocol.h"

/* Rolling Adler-32 variant used by rsync (M = 65536) */
typedef struct {
    uint16_t a;
    uint16_t b;
    uint32_t window_len;
} RollingChecksum;

void     rolling_init(RollingChecksum *rc, const uint8_t *data, size_t len);
void     rolling_slide(RollingChecksum *rc, uint8_t out_byte, uint8_t in_byte);
uint32_t rolling_digest(const RollingChecksum *rc);
uint32_t rolling_compute(const uint8_t *data, size_t len);

/* Self-contained SHA-256 implementation (NIST FIPS 180-4) */
typedef struct {
    uint32_t state[8];
    uint64_t bitlen;
    uint8_t  buffer[64];
    size_t   buflen;
} Sha256Ctx;

void sha256_init(Sha256Ctx *ctx);
void sha256_update(Sha256Ctx *ctx, const uint8_t *data, size_t len);
void sha256_final(Sha256Ctx *ctx, uint8_t out[SHA256_DIGEST_LEN]);
void sha256_buffer(const uint8_t *data, size_t len, uint8_t out[SHA256_DIGEST_LEN]);
int  sha256_file(const char *path, uint8_t out[SHA256_DIGEST_LEN]);
void sha256_to_hex(const uint8_t digest[SHA256_DIGEST_LEN], char hex_out[65]);

#endif /* MPI_RSYNC_CHECKSUM_H */
