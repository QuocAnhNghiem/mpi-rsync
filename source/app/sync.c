#define _POSIX_C_SOURCE 200809L

#include "app/sync.h"
#include "algo/hash.h"
#include "algo/delta.h"
#include "fs/files.h"
#include "net/mpi_io.h"

#include <inttypes.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#ifdef PATH_MAX
#define PATH_CAP PATH_MAX
#else
#define PATH_CAP 4096
#endif

typedef struct {
    MPI_Comm comm;
    int peer;
    MpiTrafficCounter *traffic;
} Connection;

/* A local failure in mid-stream can leave another rank blocked in MPI. */
static void fail(MPI_Comm comm, const char *message, const char *path)
{
    int rank = -1;

    (void)MPI_Comm_rank(comm, &rank);
    fprintf(stderr, "mpi-rsync[%d]: %s%s%s\n", rank, message,
            path != NULL ? ": " : "", path != NULL ? path : "");
    (void)MPI_Abort(comm, EXIT_FAILURE);
    abort();
}

static void check_mpi(int rc, MPI_Comm comm)
{
    if (rc != MPI_SUCCESS)
        fail(comm, "MPI communication failed", NULL);
}

static void send_bytes(Connection *c, const void *data, size_t len, int tag)
{
    check_mpi(mpi_send_exact(data, len, c->peer, tag, c->comm, c->traffic),
              c->comm);
}

static void recv_bytes(Connection *c, void *data, size_t len, int tag)
{
    check_mpi(mpi_recv_exact(data, len, c->peer, tag, c->comm, c->traffic),
              c->comm);
}

static void send_word(Connection *c, uint32_t value, int tag)
{
    check_mpi(mpi_send_u32(value, c->peer, tag, c->comm, c->traffic), c->comm);
}

static uint32_t recv_word(Connection *c, int tag)
{
    uint32_t value;

    check_mpi(mpi_recv_u32(&value, c->peer, tag, c->comm, c->traffic), c->comm);
    return value;
}

/* Empty start/done messages give each receiver exclusive use of its turn,
 * including final commits and deletion when ranks share a filesystem. */
static void send_turn(Connection *c)
{
    check_mpi(MPI_Send(NULL, 0, MPI_BYTE, c->peer, TAG_CONFIG, c->comm),
              c->comm);
}

static void recv_turn(Connection *c)
{
    check_mpi(MPI_Recv(NULL, 0, MPI_BYTE, c->peer, TAG_CONFIG, c->comm,
                       MPI_STATUS_IGNORE), c->comm);
}

static size_t array_bytes(uint32_t count, size_t width, MPI_Comm comm)
{
    if (count != 0 && width > SIZE_MAX / count)
        fail(comm, "array exceeds local address space", NULL);
    return (size_t)count * width;
}

static void broadcast_manifest(SyncConfig *cfg, Manifest *manifest, int rank,
                               MPI_Comm comm, MpiTrafficCounter *traffic)
{
    size_t bytes;

    check_mpi(mpi_bcast_bytes(cfg, sizeof *cfg, 0, comm, traffic), comm);
    check_mpi(mpi_bcast_bytes(&manifest->count, sizeof manifest->count,
                              0, comm, traffic), comm);
    bytes = array_bytes(manifest->count, sizeof *manifest->entries, comm);
    if (rank != 0 && bytes != 0) {
        manifest->entries = malloc(bytes);
        if (manifest->entries == NULL)
            fail(comm, "cannot allocate manifest", NULL);
        manifest->capacity = manifest->count;
    }
    check_mpi(mpi_bcast_bytes(manifest->entries, bytes, 0, comm, traffic), comm);
}

static const char *joined_path(char *buf, size_t capacity, const char *root,
                               const char *rel, MPI_Comm comm)
{
    if (fs_path_join(buf, capacity, root, rel) != 0)
        fail(comm, "cannot construct path", rel);
    return buf;
}

static SyncAction choose_action(const char *path, const ManifestEntry *entry,
                                const SyncConfig *cfg)
{
    struct stat st;
    uint64_t local_size;
    uint64_t minimum = UINT64_C(2) * cfg->block_size;

    if (lstat(path, &st) != 0 || !S_ISREG(st.st_mode) || st.st_size < 0)
        return ACTION_FULL;
    if (cfg->full_only)
        return ACTION_FULL;

    local_size = (uint64_t)st.st_size;
    if (cfg->force_checksum) {
        uint8_t hash[SHA256_DIGEST_LEN];

        if (sha256_file(path, hash) != 0)
            return ACTION_FULL;
        if (memcmp(hash, entry->sha256, sizeof hash) == 0)
            return ACTION_SKIP;
    } else if (local_size == entry->size &&
               (int64_t)st.st_mtime == entry->mtime_sec) {
        return ACTION_SKIP;
    }

    if (local_size >= minimum && entry->size >= minimum)
        return ACTION_DELTA;
    return ACTION_FULL;
}

static void send_full(Connection *c, const char *path, uint64_t remaining)
{
    uint8_t buf[CHUNK_SIZE];
    FILE *in = fopen(path, "rb");

    if (in == NULL)
        fail(c->comm, "cannot open source file", path);
    while (remaining != 0) {
        size_t n = remaining < sizeof buf ? (size_t)remaining : sizeof buf;

        if (fread(buf, 1, n, in) != n) {
            (void)fclose(in);
            fail(c->comm, "cannot read expected source bytes", path);
        }
        send_bytes(c, buf, n, TAG_FULL_DATA);
        remaining -= n;
    }
    if (fclose(in) != 0)
        fail(c->comm, "cannot close source file", path);
}

static int receive_full(Connection *c, FILE *out, uint64_t remaining,
                        uint8_t digest[SHA256_DIGEST_LEN])
{
    uint8_t buf[CHUNK_SIZE];
    Sha256Ctx hash;
    int rc = 0;

    if (out == NULL)
        return -1;
    sha256_init(&hash);
    while (remaining != 0) {
        size_t n = remaining < sizeof buf ? (size_t)remaining : sizeof buf;

        recv_bytes(c, buf, n, TAG_FULL_DATA);
        if (fwrite(buf, 1, n, out) != n) {
            rc = -1;
            break;
        }
        sha256_update(&hash, buf, n);
        remaining -= n;
    }

    if (rc == 0 && (fflush(out) != 0 || fsync(fileno(out)) != 0))
        rc = -1;
    if (fclose(out) != 0)
        rc = -1;
    if (rc == 0)
        sha256_final(&hash, digest);
    return rc;
}

static int emit_delta(const DeltaOpHeader *op, const uint8_t *literal,
                      void *context)
{
    Connection *c = context;

    send_bytes(c, op, sizeof *op, TAG_DELTA_DATA);
    if (op->op_type == DELTA_OP_LITERAL)
        send_bytes(c, literal, op->value, TAG_DELTA_DATA);
    return 0;
}

static int read_delta(DeltaOpHeader *op, uint8_t **literal, size_t *capacity,
                      void *context)
{
    Connection *c = context;

    recv_bytes(c, op, sizeof *op, TAG_DELTA_DATA);
    if (op->op_type == DELTA_OP_LITERAL) {
        if (op->value == 0 || op->value > CHUNK_SIZE)
            return -1;
        if (op->value > *capacity) {
            uint8_t *larger = realloc(*literal, op->value);

            if (larger == NULL)
                return -1;
            *literal = larger;
            *capacity = op->value;
        }
        recv_bytes(c, *literal, op->value, TAG_DELTA_DATA);
    }
    return 0;
}

static void send_delta(Connection *c, const char *path, uint32_t block_size)
{
    uint32_t count = recv_word(c, TAG_SIGNATURES);
    size_t bytes = array_bytes(count, sizeof(BlockSig), c->comm);
    BlockSig *sigs = NULL;
    SigTable table = {0};
    uint64_t matched = 0;
    uint64_t literal = 0;
    int rc;

    if (bytes != 0) {
        sigs = malloc(bytes);
        if (sigs == NULL)
            fail(c->comm, "cannot allocate block signatures", path);
    }
    recv_bytes(c, sigs, bytes, TAG_SIGNATURES);
    if (sigtable_init(&table, sigs, count) != 0) {
        free(sigs);
        fail(c->comm, "cannot build signature table", path);
    }
    rc = delta_encode_file(path, block_size, &table, emit_delta, c,
                           &matched, &literal);
    sigtable_free(&table);
    free(sigs);
    if (rc != 0)
        fail(c->comm, "cannot encode delta", path);
}

static int receive_delta(Connection *c, const char *basis, FILE *tmp_fp,
                         uint32_t block_size, uint8_t digest[SHA256_DIGEST_LEN])
{
    BlockSig *sigs = NULL;
    uint32_t count = 0;

    if (delta_build_signatures(basis, block_size, &sigs, &count) != 0) {
        (void)fclose(tmp_fp);
        return -1;
    }
    send_word(c, count, TAG_SIGNATURES);
    send_bytes(c, sigs, array_bytes(count, sizeof *sigs, c->comm),
               TAG_SIGNATURES);
    free(sigs);

    return delta_reconstruct_fp(basis, tmp_fp, block_size, read_delta, c, digest);
}

static void serve_receiver(Connection *c, const char *src_path,
                           const SyncConfig *cfg, const Manifest *manifest)
{
    send_turn(c);
    for (uint32_t i = 0; i < manifest->count; ++i) {
        const ManifestEntry *entry = &manifest->entries[i];
        char joined[PATH_CAP];
        const char *path = src_path;
        uint32_t action;
        uint32_t verified;

        if (entry->is_dir)
            continue;
        action = recv_word(c, TAG_DECISION);
        if (action == ACTION_SKIP)
            continue;
        if (action != ACTION_FULL && action != ACTION_DELTA)
            fail(c->comm, "invalid file decision", entry->rel_path);
        if (cfg->dry_run)
            continue;

        if (!cfg->is_single_file)
            path = joined_path(joined, sizeof joined, src_path,
                               entry->rel_path, c->comm);
        if (action == ACTION_FULL)
            send_full(c, path, entry->size);
        else
            send_delta(c, path, cfg->block_size);

        verified = recv_word(c, TAG_VERIFY);
        if (verified == 0)
            fprintf(stderr, "mpi-rsync: rank %d failed to verify %s\n",
                    c->peer, entry->rel_path);
    }
    recv_turn(c);
}

static void receive_file(Connection *c, const char *dst, const ManifestEntry *entry,
                         const SyncConfig *cfg, SyncStats *stats)
{
    SyncAction action = choose_action(dst, entry, cfg);
    struct stat st;
    char tmp[PATH_CAP];
    uint8_t digest[SHA256_DIGEST_LEN];
    uint32_t verified;
    int rc;

    ++stats->files_total;
    stats->logical_bytes += entry->size;
    send_word(c, (uint32_t)action, TAG_DECISION);
    if (cfg->verbose) {
        const char *label = action == ACTION_SKIP ? "skip" :
                            action == ACTION_FULL ? "full" : "delta";

        fprintf(stderr, "mpi-rsync[%" PRId32 "]: %s %s\n",
                stats->rank, label, dst);
    }
    if (action == ACTION_SKIP) {
        ++stats->files_skipped;
        if (!cfg->dry_run && lstat(dst, &st) == 0 && S_ISREG(st.st_mode)) {
            if (((uint32_t)(st.st_mode & 0777U) != (entry->mode & 0777U)) ||
                (int64_t)st.st_mtime != entry->mtime_sec) {
                if (fs_apply_metadata(dst, entry->mode, entry->mtime_sec) != 0)
                    fail(c->comm, "cannot update skipped file metadata", dst);
            }
        }
        return;
    }
    if (action == ACTION_FULL)
        ++stats->files_full;
    else
        ++stats->files_delta;

    /* A directory where the source has a file: refuse unless --delete is set.
     * Stage and verify the new file first so a failed transfer never removes
     * the existing destination tree. */
    int replace_dir = (lstat(dst, &st) == 0 && S_ISDIR(st.st_mode));
    if (replace_dir && !cfg->delete_extra)
        fail(c->comm, "type conflict: destination is a directory "
                      "(use --delete to replace it)", dst);
    if (cfg->dry_run)
        return;

    if (fs_ensure_parent_dirs(dst) != 0)
        fail(c->comm, "cannot prepare destination directory", dst);
    FILE *tmp_fp = fs_open_temp_file(dst, stats->rank, tmp, sizeof tmp);
    if (tmp_fp == NULL)
        fail(c->comm, "cannot create temporary file", dst);

    if (action == ACTION_FULL)
        rc = receive_full(c, tmp_fp, entry->size, digest);
    else
        rc = receive_delta(c, dst, tmp_fp, cfg->block_size, digest);

    if (rc != 0) {
        (void)unlink(tmp);
        fail(c->comm, "cannot reconstruct temporary file", dst);
    }

    verified = (uint32_t)(memcmp(digest, entry->sha256, sizeof digest) == 0);
    send_word(c, verified, TAG_VERIFY);
    if (!verified) {
        ++stats->verify_errors;
        if (unlink(tmp) != 0)
            fail(c->comm, "cannot remove unverified temporary file", tmp);
        return;
    }
    if (replace_dir && fs_remove_tree(dst) != 0) {
        (void)unlink(tmp);
        fail(c->comm, "cannot remove conflicting directory", dst);
    }
    if (fs_atomic_commit(tmp, dst, entry->mode, entry->mtime_sec) != 0) {
        (void)unlink(tmp);
        fail(c->comm, "cannot commit verified file", dst);
    }
}

static int collect_stats(MPI_Comm comm, int world_size, MpiTrafficCounter *traffic)
{
    int result = 0;

    printf("%-5s %6s %6s %6s %7s %14s %21s %19s %14s %13s\n",
           "Rank", "Full", "Delta", "Skip", "Deleted", "Logical bytes",
           "MPI transferred bytes", "Bandwidth saved (%)", "Elapsed (ms)",
           "Verify errors");

    for (int r = 1; r < world_size; ++r) {
        SyncStats stats;
        uint64_t transferred;
        double saved = 0.0;

        check_mpi(mpi_recv_exact(&stats, sizeof stats, r, TAG_STATS, comm,
                                 traffic), comm);
        char saved_text[32];

        transferred = stats.bytes_sent + stats.bytes_received;
        /* Saved = traffic avoided compared with copying every byte. For tiny
         * trees the fixed metadata cost (manifest, signatures) can exceed the
         * file bytes; print "-" instead of a meaningless negative figure. */
        if (stats.logical_bytes != 0 && transferred <= stats.logical_bytes) {
            saved = 100.0 * (1.0 - (double)transferred /
                                   (double)stats.logical_bytes);
            (void)snprintf(saved_text, sizeof saved_text, "%.2f", saved);
        } else {
            (void)snprintf(saved_text, sizeof saved_text, "-");
        }
        printf("%-5" PRId32 " %6" PRIu32 " %6" PRIu32 " %6" PRIu32
               " %7" PRIu32 " %14" PRIu64 " %21" PRIu64
               " %19s %14.3f %13" PRIu32 "\n",
               stats.rank, stats.files_full, stats.files_delta,
               stats.files_skipped, stats.files_deleted, stats.logical_bytes,
               transferred, saved_text, stats.elapsed_sec * 1000.0,
               stats.verify_errors);
        if (stats.verify_errors != 0)
            result = -1;
    }
    return result;
}

int sync_run_sender(const char *src_path, const SyncConfig *cfg,
                    int world_size, MPI_Comm comm)
{
    Manifest manifest;
    SyncConfig effective_cfg = *cfg;
    MpiTrafficCounter traffic;

    mpi_counter_reset(&traffic);
    manifest_init(&manifest);
    if (fs_scan_path(src_path, 1, &manifest, &effective_cfg.is_single_file) != 0)
        fail(comm, "cannot scan source", src_path);
    broadcast_manifest(&effective_cfg, &manifest, 0, comm, &traffic);

    for (int r = 1; r < world_size; ++r) {
        Connection c = {comm, r, &traffic};

        serve_receiver(&c, src_path, &effective_cfg, &manifest);
    }

    manifest_free(&manifest);
    check_mpi(MPI_Barrier(comm), comm);
    return collect_stats(comm, world_size, &traffic);
}

int sync_run_receiver(const char *dst_path, const SyncConfig *cfg,
                      int rank, MPI_Comm comm)
{
    double t0 = MPI_Wtime();
    SyncConfig effective_cfg = *cfg;
    SyncStats stats = {0};
    Manifest manifest;
    MpiTrafficCounter traffic;
    Connection c = {comm, 0, &traffic};
    struct stat st;
    int single_into_dir;

    mpi_counter_reset(&traffic);
    manifest_init(&manifest);
    broadcast_manifest(&effective_cfg, &manifest, rank, comm, &traffic);
    recv_turn(&c);

    stats.rank = rank;
    single_into_dir = effective_cfg.is_single_file &&
                      stat(dst_path, &st) == 0 && S_ISDIR(st.st_mode);
    if (!effective_cfg.is_single_file) {
        if (lstat(dst_path, &st) == 0 && !S_ISDIR(st.st_mode)) {
            if (!effective_cfg.delete_extra)
                fail(comm, "type conflict: destination root is not a directory "
                           "(use --delete to replace it)", dst_path);
            if (!effective_cfg.dry_run && unlink(dst_path) != 0)
                fail(comm, "cannot remove conflicting destination root", dst_path);
        }
        if (!effective_cfg.dry_run && fs_mkdir_p(dst_path, 0777U) != 0)
            fail(comm, "cannot create destination directory", dst_path);
    }

    for (uint32_t i = 0; i < manifest.count; ++i) {
        const ManifestEntry *entry = &manifest.entries[i];
        const char *dst = dst_path;
        char joined[PATH_CAP];

        if (!effective_cfg.is_single_file) {
            dst = joined_path(joined, sizeof joined, dst_path,
                              entry->rel_path, comm);
        } else if (single_into_dir) {
            const char *slash = strrchr(entry->rel_path, '/');
            const char *name = slash != NULL ? slash + 1 : entry->rel_path;

            dst = joined_path(joined, sizeof joined, dst_path, name, comm);
        }

        if (entry->is_dir) {
            /* Keep directories accessible until their children are committed. */
            uint32_t working_mode = entry->mode | S_IRWXU;
            struct stat existing;

            /* A file where the source has a directory: same --delete rule. */
            if (!effective_cfg.dry_run && lstat(dst, &existing) == 0 &&
                !S_ISDIR(existing.st_mode)) {
                if (!effective_cfg.delete_extra)
                    fail(comm, "type conflict: destination is not a directory "
                               "(use --delete to replace it)", dst);
                if (unlink(dst) != 0)
                    fail(comm, "cannot remove conflicting file", dst);
            }
            if (!effective_cfg.dry_run &&
                (fs_mkdir_p(dst, working_mode) != 0 ||
                 chmod(dst, (mode_t)working_mode) != 0))
                fail(comm, "cannot prepare destination directory", dst);
            ++stats.dirs_created;
            continue;
        }
        receive_file(&c, dst, entry, &effective_cfg, &stats);
    }

    if (effective_cfg.delete_extra && !effective_cfg.is_single_file &&
        stats.verify_errors == 0 &&
        fs_delete_extraneous(dst_path, &manifest, effective_cfg.dry_run,
                             effective_cfg.verbose, &stats.files_deleted) != 0)
        fail(comm, "cannot delete extraneous entries", dst_path);

    /* The manifest is sorted parent-first. Restore restrictive modes last,
     * visiting children before a parent can lose its search permission. */
    if (!effective_cfg.dry_run && !effective_cfg.is_single_file) {
        for (uint32_t i = manifest.count; i != 0; --i) {
            const ManifestEntry *entry = &manifest.entries[i - 1];
            char path[PATH_CAP];

            if (!entry->is_dir || (entry->mode & S_IRWXU) == S_IRWXU)
                continue;
            joined_path(path, sizeof path, dst_path, entry->rel_path, comm);
            if (chmod(path, (mode_t)entry->mode) != 0)
                fail(comm, "cannot restore directory permissions", path);
        }
    }

    manifest_free(&manifest);
    send_turn(&c);
    check_mpi(MPI_Barrier(comm), comm);

    /* Snapshot payload counters before sending the measurement itself. */
    stats.elapsed_sec = MPI_Wtime() - t0;
    stats.bytes_sent = traffic.bytes_sent;
    stats.bytes_received = traffic.bytes_received;
    send_bytes(&c, &stats, sizeof stats, TAG_STATS);
    return stats.verify_errors == 0 ? 0 : -1;
}
