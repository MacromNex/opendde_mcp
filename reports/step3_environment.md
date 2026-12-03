# Step 3: Environment Setup Report

## Python Version Detection

- **Detected requirement** (`pyproject.toml`): `requires-python = ">=3.12,<3.15"`
- **Strategy**: Single environment (requirement already `>=3.10`)

## Main MCP Environment

- **Location**: `./env`
- **Python version**: 3.12.16
- **Package manager**: `mamba` (available via `/home/xux/miniforge3/condabin/mamba`)
- **No legacy environment needed.**

## Hardware Detected

- 2x NVIDIA A100-PCIE-40GB, driver 580.173.02, CUDA 13.0
- Verified with `opendde doctor`: CUDA available, `cuequivariance`/`cuequivariance_torch` usable,
  `OpenDDE-Kernel` native GPU acceleration selected automatically (`sm80-startup` route).

## Commands Executed

```bash
# Package manager detection
which mamba   # -> /home/xux/miniforge3/condabin/mamba

# 1. Create environment
mamba create -p ./env python=3.12 -y

# 2. Install PyTorch matching pyproject's constraint (torch>=2.12.0,<2.16)
./env/bin/pip install "torch>=2.12.0,<2.16"

# 3. Install OpenDDE with the GPU extra (installs opendde-kernel + cuequivariance,
#    and re-pins torch to 2.12.1+cu130 to match opendde-kernel's build)
cd repo/OpenDDE
../../env/bin/pip install -e ".[gpu]"

# 4. MCP-layer dependencies
./env/bin/pip install loguru
./env/bin/pip install --force-reinstall --no-cache-dir fastmcp

# 5. Fix a transitive PyYAML version bump introduced by fastmcp's resolver
#    (opendde pins PyYAML==6.0.3 exactly; fastmcp's deps pulled 6.0.4)
./env/bin/pip install "PyYAML==6.0.3"

# 6. Bioinformatics tools for MSA/template/RNA-MSA preprocessing (not on PyPI)
mamba install -p ./env -c bioconda -c conda-forge hmmer kalign2 zstd -y
```

## Dependencies Installed

### Main environment (`./env`)

Core `opendde` dependencies (from `pyproject.toml`, installed via `pip install -e ".[gpu]"`):

- torch==2.12.1+cu130 (pip wheel bundles CUDA 13.0 runtime; GPU extra re-pinned it down from 2.15.0+cu132)
- opendde-kernel==1.0.0 (GPU extra — Linux x86_64 only)
- cuequivariance==0.13.0, cuequivariance-torch, cuequivariance-ops-torch
- click==8.5.1
- scipy==1.18.1
- ml_collections==1.1.0
- tqdm==4.70.1
- pandas==3.1.0
- PyYAML==6.0.3
- rdkit==2025.9.6
- biopython==1.88
- biotite==1.6.0
- scikit-learn==1.9.1
- pydantic==2.14.4
- optree==0.20.0
- numpy==2.5.4
- networkx==3.7
- requests==2.34.2
- zstandard==0.25.0

MCP-layer additions:

- loguru==0.8.0
- fastmcp==4.2.6

Conda-installed system tools (not Python packages, used by `opendde msa`/`mt`/`prep`):

- hmmer==3.4 (`hmmbuild`, `hmmsearch`, `nhmmer`, `hmmalign`)
- kalign2==2.04 (`kalign`, used during `--use_template true` prediction)
- zstd==1.5.7 CLI (search-database decompression; the `zstandard` Python package covers
  the same role for Python-side downloads)

## Activation Commands

```bash
mamba activate ./env
# or, without activating:
./env/bin/opendde doctor
```

## Runtime Data

OpenDDE reads checkpoints/CCD metadata from `$OPENDDE_ROOT_DIR` (default `~/.cache/opendde`).
Downloaded with `repo/OpenDDE/scripts/download_opendde_data.sh`:

```bash
export OPENDDE_ROOT_DIR=/home/xux/Desktop/AgentMCP/NucleicMCP/tool-mcps/opendde_mcp/opendde_data
export OPENDDE_PYTHON=/home/xux/Desktop/AgentMCP/NucleicMCP/tool-mcps/opendde_mcp/env/bin/python
cd repo/OpenDDE
bash scripts/download_opendde_data.sh --root "$OPENDDE_ROOT_DIR" --skip-search-database --checkpoint opendde_v2.pt
bash scripts/download_opendde_data.sh --root "$OPENDDE_ROOT_DIR" --skip-common --skip-search-database --checkpoint opendde_v2_co.pt
```

Downloaded (~4.7 GB total under `opendde_data/`):

- `common/components.cif` (468 MB), `components.cif.rdkit_mol.pkl` (135 MB),
  `release_date_cache.json` (12 MB), `obsolete_to_successor.json` (87 KB)
- `checkpoint/opendde_v2.pt` (1949 MB, SHA-256 verified)
- `checkpoint/opendde_v2_co.pt` (1949 MB, SHA-256 verified)

**Not downloaded** — the `search_database/` RNA-MSA databases (`nt_rna_...fasta` ~75 GB,
`rnacentral_...fasta` ~13 GB, `rfam_...fasta` ~220 MB): too large for this host's available
disk/time budget and not required for any of the verified use cases below (protein-only
inputs were used for the `prep` preprocessing demo, so RNA MSA search is skipped).
`search_database/pdb_seqres_2022_09_28.fasta` (~220 MB, used by template search) is
auto-downloaded on first `opendde mt`/`prep` call that needs it — already verified working.

## Verification Status

- [x] Main environment (`./env`) functional
- [x] Core imports working (`opendde`, `torch`, `fastmcp`, `loguru`)
- [x] `opendde doctor` reports CUDA + OpenDDE-Kernel + cuEquivariance all usable
- [x] GPU inference end-to-end verified (`opendde pred`, see `reports/step3_use_cases.md`)
- [x] No legacy environment needed (Python requirement already >=3.10)
- [ ] Full RNA-MSA search databases not installed (see above; not required by any
      bundled/demo use case)

## Notes

- `pip install -e ".[gpu]"` initially installed `torch==2.15.0+cu132` (latest compatible
  with the `>=2.12.0,<2.16` constraint) when installing bare `torch` first, then
  `opendde-kernel`'s own resolver re-pinned it to `torch==2.12.1+cu130` to match its
  prebuilt CUDA 13.0 kernels — this is expected and is the version `opendde doctor`
  reports as validated.
- `OPENDDE_ROOT_DIR` and `PATH` (for `hmmbuild`/`hmmsearch`/etc.) must both be set before
  running any example script; see `README.md` for the exact commands.
