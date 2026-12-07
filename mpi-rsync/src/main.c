#define _POSIX_C_SOURCE 200809L

#include "sync_engine.h"

#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum ParseResult {
    PARSE_RUN,
    PARSE_HELP,
    PARSE_ERROR
};

static void usage(FILE *out, const char *program)
{
    fprintf(out,
            "Usage: %s [options] <src_path> <dst_path>\n"
            "  -b, --block-size N  Delta block size in bytes (%u..%u, default %u)\n"
            "      --delete        Remove destination entries absent from source\n"
            "      --checksum      Compare SHA-256 before selecting a transfer\n"
            "      --full-only     Transfer every file in full\n"
            "      --dry-run       Report decisions without changing files\n"
            "  -v, --verbose       Print each receiver's file decisions\n"
            "  -h, --help          Show this help\n"
            "In <dst_path>, \"%%r\" is replaced by the receiver rank, so several\n"
            "receivers on one host can use distinct directories (e.g. /tmp/dst_%%r).\n",
            program, MIN_BLOCK_SIZE, MAX_BLOCK_SIZE, DEFAULT_BLOCK_SIZE);
}

static int parse_block_size(const char *text, uint32_t *size)
{
    char *end;
    uintmax_t value;

    if (text[0] < '0' || text[0] > '9')
        return -1;
    errno = 0;
    value = strtoumax(text, &end, 10);
    if (errno != 0 || *end != '\0' ||
        value < MIN_BLOCK_SIZE || value > MAX_BLOCK_SIZE)
        return -1;
    *size = (uint32_t)value;
    return 0;
}

/* Parse long options directly to keep the CLI independent of GNU getopt_long. */
static enum ParseResult parse_args(int argc, char **argv, SyncConfig *cfg,
                                   const char **src, const char **dst)
{
    int options = 1;

    cfg->block_size = DEFAULT_BLOCK_SIZE;
    for (int i = 1; i < argc; ++i) {
        const char *arg = argv[i];
        const char *block = NULL;

        if (!options || arg[0] != '-' || arg[1] == '\0') {
            if (*src == NULL)
                *src = arg;
            else if (*dst == NULL)
                *dst = arg;
            else
                return PARSE_ERROR;
        } else if (strcmp(arg, "--") == 0) {
            options = 0;
        } else if (strcmp(arg, "-h") == 0 || strcmp(arg, "--help") == 0) {
            return PARSE_HELP;
        } else if (strcmp(arg, "-b") == 0 || strcmp(arg, "--block-size") == 0) {
            if (++i == argc)
                return PARSE_ERROR;
            block = argv[i];
        } else if (strncmp(arg, "--block-size=", 13) == 0) {
            block = arg + 13;
        } else if (strncmp(arg, "-b", 2) == 0) {
            block = arg + 2;
        } else if (strcmp(arg, "--delete") == 0) {
            cfg->delete_extra = 1;
        } else if (strcmp(arg, "--checksum") == 0) {
            cfg->force_checksum = 1;
        } else if (strcmp(arg, "--full-only") == 0) {
            cfg->full_only = 1;
        } else if (strcmp(arg, "--dry-run") == 0) {
            cfg->dry_run = 1;
        } else if (strcmp(arg, "-v") == 0 || strcmp(arg, "--verbose") == 0) {
            cfg->verbose = 1;
        } else {
            return PARSE_ERROR;
        }

        if (block != NULL && parse_block_size(block, &cfg->block_size) != 0)
            return PARSE_ERROR;
    }
    return *src != NULL && *dst != NULL ? PARSE_RUN : PARSE_ERROR;
}

/* Replace every "%r" in a destination template with the receiver rank. */
static int expand_rank(const char *tmpl, int rank, char *out, size_t cap)
{
    size_t used = 0;

    for (const char *p = tmpl; *p != '\0'; ++p) {
        int n;

        if (p[0] == '%' && p[1] == 'r') {
            n = snprintf(out + used, cap - used, "%d", rank);
            ++p;
        } else {
            n = snprintf(out + used, cap - used, "%c", *p);
        }
        if (n < 0 || (size_t)n >= cap - used)
            return -1;
        used += (size_t)n;
    }
    if (used == 0 && cap != 0)
        out[0] = '\0';
    return 0;
}

int main(int argc, char **argv)
{
    MPI_Comm comm;
    SyncConfig cfg = {0};
    const char *src = NULL;
    const char *dst = NULL;
    int rank;
    int world_size;
    int local_parse;
    int global_parse;
    int result = EXIT_SUCCESS;

    if (MPI_Init(&argc, &argv) != MPI_SUCCESS)
        return EXIT_FAILURE;
    comm = MPI_COMM_WORLD;
    if (MPI_Comm_rank(comm, &rank) != MPI_SUCCESS ||
        MPI_Comm_size(comm, &world_size) != MPI_SUCCESS) {
        (void)MPI_Abort(comm, EXIT_FAILURE);
        return EXIT_FAILURE;
    }

    /* All ranks must agree to enter the engine before its first broadcast. */
    local_parse = parse_args(argc, argv, &cfg, &src, &dst);
    if (MPI_Allreduce(&local_parse, &global_parse, 1, MPI_INT, MPI_MAX,
                      comm) != MPI_SUCCESS) {
        (void)MPI_Abort(comm, EXIT_FAILURE);
        return EXIT_FAILURE;
    }

    if (global_parse == PARSE_HELP) {
        if (rank == 0)
            usage(stdout, argv[0]);
    } else if (global_parse == PARSE_ERROR) {
        if (rank == 0)
            usage(stderr, argv[0]);
        result = EXIT_FAILURE;
    } else if (world_size < 2) {
        if (rank == 0)
            fputs("mpi-rsync requires at least two MPI ranks.\n", stderr);
        result = EXIT_FAILURE;
    } else {
        int rc;

        char dst_rank[4096];

        if (rank == 0) {
            rc = sync_run_sender(src, &cfg, world_size, comm);
        } else if (expand_rank(dst, rank, dst_rank, sizeof dst_rank) != 0) {
            fprintf(stderr, "mpi-rsync[%d]: destination path too long\n", rank);
            (void)MPI_Abort(comm, EXIT_FAILURE);
            rc = -1;
        } else {
            rc = sync_run_receiver(dst_rank, &cfg, rank, comm);
        }
        if (rc != 0)
            result = EXIT_FAILURE;
    }

    if (MPI_Finalize() != MPI_SUCCESS)
        result = EXIT_FAILURE;
    return result;
}
