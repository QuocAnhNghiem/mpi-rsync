#define _POSIX_C_SOURCE 200809L

#include "net/mpi_io.h"
#include "app/protocol.h"

#include <limits.h>

/* MPI's count argument is an int, even when the caller's length is size_t. */
static int chunk_count(size_t remaining)
{
    size_t n = remaining;

    if (n > CHUNK_SIZE)
        n = CHUNK_SIZE;
    if (n > (size_t)INT_MAX)
        n = (size_t)INT_MAX;
    return (int)n;
}

void mpi_counter_reset(MpiTrafficCounter *c)
{
    if (c != NULL) {
        c->bytes_sent = 0;
        c->bytes_received = 0;
    }
}

int mpi_send_exact(const void *buf, size_t len, int dest, int tag,
                   MPI_Comm comm, MpiTrafficCounter *counter)
{
    const unsigned char *p = buf;

    while (len != 0) {
        int n = chunk_count(len);
        int rc = MPI_Send(p, n, MPI_BYTE, dest, tag, comm);

        if (rc != MPI_SUCCESS)
            return rc;
        if (counter != NULL)
            counter->bytes_sent += (uint64_t)n;
        p += n;
        len -= (size_t)n;
    }
    return MPI_SUCCESS;
}

int mpi_recv_exact(void *buf, size_t len, int src, int tag,
                   MPI_Comm comm, MpiTrafficCounter *counter)
{
    unsigned char *p = buf;

    while (len != 0) {
        MPI_Status status;
        int actual;
        int n = chunk_count(len);
        int rc = MPI_Recv(p, n, MPI_BYTE, src, tag, comm, &status);

        if (rc != MPI_SUCCESS)
            return rc;
        rc = MPI_Get_count(&status, MPI_BYTE, &actual);
        if (rc != MPI_SUCCESS)
            return rc;
        if (actual != n)
            return MPI_ERR_COUNT;

        /* A wildcard on the first chunk selects the peer for the whole buffer. */
        src = status.MPI_SOURCE;
        tag = status.MPI_TAG;
        if (counter != NULL)
            counter->bytes_received += (uint64_t)n;
        p += n;
        len -= (size_t)n;
    }
    return MPI_SUCCESS;
}

int mpi_send_u32(uint32_t val, int dest, int tag, MPI_Comm comm,
                 MpiTrafficCounter *counter)
{
    return mpi_send_exact(&val, sizeof val, dest, tag, comm, counter);
}

int mpi_recv_u32(uint32_t *val, int src, int tag, MPI_Comm comm,
                 MpiTrafficCounter *counter)
{
    return mpi_recv_exact(val, sizeof *val, src, tag, comm, counter);
}

int mpi_send_u64(uint64_t val, int dest, int tag, MPI_Comm comm,
                 MpiTrafficCounter *counter)
{
    return mpi_send_exact(&val, sizeof val, dest, tag, comm, counter);
}

int mpi_recv_u64(uint64_t *val, int src, int tag, MPI_Comm comm,
                 MpiTrafficCounter *counter)
{
    return mpi_recv_exact(val, sizeof *val, src, tag, comm, counter);
}

int mpi_bcast_bytes(void *buf, size_t len, int root, MPI_Comm comm,
                    MpiTrafficCounter *counter)
{
    unsigned char *p = buf;
    int rank;
    int rc = MPI_Comm_rank(comm, &rank);

    if (rc != MPI_SUCCESS)
        return rc;

    while (len != 0) {
        int n = chunk_count(len);

        rc = MPI_Bcast(p, n, MPI_BYTE, root, comm);
        if (rc != MPI_SUCCESS)
            return rc;
        if (counter != NULL) {
            if (rank == root)
                counter->bytes_sent += (uint64_t)n;
            else
                counter->bytes_received += (uint64_t)n;
        }
        p += n;
        len -= (size_t)n;
    }
    return MPI_SUCCESS;
}
