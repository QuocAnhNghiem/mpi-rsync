#define _POSIX_C_SOURCE 200809L
#include "algo/hash.h"
#include "algo/delta.h"
#include "fs/files.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #expr); \
    exit(EXIT_FAILURE); \
} } while (0)

enum { BLOCK = 512, BASIS = 16 * BLOCK };

static void pattern(uint8_t *p, size_t n)
{
    uint32_t x = 123456789U;
    for (size_t i = 0; i < n; ++i) {
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        p[i] = (uint8_t)x;
    }
}

static void checksums(void)
{
    static const char *const input[] = {"", "abc"};
    static const char *const expected[] = {
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    };
    uint8_t data[20 * 1024], digest[SHA256_DIGEST_LEN];
    char hex[65];
    RollingChecksum rc;

    for (size_t i = 0; i < sizeof input / sizeof *input; ++i) {
        sha256_buffer((const uint8_t *)input[i], strlen(input[i]), digest);
        sha256_to_hex(digest, hex);
        CHECK(strcmp(hex, expected[i]) == 0);
    }

    pattern(data, sizeof data);
    rolling_init(&rc, data, BLOCK);
    for (size_t i = 0; i <= sizeof data - BLOCK; ++i) {
        if (i != 0)
            rolling_slide(&rc, data[i - 1], data[i + BLOCK - 1]);
        CHECK(rolling_digest(&rc) == rolling_compute(data + i, BLOCK));
    }
}

static void put_file(const char *name, const void *p, size_t n)
{
    FILE *f = fopen(name, "wb");
    CHECK(f != NULL);
    CHECK(fwrite(p, 1, n, f) == n);
    CHECK(fclose(f) == 0);
}

static int emit(const DeltaOpHeader *op, const uint8_t *data, void *ctx)
{
    FILE *f = ctx;
    CHECK(fwrite(op, sizeof *op, 1, f) == 1);
    if (op->op_type == DELTA_OP_LITERAL) {
        CHECK(op->value > 0 && data != NULL);
        CHECK(fwrite(data, 1, op->value, f) == op->value);
    } else {
        CHECK(op->op_type == DELTA_OP_MATCH ||
              (op->op_type == DELTA_OP_END && op->value == 0));
    }
    return 0;
}

static int next_op(DeltaOpHeader *op, uint8_t **buf, size_t *cap, void *ctx)
{
    FILE *f = ctx;
    CHECK(fread(op, sizeof *op, 1, f) == 1);
    if (op->op_type == DELTA_OP_LITERAL) {
        if (*cap < op->value) {
            uint8_t *p = realloc(*buf, op->value);
            CHECK(p != NULL);
            *buf = p;
            *cap = op->value;
        }
        CHECK(fread(*buf, 1, op->value, f) == op->value);
    }
    return 0;
}

static void round_trip(const uint8_t *old, size_t old_len,
                       const uint8_t *src, size_t n, size_t min_match)
{
    SigTable table;
    BlockSig *sigs = NULL;
    uint32_t count = 0;
    uint64_t matches = 0, literals = 0;
    uint8_t digest[SHA256_DIGEST_LEN], expected[SHA256_DIGEST_LEN];
    FILE *stream = tmpfile();
    FILE *out;

    CHECK(stream != NULL);
    put_file("basis", old, old_len);
    put_file("src", src, n);
    CHECK(delta_build_signatures("basis", BLOCK, &sigs, &count) == 0);
    CHECK(sigtable_init(&table, sigs, count) == 0);
    CHECK(delta_encode_file("src", BLOCK, &table, emit, stream,
                            &matches, &literals) == 0);
    CHECK(matches >= min_match && matches + literals == n);
    CHECK(fseek(stream, 0, SEEK_SET) == 0);
    CHECK(delta_reconstruct_file("basis", "out", BLOCK, next_op, stream,
                                 digest) == 0);
    CHECK(fgetc(stream) == EOF && !ferror(stream));
    sha256_buffer(src, n, expected);
    CHECK(memcmp(digest, expected, sizeof digest) == 0);
    out = fopen("out", "rb");
    CHECK(out != NULL);
    for (size_t i = 0; i < n; ++i)
        CHECK(fgetc(out) == src[i]);
    CHECK(fgetc(out) == EOF && !ferror(out));
    CHECK(fclose(out) == 0 && fclose(stream) == 0);
    CHECK(unlink("out") == 0);
    sigtable_free(&table);
    free(sigs);
}

static void deltas(void)
{
    uint8_t old[BASIS], edited[BASIS + 137];
    pattern(old, sizeof old);
    round_trip(old, BASIS, old, BASIS, BASIS);
    memcpy(edited, old, BASIS);
    edited[BASIS / 2] ^= 255;
    round_trip(old, BASIS, edited, BASIS, BASIS - BLOCK);
    memset(edited, 0xa5, 137);
    memcpy(edited + 137, old, BASIS);
    round_trip(old, BASIS, edited, sizeof edited, BASIS);
    round_trip(old, BASIS, old + 137, BASIS - 137, BASIS - BLOCK);
    round_trip(old, 0, old, 0, 0);
    round_trip(old, 11, old + 1, 17, 0);

    /* Files larger than the encoder's streaming buffer (2 x 64 KiB + B),
     * with an insertion near the start and an edit near the end. */
    {
        size_t big = 600U * 1024U;
        uint8_t *basis = malloc(big);
        uint8_t *src = malloc(big + 1000U);

        CHECK(basis != NULL && src != NULL);
        pattern(basis, big);
        memset(src, 0x5a, 1000);
        memcpy(src + 1000, basis, big);
        src[big - 5000] ^= 1;
        round_trip(basis, big, src, big + 1000U, big - 2U * BLOCK);
        free(basis);
        free(src);
    }
    CHECK(unlink("basis") == 0 && unlink("src") == 0);
}

/* A weak-checksum hit with a different strong hash must not match. */
static void weak_collision(void)
{
    uint8_t block[BLOCK];
    BlockSig fake;
    SigTable table;
    uint32_t index = 12345;

    pattern(block, sizeof block);
    fake.block_idx = 0;
    fake.block_len = BLOCK;
    fake.weak_checksum = rolling_compute(block, BLOCK);  /* same weak sum */
    memset(fake.strong_hash, 0, sizeof fake.strong_hash); /* wrong SHA-256 */
    CHECK(sigtable_init(&table, &fake, 1) == 0);
    CHECK(sigtable_lookup(&table, fake.weak_checksum, block, BLOCK, &index) == 0);
    CHECK(index == 12345);
    sha256_buffer(block, BLOCK, fake.strong_hash);        /* now correct */
    CHECK(sigtable_lookup(&table, fake.weak_checksum, block, BLOCK, &index) == 1);
    CHECK(index == 0);
    sigtable_free(&table);
}

static void manifests(void)
{
    Manifest m;
    uint32_t single = 1;
    uint8_t digest[SHA256_DIGEST_LEN];
    static const char *const names[] = {"a", "a/b", "z"};

    CHECK(mkdir("tree", 0700) == 0);
    put_file("tree/z", "", 0);
    CHECK(mkdir("tree/a", 0700) == 0);
    put_file("tree/a/b", "abc", 3);
    manifest_init(&m);
    CHECK(fs_scan_path("tree", 1, &m, &single) == 0);
    CHECK(single == 0 && m.count == 3);
    for (size_t i = 0; i < 3; ++i)
        CHECK(strcmp(m.entries[i].rel_path, names[i]) == 0);
    CHECK(m.entries[0].is_dir && !m.entries[1].is_dir && !m.entries[2].is_dir);
    CHECK(m.entries[1].size == 3 && m.entries[2].size == 0);
    sha256_buffer((const uint8_t *)"abc", 3, digest);
    CHECK(memcmp(digest, m.entries[1].sha256, sizeof digest) == 0);
    ManifestEntry tmp = m.entries[0];
    m.entries[0] = m.entries[2];
    m.entries[2] = tmp;
    manifest_sort(&m);
    for (size_t i = 0; i < 3; ++i)
        CHECK(strcmp(m.entries[i].rel_path, names[i]) == 0);
    manifest_free(&m);
    CHECK(unlink("tree/z") == 0 && unlink("tree/a/b") == 0);
    CHECK(rmdir("tree/a") == 0 && rmdir("tree") == 0);
}

int main(void)
{
    char dir[] = "/tmp/mpi-rsync-unit-XXXXXX";
    checksums();
    weak_collision();
    CHECK(mkdtemp(dir) != NULL && chdir(dir) == 0);
    deltas();
    manifests();
    CHECK(chdir("/") == 0 && rmdir(dir) == 0);
    puts("Unit tests passed");
    return 0;
}
