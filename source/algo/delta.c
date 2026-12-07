#define _POSIX_C_SOURCE 200809L

#include "algo/delta.h"
#include "algo/hash.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <unistd.h>

static int fail_with(int reason)
{
    errno = reason;
    return -1;
}

int delta_build_signatures(const char *filepath, uint32_t block_size,
                           BlockSig **out_sigs, uint32_t *out_count)
{
    FILE *input;
    BlockSig *sigs = NULL;
    uint8_t *block;
    uint32_t count = 0;
    uint32_t capacity = 0;
    int result = -1;

    if (out_sigs == NULL || out_count == NULL)
        return fail_with(EINVAL);
    *out_sigs = NULL;
    *out_count = 0;
    if (filepath == NULL || block_size == 0)
        return fail_with(EINVAL);
    input = fopen(filepath, "rb");
    if (input == NULL)
        return -1;
    block = malloc(block_size);
    if (block == NULL)
        goto finish;

    for (;;) {
        size_t len = fread(block, 1, block_size, input);
        if (ferror(input))
            break;
        if (len == 0) {
            result = 0;
            break;
        }
        if (count == capacity) {
            uint32_t next;
            BlockSig *grown;
            if (capacity == UINT32_MAX) {
                errno = EOVERFLOW;
                break;
            }
            next = capacity == 0 ? 16U :
                   capacity > UINT32_MAX / 2U ? UINT32_MAX : 2U * capacity;
            if (SIZE_MAX / next < sizeof *sigs) {
                errno = EOVERFLOW;
                break;
            }
            grown = realloc(sigs, (size_t)next * sizeof *sigs);
            if (grown == NULL)
                break;
            sigs = grown;
            capacity = next;
        }
        sigs[count].block_idx = count;
        sigs[count].block_len = (uint32_t)len;
        sigs[count].weak_checksum = rolling_compute(block, len);
        sha256_buffer(block, len, sigs[count].strong_hash);
        ++count;
    }

finish:
    free(block);
    if (fclose(input) != 0)
        result = -1;
    if (result != 0) {
        free(sigs);
        return -1;
    }
    *out_sigs = sigs;
    *out_count = count;
    return 0;
}

static uint32_t bucket_for(uint32_t weak, uint32_t bucket_count)
{
    /* Mix both halves: the low half alone is just the byte sum. */
    weak ^= weak >> 16;
    weak *= 0x85ebca6bU;
    weak ^= weak >> 13;
    return weak % bucket_count;
}

int sigtable_init(SigTable *tbl, const BlockSig *sigs, uint32_t sig_count)
{
    if (tbl == NULL)
        return fail_with(EINVAL);
    *tbl = (SigTable){0};
    if (sig_count == 0)
        return 0;
    if (sigs == NULL)
        return fail_with(EINVAL);

    tbl->buckets = calloc(sig_count, sizeof *tbl->buckets);
    tbl->pool = calloc(sig_count, sizeof *tbl->pool);
    if (tbl->buckets == NULL || tbl->pool == NULL) {
        sigtable_free(tbl);
        return -1;
    }
    tbl->sigs = sigs;
    tbl->sig_count = sig_count;
    tbl->bucket_count = sig_count;

    /* Prepend in reverse order so duplicate blocks prefer the first index. */
    for (uint32_t end = sig_count; end != 0; --end) {
        uint32_t index = end - 1;
        uint32_t bucket = bucket_for(sigs[index].weak_checksum, sig_count);
        SigNode *node = &tbl->pool[index];
        node->sig_index = index;
        node->next = tbl->buckets[bucket];
        tbl->buckets[bucket] = node;
    }
    return 0;
}

void sigtable_free(SigTable *tbl)
{
    if (tbl != NULL) {
        free(tbl->pool);
        free(tbl->buckets);
        *tbl = (SigTable){0};
    }
}

int sigtable_lookup(const SigTable *tbl, uint32_t weak,
                    const uint8_t *block_data, size_t block_len,
                    uint32_t *matched_block_idx)
{
    uint8_t digest[SHA256_DIGEST_LEN];
    int hashed = 0;
    if (tbl == NULL || tbl->bucket_count == 0 || matched_block_idx == NULL)
        return 0;

    uint32_t bucket = bucket_for(weak, tbl->bucket_count);
    for (const SigNode *node = tbl->buckets[bucket]; node; node = node->next) {
        const BlockSig *sig = &tbl->sigs[node->sig_index];
        if (sig->weak_checksum != weak || sig->block_len != block_len)
            continue;
        if (!hashed) {
            sha256_buffer(block_data, block_len, digest);
            hashed = 1;
        }
        if (memcmp(digest, sig->strong_hash, sizeof digest) == 0) {
            *matched_block_idx = sig->block_idx;
            return 1;
        }
    }
    return 0;
}

/* Streaming input window for the encoder. The buffer always holds the bytes
 * from the first pending literal byte up to one byte past the current block,
 * so memory use is bounded by CHUNK_SIZE + 2 * block_size regardless of the
 * file size (rsync also streams instead of loading whole files). */
typedef struct {
    FILE *in;
    uint8_t *buf;
    size_t cap;
    size_t filled;   /* valid bytes in buf */
    uint64_t base;   /* file offset of buf[0] */
    int eof;
} InputWindow;

/* Make sure [keep_from, need_until) is buffered, or reach end of file. */
static int window_fill(InputWindow *w, uint64_t keep_from, uint64_t need_until)
{
    if (w->eof || need_until <= w->base + w->filled)
        return 0;
    if (keep_from > w->base) {
        size_t drop = (size_t)(keep_from - w->base);
        memmove(w->buf, w->buf + drop, w->filled - drop);
        w->filled -= drop;
        w->base = keep_from;
    }
    while (!w->eof && w->filled < w->cap) {
        size_t n = fread(w->buf + w->filled, 1, w->cap - w->filled, w->in);
        w->filled += n;
        if (n == 0) {
            if (ferror(w->in))
                return fail_with(EIO);
            w->eof = 1;
        }
    }
    return 0;
}

static int emit_op(DeltaEmitFn emit_fn, void *user_ctx, uint32_t type,
                   uint32_t value, const uint8_t *payload)
{
    DeltaOpHeader header = {type, value};
    return emit_fn(&header, payload, user_ctx);
}

int delta_encode_file(const char *src_path, uint32_t block_size,
                      const SigTable *tbl, DeltaEmitFn emit_fn, void *user_ctx,
                      uint64_t *out_matched_bytes, uint64_t *out_literal_bytes)
{
    InputWindow w = {0};
    uint64_t pos = 0;
    uint32_t pending = 0;
    uint64_t matched = 0;
    RollingChecksum rolling;
    int have_window = 0;
    int result = -1;

    if (out_matched_bytes != NULL)
        *out_matched_bytes = 0;
    if (out_literal_bytes != NULL)
        *out_literal_bytes = 0;
    if (src_path == NULL || block_size == 0 || tbl == NULL || emit_fn == NULL)
        return fail_with(EINVAL);

    w.cap = (size_t)CHUNK_SIZE * 2U + (size_t)block_size + 1U;
    w.buf = malloc(w.cap);
    if (w.buf == NULL)
        return -1;
    w.in = fopen(src_path, "rb");
    if (w.in == NULL)
        goto finish;

    for (;;) {
        uint64_t avail;
        uint32_t window;
        uint32_t index;
        const uint8_t *cur;

        /* Need the block plus one look-ahead byte for the rolling slide. */
        if (window_fill(&w, pos - pending, pos + block_size + 1U) != 0)
            goto finish;
        avail = w.base + w.filled - pos;
        if (avail == 0)
            break;
        window = avail < block_size ? (uint32_t)avail : block_size;
        cur = w.buf + (size_t)(pos - w.base);

        if (!have_window) {
            rolling_init(&rolling, cur, window);
            have_window = 1;
        }
        if (sigtable_lookup(tbl, rolling_digest(&rolling), cur, window, &index)) {
            if (pending != 0 &&
                emit_op(emit_fn, user_ctx, DELTA_OP_LITERAL, pending,
                        cur - pending) != 0)
                goto finish;
            pending = 0;
            if (emit_op(emit_fn, user_ctx, DELTA_OP_MATCH, index, NULL) != 0)
                goto finish;
            matched += window;
            pos += window;
            have_window = 0;
        } else {
            if (avail > window) {
                rolling_slide(&rolling, cur[0], cur[window]);
            } else {
                /* At EOF the window shrinks. Removing its first byte leaves
                 * every other byte's weight unchanged, even for a short tail. */
                rolling.a = (uint16_t)((uint32_t)rolling.a - cur[0]);
                rolling.b = (uint16_t)((uint32_t)rolling.b - window * cur[0]);
                --rolling.window_len;
            }
            ++pos;
            if (++pending == CHUNK_SIZE) {
                if (emit_op(emit_fn, user_ctx, DELTA_OP_LITERAL, pending,
                            cur + 1 - pending) != 0)
                    goto finish;
                pending = 0;
            }
        }
    }
    if (pending != 0 &&
        emit_op(emit_fn, user_ctx, DELTA_OP_LITERAL, pending,
                w.buf + (size_t)(pos - w.base) - pending) != 0)
        goto finish;
    if (emit_op(emit_fn, user_ctx, DELTA_OP_END, 0, NULL) != 0)
        goto finish;

    if (out_matched_bytes != NULL)
        *out_matched_bytes = matched;
    if (out_literal_bytes != NULL)
        *out_literal_bytes = pos - matched;
    result = 0;

finish:
    if (w.in != NULL && fclose(w.in) != 0)
        result = -1;
    free(w.buf);
    return result;
}

int delta_reconstruct_fp(const char *basis_path, FILE *output,
                         uint32_t block_size, DeltaReadFn read_fn,
                         void *user_ctx, uint8_t out_sha256[SHA256_DIGEST_LEN])
{
    FILE *basis;
    uint8_t *block = NULL;
    uint8_t *literal = NULL;
    size_t literal_cap = 0;
    Sha256Ctx hash;
    int result = -1;

    if (basis_path == NULL || output == NULL || block_size == 0 ||
        read_fn == NULL || out_sha256 == NULL) {
        if (output != NULL)
            (void)fclose(output);
        return fail_with(EINVAL);
    }
    basis = fopen(basis_path, "rb");
    if (basis == NULL) {
        (void)fclose(output);
        return -1;
    }
    sha256_init(&hash);

    for (;;) {
        DeltaOpHeader op = {0, 0};
        const uint8_t *payload;
        size_t len;

        if (read_fn(&op, &literal, &literal_cap, user_ctx) != 0)
            goto finish;
        if (op.op_type == DELTA_OP_END) {
            if (op.value != 0) {
                errno = EINVAL;
                goto finish;
            }
            break;
        }
        if (op.op_type == DELTA_OP_MATCH) {
            uint64_t offset = (uint64_t)op.value * block_size;
            off_t seek_to = (off_t)offset;
            if (seek_to < 0 || (uint64_t)seek_to != offset) {
                errno = EOVERFLOW;
                goto finish;
            }
            if (block == NULL && (block = malloc(block_size)) == NULL)
                goto finish;
            if (fseeko(basis, seek_to, SEEK_SET) != 0)
                goto finish;
            len = fread(block, 1, block_size, basis);
            if (ferror(basis))
                goto finish;
            /* A nonempty short read at EOF is the final basis block.
             * Zero bytes means the peer named a nonexistent block. */
            if (len == 0 || (len < block_size && !feof(basis))) {
                errno = EINVAL;
                goto finish;
            }
            payload = block;
        } else if (op.op_type == DELTA_OP_LITERAL && op.value != 0 &&
                   op.value <= CHUNK_SIZE && op.value <= literal_cap &&
                   literal != NULL) {
            len = op.value;
            payload = literal;
        } else {
            errno = EINVAL;
            goto finish;
        }
        if (fwrite(payload, 1, len, output) != len)
            goto finish;
        sha256_update(&hash, payload, len);
    }
    if (fflush(output) != 0)
        goto finish;
    while (fsync(fileno(output)) != 0) {
        if (errno != EINTR)
            goto finish;
    }
    result = 0;

finish:
    free(block);
    free(literal);
    if (output != NULL && fclose(output) != 0)
        result = -1;
    if (fclose(basis) != 0)
        result = -1;
    if (result == 0)
        sha256_final(&hash, out_sha256);
    return result;
}

int delta_reconstruct_file(const char *basis_path, const char *tmp_path,
                           uint32_t block_size, DeltaReadFn read_fn,
                           void *user_ctx, uint8_t out_sha256[SHA256_DIGEST_LEN])
{
    FILE *output;

    if (tmp_path == NULL)
        return fail_with(EINVAL);
    output = fopen(tmp_path, "wb");
    if (output == NULL)
        return -1;
    return delta_reconstruct_fp(basis_path, output, block_size, read_fn,
                                user_ctx, out_sha256);
}
