#define _POSIX_C_SOURCE 200809L
#define _XOPEN_SOURCE 700 /* nftw() */

#include "fs/files.h"
#include "algo/hash.h"

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <ftw.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>

static int fail_with(int reason)
{
    errno = reason;
    return -1;
}

void manifest_init(Manifest *m)
{
    *m = (Manifest){0};
}

void manifest_free(Manifest *m)
{
    if (m != NULL) {
        free(m->entries);
        manifest_init(m);
    }
}

int manifest_push(Manifest *m, const ManifestEntry *entry)
{
    ManifestEntry copy;
    if (m == NULL || entry == NULL ||
        memchr(entry->rel_path, '\0', sizeof entry->rel_path) == NULL)
        return fail_with(EINVAL);

    /* The caller may be copying an entry already in this manifest. */
    copy = *entry;
    if (m->count == m->capacity) {
        uint32_t next;
        ManifestEntry *grown;
        if (m->capacity == UINT32_MAX)
            return fail_with(EOVERFLOW);
        next = m->capacity == 0 ? 16U :
               m->capacity > UINT32_MAX / 2U ? UINT32_MAX : m->capacity * 2U;
        if (SIZE_MAX / next < sizeof *grown)
            return fail_with(EOVERFLOW);
        grown = realloc(m->entries, (size_t)next * sizeof *grown);
        if (grown == NULL)
            return -1;
        m->entries = grown;
        m->capacity = next;
    }
    m->entries[m->count++] = copy;
    return 0;
}

static int compare_entries(const void *left, const void *right)
{
    const ManifestEntry *first = left;
    const ManifestEntry *second = right;
    return strcmp(first->rel_path, second->rel_path);
}

void manifest_sort(Manifest *m)
{
    /* A parent is a strict string prefix of every descendant. */
    if (m->count > 1)
        qsort(m->entries, m->count, sizeof *m->entries, compare_entries);
}

int fs_path_join(char *out, size_t out_sz, const char *base, const char *rel)
{
    size_t base_len;
    size_t rel_len;
    size_t separator;

    if (out == NULL || base == NULL || rel == NULL)
        return fail_with(EINVAL);
    base_len = strlen(base);
    if (base_len != 0) {
        while (*rel == '/')
            ++rel;
    }
    rel_len = strlen(rel);
    separator = base_len != 0 && rel_len != 0 && base[base_len - 1] != '/';
    if (base_len >= out_sz || separator >= out_sz - base_len ||
        rel_len >= out_sz - base_len - separator)
        return fail_with(ENAMETOOLONG);
    memmove(out, base, base_len);
    if (separator != 0)
        out[base_len] = '/';
    memmove(out + base_len + separator, rel, rel_len + 1);
    return 0;
}

static int make_one_dir(const char *path, mode_t mode)
{
    struct stat info;
    if (mkdir(path, mode) == 0)
        return 0;
    if (errno != EEXIST || lstat(path, &info) != 0)
        return -1;
    return S_ISDIR(info.st_mode) ? 0 : fail_with(ENOTDIR);
}

int fs_mkdir_p(const char *dir_path, uint32_t mode)
{
    char *path;
    char *cursor;
    int result = 0;

    if (dir_path == NULL || *dir_path == '\0')
        return fail_with(EINVAL);
    path = strdup(dir_path);
    if (path == NULL)
        return -1;
    cursor = path;
    while (*cursor != '\0') {
        while (*cursor == '/')
            ++cursor;
        if (*cursor == '\0')
            break;
        while (*cursor != '\0' && *cursor != '/')
            ++cursor;
        char saved = *cursor;
        *cursor = '\0';
        result = make_one_dir(path, (mode_t)(mode & 07777U));
        *cursor = saved;
        if (result != 0)
            break;
    }
    free(path);
    return result;
}

int fs_ensure_parent_dirs(const char *filepath)
{
    char *parent;
    char *slash;
    int result = 0;

    if (filepath == NULL || *filepath == '\0')
        return fail_with(EINVAL);
    parent = strdup(filepath);
    if (parent == NULL)
        return -1;
    slash = strrchr(parent, '/');
    if (slash != NULL && slash != parent) {
        *slash = '\0';
        result = fs_mkdir_p(parent, 0777U);
    }
    free(parent);
    return result;
}

int fs_apply_metadata(const char *filepath, uint32_t mode, int64_t mtime_sec)
{
    struct timespec times[2] = {{0, UTIME_OMIT}, {0, 0}};
    times[1].tv_sec = (time_t)mtime_sec;
    if ((int64_t)times[1].tv_sec != mtime_sec)
        return fail_with(EOVERFLOW);
    if (chmod(filepath, (mode_t)(mode & 0777U)) != 0)
        return -1;
    return utimensat(AT_FDCWD, filepath, times, 0);
}

int fs_atomic_commit(const char *tmp_path, const char *dst_path,
                     uint32_t mode, int64_t mtime_sec)
{
    if (fs_apply_metadata(tmp_path, mode, mtime_sec) != 0)
        return -1;
    return rename(tmp_path, dst_path);
}

#define TEMP_PREFIX ".mpi_rsync_tmp_"

int fs_make_temp_path(const char *dst_path, int rank, char *out_tmp, size_t out_sz)
{
    const char *slash;
    const char *basename;
    size_t prefix_len;
    size_t name_len;
    char tag[96];
    int tag_len;

    if (dst_path == NULL || out_tmp == NULL)
        return fail_with(EINVAL);
    slash = strrchr(dst_path, '/');
    basename = slash == NULL ? dst_path : slash + 1;
    if (*basename == '\0' || strcmp(basename, ".") == 0 ||
        strcmp(basename, "..") == 0)
        return fail_with(EINVAL);
    prefix_len = (size_t)(basename - dst_path);
    name_len = strlen(basename);
    tag_len = snprintf(tag, sizeof tag, TEMP_PREFIX "%d_%" PRIdMAX "_",
                       rank, (intmax_t)getpid());
    if (tag_len < 0 || (size_t)tag_len >= sizeof tag)
        return fail_with(EOVERFLOW);
    if (prefix_len >= out_sz || (size_t)tag_len >= out_sz - prefix_len ||
        name_len >= out_sz - prefix_len - (size_t)tag_len)
        return fail_with(ENAMETOOLONG);

    /* Move the basename first to allow dst_path == out_tmp. */
    memmove(out_tmp + prefix_len + (size_t)tag_len, basename, name_len + 1);
    memmove(out_tmp, dst_path, prefix_len);
    memcpy(out_tmp + prefix_len, tag, (size_t)tag_len);
    return 0;
}

FILE *fs_open_temp_file(const char *dst_path, int rank, char *out_tmp, size_t out_sz)
{
    const char *slash;
    size_t prefix_len;
    char tmpl[64];
    int tmpl_len;
    int fd;
    FILE *fp;

    if (dst_path == NULL || out_tmp == NULL) {
        errno = EINVAL;
        return NULL;
    }
    slash = strrchr(dst_path, '/');
    prefix_len = slash == NULL ? 0 : (size_t)(slash - dst_path + 1);
    tmpl_len = snprintf(tmpl, sizeof tmpl, TEMP_PREFIX "%d_XXXXXX", rank);
    if (tmpl_len < 0 || (size_t)tmpl_len >= sizeof tmpl) {
        errno = EOVERFLOW;
        return NULL;
    }
    if (prefix_len + (size_t)tmpl_len >= out_sz) {
        errno = ENAMETOOLONG;
        return NULL;
    }
    if (prefix_len != 0)
        memcpy(out_tmp, dst_path, prefix_len);
    memcpy(out_tmp + prefix_len, tmpl, (size_t)tmpl_len + 1);

    fd = mkstemp(out_tmp);
    if (fd < 0)
        return NULL;
    fp = fdopen(fd, "wb");
    if (fp == NULL) {
        int saved = errno;
        (void)close(fd);
        (void)unlink(out_tmp);
        errno = saved;
        return NULL;
    }
    return fp;
}

/* Strip trailing slashes so a symlink named as the root cannot force a
 * directory traversal merely by adding a slash after its name. */
static char *copy_root(const char *root)
{
    size_t len;
    char *copy;
    if (root == NULL || *root == '\0') {
        errno = EINVAL;
        return NULL;
    }
    copy = strdup(root);
    if (copy == NULL)
        return NULL;
    len = strlen(copy);
    while (len > 1 && copy[len - 1] == '/')
        copy[--len] = '\0';
    return copy;
}

static int hash_regular_at(int parent_fd, const char *name,
                           uint8_t digest[SHA256_DIGEST_LEN])
{
    int fd = openat(parent_fd, name, O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
    struct stat info;
    uint8_t buffer[16384];
    Sha256Ctx hash;
    int result = -1;

    if (fd < 0)
        return -1;
    if (fstat(fd, &info) != 0)
        goto finish;
    if (!S_ISREG(info.st_mode)) {
        errno = EINVAL;
        goto finish;
    }
    sha256_init(&hash);
    for (;;) {
        ssize_t count = read(fd, buffer, sizeof buffer);
        if (count > 0) {
            sha256_update(&hash, buffer, (size_t)count);
        } else if (count == 0) {
            sha256_final(&hash, digest);
            result = 0;
            break;
        } else if (errno != EINTR) {
            break;
        }
    }
finish:
    if (close(fd) != 0)
        result = -1;
    return result;
}

static int record_entry(Manifest *manifest, int parent_fd, const char *name,
                        const char *relative, const struct stat *info, int hash)
{
    ManifestEntry entry = {0};
    size_t len = strlen(relative);

    if (len >= sizeof entry.rel_path)
        return fail_with(ENAMETOOLONG);
    memcpy(entry.rel_path, relative, len + 1);
    entry.is_dir = S_ISDIR(info->st_mode) ? 1U : 0U;
    entry.mode = (uint32_t)(info->st_mode & 0777U);
    entry.mtime_sec = (int64_t)info->st_mtime;
    if (!entry.is_dir) {
        if (info->st_size < 0)
            return fail_with(EOVERFLOW);
        entry.size = (uint64_t)info->st_size;
        if (hash && hash_regular_at(parent_fd, name, entry.sha256) != 0)
            return -1;
    }
    return manifest_push(manifest, &entry);
}

typedef struct {
    Manifest *collect;
    const Manifest *keep;
    int sorted;
    int hash;
    int dry_run;
    int verbose;
    uint32_t deleted;
} WalkState;

static int contains_path(const WalkState *state, const char *path)
{
    const Manifest *manifest = state->keep;
    uint32_t low = 0;
    uint32_t high = manifest->count;

    /* Scanned manifests are sorted, but callers can also build one by hand. */
    if (!state->sorted) {
        for (uint32_t pos = 0; pos < high; ++pos) {
            if (strcmp(path, manifest->entries[pos].rel_path) == 0)
                return 1;
        }
        return 0;
    }
    while (low < high) {
        uint32_t mid = low + (high - low) / 2;
        int order = strcmp(path, manifest->entries[mid].rel_path);
        if (order == 0)
            return 1;
        if (order < 0)
            high = mid;
        else
            low = mid + 1;
    }
    return 0;
}

/* Operate relative to open directory descriptors. Children are processed
 * before rmdir, and ignored entries also protect their containing directory.
 * The same retention logic runs in dry-run mode without touching the tree. */
static int walk_dir(int parent_fd, const char *name, const char *relative,
                    WalkState *state, int *has_survivors)
{
    int fd = openat(parent_fd, name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
    DIR *dir;
    int result = -1;

    if (fd < 0)
        return -1;
    dir = fdopendir(fd);
    if (dir == NULL) {
        int saved = errno;
        (void)close(fd);
        return fail_with(saved);
    }

    *has_survivors = 0;
    for (;;) {
        struct dirent *item;
        struct stat info;
        char child[MAX_REL_PATH];
        int retained_children = 0;
        int is_dir;

        errno = 0;
        item = readdir(dir);
        if (item == NULL) {
            if (errno == 0)
                result = 0;
            break;
        }
        if (strcmp(item->d_name, ".") == 0 || strcmp(item->d_name, "..") == 0)
            continue;
        if (state->keep != NULL &&
            strncmp(item->d_name, TEMP_PREFIX, sizeof TEMP_PREFIX - 1) == 0) {
            *has_survivors = 1;
            continue;
        }
        if (fstatat(fd, item->d_name, &info, AT_SYMLINK_NOFOLLOW) != 0)
            break;
        is_dir = S_ISDIR(info.st_mode);
        if (!is_dir && !S_ISREG(info.st_mode)) {
            /* Like rsync without -l/-D: symlinks, FIFOs and devices are not
             * copied, but the user is told instead of losing them silently. */
            if (state->collect != NULL)
                fprintf(stderr, "skipping non-regular file \"%s%s%s\"\n",
                        relative, relative[0] != '\0' ? "/" : "",
                        item->d_name);
            *has_survivors = 1;
            continue;
        }
        if (fs_path_join(child, sizeof child, relative, item->d_name) != 0)
            break;
        if (state->collect != NULL &&
            record_entry(state->collect, fd, item->d_name, child,
                         &info, state->hash) != 0)
            break;
        if (is_dir && walk_dir(fd, item->d_name, child, state,
                               &retained_children) != 0)
            break;

        if (state->keep == NULL)
            continue;
        if (retained_children || contains_path(state, child)) {
            *has_survivors = 1;
            continue;
        }
        if (state->deleted == UINT32_MAX) {
            errno = EOVERFLOW;
            break;
        }
        if (!state->dry_run &&
            unlinkat(fd, item->d_name, is_dir ? AT_REMOVEDIR : 0) != 0)
            break;
        ++state->deleted;
        if (state->verbose)
            fprintf(stderr, "%s %s\n",
                    state->dry_run ? "would delete" : "deleted", child);
    }

    int saved = errno;
    if (closedir(dir) != 0 && result == 0)
        return -1;
    if (result != 0)
        errno = saved;
    return result;
}

int fs_scan_path(const char *root_path, int compute_hash,
                 Manifest *out_manifest, uint32_t *out_is_single_file)
{
    struct stat info;
    WalkState state = {0};
    char *root;
    int result = -1;

    if (out_manifest == NULL || out_is_single_file == NULL)
        return fail_with(EINVAL);
    manifest_init(out_manifest);
    *out_is_single_file = 0;
    root = copy_root(root_path);
    if (root == NULL)
        return -1;

    if (lstat(root, &info) == 0) {
        if (S_ISDIR(info.st_mode)) {
            int survivors;
            state.collect = out_manifest;
            state.hash = compute_hash;
            result = walk_dir(AT_FDCWD, root, "", &state, &survivors);
        } else if (S_ISREG(info.st_mode)) {
            const char *slash = strrchr(root, '/');
            const char *basename = slash == NULL ? root : slash + 1;
            result = record_entry(out_manifest, AT_FDCWD, root, basename,
                                  &info, compute_hash);
            if (result == 0)
                *out_is_single_file = 1;
        } else {
            /* An unsupported source root is not an empty directory: reporting
             * it as one could turn a later --delete into a destructive sync. */
            errno = S_ISLNK(info.st_mode) ? ELOOP : EINVAL;
        }
    }
    free(root);
    if (result != 0) {
        manifest_free(out_manifest);
        return -1;
    }
    manifest_sort(out_manifest);
    return 0;
}

int fs_delete_extraneous(const char *dst_root, const Manifest *src_manifest,
                         int dry_run, int verbose, uint32_t *out_deleted)
{
    WalkState state = {0};
    char *root;
    int survivors;
    int result;

    if (out_deleted != NULL)
        *out_deleted = 0;
    if (src_manifest == NULL ||
        (src_manifest->count != 0 && src_manifest->entries == NULL))
        return fail_with(EINVAL);
    state.keep = src_manifest;
    state.sorted = 1;
    state.dry_run = dry_run;
    state.verbose = verbose;
    for (uint32_t pos = 0; pos < src_manifest->count; ++pos) {
        const char *path = src_manifest->entries[pos].rel_path;
        if (memchr(path, '\0', MAX_REL_PATH) == NULL)
            return fail_with(EINVAL);
        if (pos != 0 && strcmp(src_manifest->entries[pos - 1].rel_path, path) > 0)
            state.sorted = 0;
    }
    root = copy_root(dst_root);
    if (root == NULL)
        return -1;
    {
        struct stat info;
        if (lstat(root, &info) != 0) {
            if (errno == ENOENT) {
                free(root);
                return 0;
            }
            free(root);
            return -1;
        }
    }
    result = walk_dir(AT_FDCWD, root, "", &state, &survivors);
    free(root);
    if (out_deleted != NULL)
        *out_deleted = state.deleted;
    return result;
}

static int remove_entry(const char *path, const struct stat *info, int flag,
                        struct FTW *ftw)
{
    (void)info;
    (void)ftw;
    return flag == FTW_DP ? rmdir(path) : unlink(path);
}

int fs_remove_tree(const char *path)
{
    if (path == NULL)
        return fail_with(EINVAL);
    /* FTW_DEPTH visits children first; FTW_PHYS never follows symlinks. */
    return nftw(path, remove_entry, 16, FTW_DEPTH | FTW_PHYS);
}
