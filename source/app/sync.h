#ifndef MPI_RSYNC_SYNC_ENGINE_H
#define MPI_RSYNC_SYNC_ENGINE_H

#include <mpi.h>
#include "app/protocol.h"

/* Rank 0: coordinate synchronization to all receiver ranks (1 .. size-1) */
int sync_run_sender(const char *src_path, const SyncConfig *cfg,
                    int world_size, MPI_Comm comm);

/* Rank 1 .. size-1: synchronize local dst_path with Rank 0 */
int sync_run_receiver(const char *dst_path, const SyncConfig *cfg,
                      int rank, MPI_Comm comm);

#endif /* MPI_RSYNC_SYNC_ENGINE_H */
