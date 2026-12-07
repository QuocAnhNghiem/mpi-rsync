CC = gcc
MPICC ?= mpicc
CFLAGS = -std=c99 -O2 -Wall -Wextra -Werror
CPPFLAGS += -D_POSIX_C_SOURCE=200809L -D_DEFAULT_SOURCE -I.

CORE = algo/hash.c algo/delta.c fs/files.c
APP  = app/main.c app/sync.c net/mpi_io.c $(CORE)
HEADERS = app/protocol.h app/sync.h algo/hash.h algo/delta.h net/mpi_io.h fs/files.h

MOCK  = tests/mock_mpi
LOCAL = bin/mpi_rsync_local
MPI   = bin/mpi_rsync
UNIT  = bin/test_unit
RUN   = tests/integration.sh
BENCH = tests/bench.sh

.PHONY: all test-unit test-local test-mpi bench clean
all: $(MPI)

bin:
	mkdir -p $@

$(MPI): $(APP) $(HEADERS) | bin
	$(MPICC) $(CPPFLAGS) $(CFLAGS) $(APP) $(LDFLAGS) $(LDLIBS) -o $@

$(UNIT): tests/unit.c $(CORE) $(HEADERS) | bin
	$(CC) $(CPPFLAGS) $(CFLAGS) tests/unit.c $(CORE) $(LDFLAGS) $(LDLIBS) -o $@

$(LOCAL): $(APP) $(HEADERS) $(MOCK)/mpi.h $(MOCK)/mock_mpi.c | bin
	$(CC) -I$(MOCK) $(CPPFLAGS) $(CFLAGS) $(APP) $(MOCK)/mock_mpi.c $(LDFLAGS) $(LDLIBS) -o $@

test-unit: $(UNIT)
	./$(UNIT)

test-local: test-unit $(LOCAL)
	chmod +x $(RUN)
	./$(RUN) ./$(LOCAL) local

test-mpi: test-unit $(MPI)
	chmod +x $(RUN)
	./$(RUN) ./$(MPI) mpi

bench: $(MPI)
	chmod +x $(BENCH)
	./$(BENCH) ./$(MPI) mpi 5

clean:
	$(RM) $(MPI) $(LOCAL) $(UNIT)
