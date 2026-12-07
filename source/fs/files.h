#ifndef MPI_RSYNC_FS_UTILS_H
#define MPI_RSYNC_FS_UTILS_H

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include "app/protocol.h"

typedef struct {
    ManifestEntry *entries;
    uint32_t       count;
    uint32_t       capacity;
} Manifest;

void manifest_init(Manifest *m);
void manifest_free(Manifest *m);
int  manifest_push(Manifest *m, const ManifestEntry *entry);
void manifest_sort(Manifest *m);

/* Scan a single file or directory recursively into a sorted Manifest.
 * Sets *out_is_single_file = 1 if root_path is a regular file, 0 if directory.
 * Computes SHA-256 for regular files if compute_hash != 0. */
int  fs_scan_path(const char *root_path, int compute_hash,
                  Manifest *out_manifest, uint32_t *out_is_single_file);

/* Path & filesystem operations */
int  fs_path_join(char *out, size_t out_sz, const char *base, const char *rel);
int  fs_mkdir_p(const char *dir_path, uint32_t mode);
int  fs_ensure_parent_dirs(const char *filepath);
int  fs_apply_metadata(const char *filepath, uint32_t mode, int64_t mtime_sec);
int  fs_atomic_commit(const char *tmp_path, const char *dst_path,
                      uint32_t mode, int64_t mtime_sec);
int   fs_make_temp_path(const char *dst_path, int rank, char *out_tmp, size_t out_sz);
/* Create an exclusive temporary file in dst_path's directory using mkstemp(). */
FILE *fs_open_temp_file(const char *dst_path, int rank, char *out_tmp, size_t out_sz);
/* Remove a directory tree without following symlinks (used for type conflicts). */
int  fs_remove_tree(const char *path);
int  fs_delete_extraneous(const char *dst_root, const Manifest *src_manifest,
                          int dry_run, int verbose, uint32_t *out_deleted);

#endif /* MPI_RSYNC_FS_UTILS_H */
