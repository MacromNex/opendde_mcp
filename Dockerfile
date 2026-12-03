# syntax=docker/dockerfile:1
FROM condaforge/miniforge3:24.11.3-2

SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ENV DEBIAN_FRONTEND=noninteractive

# - gcc + libc6-dev: required at runtime by Triton's lightweight CUDA stub
#   compiler (opendde-kernel falls back to a Triton member on this platform)
# - libgl1, libglib2.0-0, libxrender1: RDKit runtime shared libs
# - ca-certificates, curl, git: cloning the pinned upstream commit and
#   downloading checkpoints/databases at build time
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl git gcc libc6-dev \
        libgl1 libglib2.0-0 libxrender1 \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# --- Conda environment (MCP_ROOT/env, matching the code's expectations) ---
RUN mamba create -y -p /app/env python=3.12 && mamba clean -afy

# PyTorch matching OpenDDE's pyproject constraint; opendde-kernel's installer
# (next step) re-pins this to the exact CUDA 13.0 build its prebuilt kernels
# were compiled against.
RUN /app/env/bin/pip install --no-cache-dir "torch>=2.12.0,<2.16"

# --- Upstream OpenDDE, pinned to the commit verified in repo/OpenDDE ---
ARG OPENDDE_COMMIT=c6e3cdb41795fed8948e68999991c8779a642131
RUN bash -c 'n=0; until git clone https://github.com/aurekaresearch/OpenDDE.git /app/repo/OpenDDE; do \
        n=$((n+1)); [ "$n" -ge 3 ] && exit 1; sleep 5; done' \
    && git -C /app/repo/OpenDDE checkout "${OPENDDE_COMMIT}" \
    && rm -rf /app/repo/OpenDDE/.git

RUN /app/env/bin/pip install --no-cache-dir -e "/app/repo/OpenDDE[gpu]"

# MCP-layer dependencies, pinned to the combination verified against this
# codebase (fastmcp>=2 needs a matching mcp<3; this pair already satisfies
# that and avoids re-resolving a different fastmcp/mcp pair at build time).
RUN /app/env/bin/pip install --no-cache-dir "loguru==0.8.0" \
    && /app/env/bin/pip install --no-cache-dir --force-reinstall "fastmcp==4.2.6" \
    && /app/env/bin/pip install --no-cache-dir "PyYAML==6.0.3"

# Bioinformatics tools used by `opendde msa`/`mt`/`prep` (not on PyPI)
RUN mamba install -y -p /app/env -c bioconda -c conda-forge hmmer kalign2 zstd \
    && mamba clean -afy

RUN /app/env/bin/opendde --version \
    && /app/env/bin/python -c "import torch, opendde, opendde_kernel, fastmcp; \
print('torch', torch.__version__, 'opendde', opendde.__version__)"

# --- Bake model weights and CCD metadata at the paths the code expects ---
# ($MCP_ROOT/opendde_data, OpenDDE's default $OPENDDE_ROOT_DIR). Verified by
# SHA-256 against the package's own model manifest. ~4.7 GB total, well under
# the no-bake threshold, and no license/login is required.
RUN bash -c '\
    retry() { local n=0; until "$@"; do n=$((n+1)); [ "$n" -ge 3 ] && return 1; sleep 10; done; }; \
    retry env OPENDDE_PYTHON=/app/env/bin/python bash /app/repo/OpenDDE/scripts/download_opendde_data.sh \
        --root /app/opendde_data --skip-search-database --checkpoint opendde_v2.pt \
    && retry env OPENDDE_PYTHON=/app/env/bin/python bash /app/repo/OpenDDE/scripts/download_opendde_data.sh \
        --root /app/opendde_data --skip-common --skip-search-database --checkpoint opendde_v2_co.pt \
    && mkdir -p /app/opendde_data/search_database \
    && retry curl -L --fail --retry 3 --connect-timeout 30 -o /tmp/pdb_seqres.fasta.zst \
        https://storage.googleapis.com/alphafold-databases/v3.0/pdb_seqres_2022_09_28.fasta.zst \
    && /app/env/bin/zstd -d -f -o /app/opendde_data/search_database/pdb_seqres_2022_09_28.fasta /tmp/pdb_seqres.fasta.zst \
    && rm -f /tmp/pdb_seqres.fasta.zst \
    && chmod -R a+rX /app/opendde_data'

# --- MCP server source ---
COPY --chmod=a+rX src/ ./src/
COPY --chmod=a+rX scripts/ ./scripts/
COPY --chmod=a+rX configs/ ./configs/
COPY --chmod=a+rX examples/ ./examples/

# Non-root `--user` support: durable job state, prediction outputs, and
# interpreter caches all need a writable, world-writable directory.
RUN mkdir -p /app/jobs /app/results /app/tmp /app/output \
    && chmod a+rwx /app/jobs /app/results /app/tmp /app/output
ENV HOME=/tmp PYTHONUNBUFFERED=1 MPLCONFIGDIR=/tmp/matplotlib NUMBA_CACHE_DIR=/tmp/numba_cache \
    TORCHINDUCTOR_CACHE_DIR=/tmp/torch_cache PATH=/app/env/bin:$PATH \
    OPENDDE_ROOT_DIR=/app/opendde_data

# `claude mcp add ... -v $PWD:$PWD` bind-mounts the caller's project directory
# at its own host path, distinct from /app; widen the MCP's file-access
# containment (normally just /app, the install directory) to match, since
# Docker's bind mount is already the real access boundary here.
ENV OPENDDE_ALLOWED_ROOTS=/

ENTRYPOINT []
CMD ["/app/env/bin/python", "src/server.py"]
