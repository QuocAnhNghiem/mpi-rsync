FROM debian:bookworm-slim

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y \
    --no-install-recommends build-essential openmpi-bin libopenmpi-dev \
    openssh-client openssh-server python3 ca-certificates \
    && rm -rf /var/lib/apt/lists/* /etc/ssh/ssh_host_* \
    && mkdir -p /run/sshd

WORKDIR /opt/mpi-rsync
COPY . .
RUN make clean && make all test-unit && chmod +x tests/integration.sh tests/bench.sh

ENV OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1
CMD ["./bin/mpi_rsync", "--help"]
