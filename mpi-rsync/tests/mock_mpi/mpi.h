#ifndef MOCK_MPI_H
#define MOCK_MPI_H

#include <stdint.h>

typedef int MPI_Comm;
typedef int MPI_Datatype;
typedef int MPI_Op;
typedef struct {
    int MPI_SOURCE;
    int MPI_TAG;
    int MPI_ERROR;
    int _count_bytes;
} MPI_Status;

#define MPI_COMM_WORLD 0
#define MPI_SUCCESS 0
#define MPI_ERR_OTHER 1
#define MPI_ERR_TRUNCATE 2
#define MPI_ERR_COUNT 3
#define MPI_ANY_SOURCE (-1)
#define MPI_ANY_TAG (-1)
#define MPI_STATUS_IGNORE ((MPI_Status *)0)
#define MPI_MAX 1
#define MPI_SUM 2

/* The mock only needs the widths of contiguous primitive types. */
#define MPI_BYTE 1
#define MPI_CHAR 1
#define MPI_UNSIGNED_CHAR 1
#define MPI_INT ((int)sizeof(int))
#define MPI_UNSIGNED ((int)sizeof(unsigned))
#define MPI_UNSIGNED_LONG_LONG ((int)sizeof(unsigned long long))
#define MPI_UINT32_T ((int)sizeof(uint32_t))
#define MPI_UINT64_T ((int)sizeof(uint64_t))
#define MPI_DOUBLE ((int)sizeof(double))

int MPI_Init(int *, char ***);
int MPI_Comm_rank(MPI_Comm, int *);
int MPI_Comm_size(MPI_Comm, int *);
int MPI_Send(const void *, int, MPI_Datatype, int, int, MPI_Comm);
int MPI_Recv(void *, int, MPI_Datatype, int, int, MPI_Comm, MPI_Status *);
int MPI_Bcast(void *, int, MPI_Datatype, int, MPI_Comm);
int MPI_Barrier(MPI_Comm);
int MPI_Get_count(const MPI_Status *, MPI_Datatype, int *);
int MPI_Allreduce(const void *, void *, int, MPI_Datatype, MPI_Op, MPI_Comm);
double MPI_Wtime(void);
int MPI_Finalize(void);
int MPI_Abort(MPI_Comm, int);

#endif
