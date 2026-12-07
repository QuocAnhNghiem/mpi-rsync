#ifndef MPI_RSYNC_PROTOCOL_H
#define MPI_RSYNC_PROTOCOL_H

#include <stdint.h>
#include <stddef.h>

#define DEFAULT_BLOCK_SIZE   4096U
#define MIN_BLOCK_SIZE       256U
#define MAX_BLOCK_SIZE       65536U
#define CHUNK_SIZE           65536U
#define MAX_REL_PATH         512
#define SHA256_DIGEST_LEN    32

/* MPI Message Tags */
#define TAG_CONFIG           10
#define TAG_MANIFEST         20
#define TAG_DECISION         30
#define TAG_SIGNATURES       40
#define TAG_FULL_DATA        50
#define TAG_DELTA_DATA       60
#define TAG_VERIFY           70
#define TAG_STATS            80

/* Per-file sync decisions sent by receiver to sender */
typedef enum {
    ACTION_SKIP  = 0,
    ACTION_FULL  = 1,
    ACTION_DELTA = 2
} SyncAction;

/* Delta stream opcodes */
typedef enum {
    DELTA_OP_MATCH   = 1,
    DELTA_OP_LITERAL = 2,
    DELTA_OP_END     = 3
} DeltaOpType;

/* CLI & runtime configuration */
typedef struct {
    uint32_t block_size;
    uint32_t delete_extra;
    uint32_t force_checksum;
    uint32_t full_only;
    uint32_t dry_run;
    uint32_t verbose;
    uint32_t is_single_file;
} SyncConfig;

/* Wire-safe file/directory metadata entry */
typedef struct {
    char     rel_path[MAX_REL_PATH];
    uint8_t  is_dir;
    uint8_t  reserved[3];
    uint32_t mode;
    uint64_t size;
    int64_t  mtime_sec;
    uint8_t  sha256[SHA256_DIGEST_LEN];
} ManifestEntry;

/* Block signature computed by receiver for delta transfer */
typedef struct {
    uint32_t block_idx;
    uint32_t block_len;
    uint32_t weak_checksum;
    uint8_t  strong_hash[SHA256_DIGEST_LEN];
} BlockSig;

/* Delta operation header */
typedef struct {
    uint32_t op_type;   /* DeltaOpType */
    uint32_t value;     /* block_idx for MATCH, byte_len for LITERAL, 0 for END */
} DeltaOpHeader;

/* Per-receiver statistics */
typedef struct {
    int32_t  rank;
    uint32_t files_total;
    uint32_t dirs_created;
    uint32_t files_skipped;
    uint32_t files_full;
    uint32_t files_delta;
    uint32_t files_deleted;
    uint32_t verify_errors;
    uint64_t logical_bytes;      /* Total source bytes across synced files */
    uint64_t bytes_sent;         /* Payload bytes sent over MPI for this rank */
    uint64_t bytes_received;     /* Payload bytes received over MPI by this rank */
    double   elapsed_sec;
} SyncStats;

#endif /* MPI_RSYNC_PROTOCOL_H */
