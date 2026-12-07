#ifndef MPI_RSYNC_MPI_TRANSPORT_H
#define MPI_RSYNC_MPI_TRANSPORT_H

#include <stddef.h>
#include <stdint.h>
#include <mpi.h>

typedef struct {
    uint64_t bytes_sent;
    uint64_t bytes_received;
} MpiTrafficCounter;

void mpi_counter_reset(MpiTrafficCounter *c);

int  mpi_send_exact(const void *buf, size_t len, int dest, int tag,
                    MPI_Comm comm, MpiTrafficCounter *counter);
int  mpi_recv_exact(void *buf, size_t len, int src, int tag,
                    MPI_Comm comm, MpiTrafficCounter *counter);

int  mpi_send_u32(uint32_t val, int dest, int tag, MPI_Comm comm, MpiTrafficCounter *counter);
int  mpi_recv_u32(uint32_t *val, int src, int tag, MPI_Comm comm, MpiTrafficCounter *counter);

int  mpi_send_u64(uint64_t val, int dest, int tag, MPI_Comm comm, MpiTrafficCounter *counter);
int  mpi_recv_u64(uint64_t *val, int src, int tag, MPI_Comm comm, MpiTrafficCounter *counter);

int  mpi_bcast_bytes(void *buf, size_t len, int root, MPI_Comm comm, MpiTrafficCounter *counter);

#endif /* MPI_RSYNC_MPI_TRANSPORT_H */
