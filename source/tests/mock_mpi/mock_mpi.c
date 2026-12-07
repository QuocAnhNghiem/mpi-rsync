#define _POSIX_C_SOURCE 200809L
#include "mpi.h"

#include <errno.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

enum { LIMIT = 8, BROADCAST = -777, BARRIER = -778 };
typedef struct { int32_t tag; uint64_t len; } Frame;
typedef struct Message {
    struct Message *next;
    Frame header;
    unsigned char data[];
} Message;

static int p[LIMIT][LIMIT][2], g_rank, g_size;
static Message *head[LIMIT], *tail[LIMIT];
static pid_t children[LIMIT];

static void kill_children(void)
{
    for (int i = 0; i < g_size; ++i)
        if (children[i] > 0)
            (void)kill(children[i], SIGKILL);
}

static void supervise(int live, int failed)
{
    if (failed)
        kill_children();
    while (live > 0) {
        int status;
        pid_t child = waitpid(-1, &status, 0);
        if (child < 0) {
            if (errno == EINTR)
                continue;
            exit(1);
        }
        for (int i = 0; i < g_size; ++i) {
            if (children[i] != child)
                continue;
            children[i] = 0;
            --live;
            if (!WIFEXITED(status) || WEXITSTATUS(status) != 0) {
                failed = 1;
                kill_children();
            }
            break;
        }
    }
    exit(failed ? 1 : 0);
}

static void close_ends(int rank)
{
    for (int i = 0; i < g_size; ++i) {
        for (int j = 0; j < g_size; ++j) {
            if (i == j)
                continue;
            if (rank != j)
                close(p[i][j][0]);
            if (rank != i)
                close(p[i][j][1]);
        }
    }
}

int MPI_Init(int *argc, char ***argv)
{
    const char *s = getenv("MOCK_MPI_NP");
    int live = 0;
    (void)argc;
    (void)argv;
    g_size = 2;
    if (s) {
        char *end;
        long n = strtol(s, &end, 10);
        if (*end || n < 1 || n > LIMIT) {
            fputs("MOCK_MPI_NP must be 1 through 8\n", stderr);
            exit(1);
        }
        g_size = (int)n;
    }
    for (int i = 0; i < g_size; ++i)
        for (int j = 0; j < g_size; ++j)
            if (i != j && pipe(p[i][j]) < 0) {
                perror("pipe");
                exit(1);
            }

    fflush(NULL);
    for (int i = 0; i < g_size; ++i) {
        pid_t pid = fork();
        if (pid == 0) {
            g_rank = i;
            close_ends(i);
            return MPI_SUCCESS;
        }
        if (pid < 0) {
            perror("fork");
            break;
        }
        children[live++] = pid;
    }
    close_ends(-1);
    supervise(live, live != g_size);
    return MPI_ERR_OTHER;
}

int MPI_Comm_rank(MPI_Comm comm, int *rank)
{
    (void)comm;
    *rank = g_rank;
    return MPI_SUCCESS;
}

int MPI_Comm_size(MPI_Comm comm, int *size)
{
    (void)comm;
    *size = g_size;
    return MPI_SUCCESS;
}

static int valid_size(int count, int width)
{
    return count >= 0 && width > 0 && (size_t)count <= SIZE_MAX / (size_t)width;
}

static void send_bytes(int fd, const void *buf, size_t n)
{
    const unsigned char *s = buf;
    while (n) {
        ssize_t k = write(fd, s, n > INT_MAX ? INT_MAX : n);
        if (k < 0 && errno == EINTR)
            continue;
        if (k <= 0)
            _exit(1);
        s += k;
        n -= (size_t)k;
    }
}

static void recv_bytes(int fd, void *buf, size_t n)
{
    unsigned char *s = buf;
    while (n) {
        ssize_t k = read(fd, s, n > INT_MAX ? INT_MAX : n);
        if (k < 0 && errno == EINTR)
            continue;
        if (k <= 0)
            _exit(1);
        s += k;
        n -= (size_t)k;
    }
}

static Message *message(Frame h)
{
    if (h.len > SIZE_MAX - sizeof(Message))
        _exit(1);
    Message *m = malloc(sizeof *m + (size_t)h.len);
    if (!m)
        _exit(1);
    m->header = h;
    m->next = NULL;
    return m;
}

static void enqueue(int src, Message *m)
{
    if (tail[src])
        tail[src]->next = m;
    else
        head[src] = m;
    tail[src] = m;
}

int MPI_Send(const void *buf, int count, MPI_Datatype type, int dst, int tag,
             MPI_Comm comm)
{
    Frame h = {0};
    (void)comm;
    if (dst < 0 || dst >= g_size || !valid_size(count, type))
        return MPI_ERR_OTHER;
    h.tag = tag;
    h.len = (size_t)count * (size_t)type;
    if (dst == g_rank) {
        Message *m = message(h);
        if (h.len)
            memcpy(m->data, buf, (size_t)h.len);
        enqueue(dst, m);
    } else {
        send_bytes(p[g_rank][dst][1], &h, sizeof h);
        send_bytes(p[g_rank][dst][1], buf, (size_t)h.len);
    }
    return MPI_SUCCESS;
}

static int matches(int want, int tag)
{
    return want == tag || (want == MPI_ANY_TAG && tag >= 0);
}

static Message *take(int src, int tag)
{
    Message *prev = NULL;
    for (Message *m = head[src]; m; prev = m, m = m->next) {
        if (!matches(tag, m->header.tag))
            continue;
        if (prev)
            prev->next = m->next;
        else
            head[src] = m->next;
        if (tail[src] == m)
            tail[src] = prev;
        return m;
    }
    return NULL;
}

static int ready_source(int src)
{
    if (src != MPI_ANY_SOURCE)
        return src == g_rank ? -1 : src;
    struct pollfd fds[LIMIT];
    for (int i = 0; i < g_size; ++i) {
        fds[i].fd = i == g_rank ? -1 : p[i][g_rank][0];
        fds[i].events = POLLIN;
    }
    for (;;) {
        int active = 0;
        for (int i = 0; i < g_size; ++i)
            active += fds[i].fd >= 0;
        if (!active)
            return -1;
        if (poll(fds, (nfds_t)g_size, -1) < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        for (int i = 0; i < g_size; ++i) {
            if (fds[i].revents & POLLIN)
                return i;
            if (fds[i].revents)
                fds[i].fd = -1;
        }
    }
}

int MPI_Recv(void *buf, int count, MPI_Datatype type, int src, int tag,
             MPI_Comm comm, MPI_Status *status)
{
    (void)comm;
    if (src < MPI_ANY_SOURCE || src >= g_size || !valid_size(count, type))
        return MPI_ERR_OTHER;
    size_t cap = (size_t)count * (size_t)type;
    int from;
    Message *m = NULL;
    for (from = 0; from < g_size; ++from) {
        if (src == MPI_ANY_SOURCE || src == from)
            m = take(from, tag);
        if (m)
            break;
    }
    while (!m) {
        Frame h;
        from = ready_source(src);
        if (from < 0)
            return MPI_ERR_OTHER;
        recv_bytes(p[from][g_rank][0], &h, sizeof h);
        m = message(h);
        recv_bytes(p[from][g_rank][0], m->data, (size_t)h.len);
        if (!matches(tag, h.tag)) {
            enqueue(from, m);
            m = NULL;
        }
    }
    int rc = m->header.len > cap ? MPI_ERR_TRUNCATE : MPI_SUCCESS;
    size_t n = m->header.len > cap ? cap : (size_t)m->header.len;
    if (n)
        memcpy(buf, m->data, n);
    if (status)
        *status = (MPI_Status){from, m->header.tag, rc, (int)n};
    free(m);
    return rc;
}

int MPI_Get_count(const MPI_Status *status, MPI_Datatype type, int *count)
{
    if (!status || !count || type <= 0)
        return MPI_ERR_OTHER;
    *count = status->_count_bytes / type;
    return MPI_SUCCESS;
}

int MPI_Allreduce(const void *sendbuf, void *recvbuf, int count,
                  MPI_Datatype type, MPI_Op op, MPI_Comm comm)
{
    if (type != MPI_INT || count <= 0 || !sendbuf || !recvbuf)
        return MPI_ERR_OTHER;
    const int *s = (const int *)sendbuf;
    int *r = (int *)recvbuf;
    if (g_rank == 0) {
        memcpy(r, s, (size_t)count * sizeof(int));
        int *tmp = malloc((size_t)count * sizeof(int));
        if (!tmp)
            return MPI_ERR_OTHER;
        for (int i = 1; i < g_size; ++i) {
            if (MPI_Recv(tmp, count, MPI_INT, i, -779, comm, MPI_STATUS_IGNORE)) {
                free(tmp);
                return MPI_ERR_OTHER;
            }
            for (int k = 0; k < count; ++k) {
                if (op == MPI_MAX) {
                    if (tmp[k] > r[k]) r[k] = tmp[k];
                } else if (op == MPI_SUM) {
                    r[k] += tmp[k];
                }
            }
        }
        free(tmp);
    } else {
        if (MPI_Send(s, count, MPI_INT, 0, -779, comm))
            return MPI_ERR_OTHER;
    }
    return MPI_Bcast(r, count, MPI_INT, 0, comm);
}

int MPI_Bcast(void *buf, int count, MPI_Datatype type, int root, MPI_Comm comm)
{
    if (g_rank != root)
        return MPI_Recv(buf, count, type, root, BROADCAST, comm, MPI_STATUS_IGNORE);
    for (int i = 0; i < g_size; ++i)
        if (i != root && MPI_Send(buf, count, type, i, BROADCAST, comm))
            return MPI_ERR_OTHER;
    return MPI_SUCCESS;
}

int MPI_Barrier(MPI_Comm comm)
{
    char token = 0;
    if (g_rank) {
        if (MPI_Send(&token, 1, MPI_BYTE, 0, BARRIER, comm))
            return MPI_ERR_OTHER;
        return MPI_Recv(&token, 1, MPI_BYTE, 0, BARRIER, comm, MPI_STATUS_IGNORE);
    }
    for (int i = 1; i < g_size; ++i)
        if (MPI_Recv(&token, 1, MPI_BYTE, i, BARRIER, comm, MPI_STATUS_IGNORE))
            return MPI_ERR_OTHER;
    for (int i = 1; i < g_size; ++i)
        if (MPI_Send(&token, 1, MPI_BYTE, i, BARRIER, comm))
            return MPI_ERR_OTHER;
    return MPI_SUCCESS;
}

double MPI_Wtime(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t))
        _exit(1);
    return (double)t.tv_sec + (double)t.tv_nsec * 1e-9;
}

int MPI_Finalize(void)
{
    for (int i = 0; i < g_size; ++i) {
        if (i != g_rank) {
            close(p[i][g_rank][0]);
            close(p[g_rank][i][1]);
        }
        while (head[i]) {
            Message *m = head[i];
            head[i] = m->next;
            free(m);
        }
        tail[i] = NULL;
    }
    return MPI_SUCCESS;
}

int MPI_Abort(MPI_Comm comm, int code)
{
    (void)comm;
    _exit(code > 0 && code < 256 ? code : 1);
}
