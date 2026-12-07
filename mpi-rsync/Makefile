CC = gcc
MPICC ?= mpicc
CFLAGS = -std=c99 -O2 -Wall -Wextra -Werror
CPPFLAGS += -D_POSIX_C_SOURCE=200809L -D_DEFAULT_SOURCE -Iinclude

CORE = src/checksum.c src/delta.c src/fs_utils.c
APP = $(wildcard src/*.c)
HEADERS = $(wildcard include/*.h)
MOCK = tests/mock_mpi
LOCAL = bin/mpi_rsync_local
MPI = bin/mpi_rsync
UNIT = bin/test_unit
RUN = tests/run_integration.sh

.PHONY: all test-unit test-local test-mpi clean
all: $(MPI)

bin:
	mkdir -p $@

$(MPI): $(APP) $(HEADERS) | bin
	$(MPICC) $(CPPFLAGS) $(CFLAGS) $(APP) $(LDFLAGS) $(LDLIBS) -o $@

$(UNIT): tests/test_unit.c $(CORE) $(HEADERS) | bin
	$(CC) $(CPPFLAGS) $(CFLAGS) tests/test_unit.c $(CORE) $(LDFLAGS) $(LDLIBS) -o $@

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

clean:
	$(RM) $(MPI) $(LOCAL) $(UNIT)
