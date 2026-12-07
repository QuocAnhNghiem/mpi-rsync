#ifndef MPI_RSYNC_DELTA_H
#define MPI_RSYNC_DELTA_H

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include "app/protocol.h"

/* Chained hash table for O(1) average lookup of receiver block signatures */
typedef struct SigNode {
    uint32_t        sig_index;
    struct SigNode *next;
} SigNode;

typedef struct {
    const BlockSig *sigs;
    uint32_t        sig_count;
    uint32_t        bucket_count;
    SigNode       **buckets;
    SigNode        *pool;
} SigTable;

/* Callback used by delta_encode_file to emit MATCH / LITERAL / END operations */
typedef int (*DeltaEmitFn)(const DeltaOpHeader *op, const uint8_t *literal_data, void *user_ctx);

/* Callback used by delta_reconstruct_file to read the next delta operation */
typedef int (*DeltaReadFn)(DeltaOpHeader *op, uint8_t **literal_buf, size_t *buf_cap, void *user_ctx);

/* Receiver: compute block signatures for an existing local file */
int  delta_build_signatures(const char *filepath, uint32_t block_size,
                            BlockSig **out_sigs, uint32_t *out_count);

/* Sender: hash table management for signature lookup */
int  sigtable_init(SigTable *tbl, const BlockSig *sigs, uint32_t sig_count);
void sigtable_free(SigTable *tbl);
int  sigtable_lookup(const SigTable *tbl, uint32_t weak,
                     const uint8_t *block_data, size_t block_len,
                     uint32_t *matched_block_idx);

/* Sender: scan source file using rolling checksum and emit delta ops */
int  delta_encode_file(const char *src_path, uint32_t block_size,
                       const SigTable *tbl, DeltaEmitFn emit_fn, void *user_ctx,
                       uint64_t *out_matched_bytes, uint64_t *out_literal_bytes);

/* Receiver: reconstruct target file into an already-opened temporary FILE * (closes output). */
int  delta_reconstruct_fp(const char *basis_path, FILE *output,
                          uint32_t block_size, DeltaReadFn read_fn, void *user_ctx,
                          uint8_t out_sha256[SHA256_DIGEST_LEN]);

/* Receiver: reconstruct target file from old basis file + delta ops into tmp_path,
 * computing SHA-256 of the reconstructed output into out_sha256. */
int  delta_reconstruct_file(const char *basis_path, const char *tmp_path,
                            uint32_t block_size, DeltaReadFn read_fn, void *user_ctx,
                            uint8_t out_sha256[SHA256_DIGEST_LEN]);

#endif /* MPI_RSYNC_DELTA_H */
