# OpenDDE MCP

Tooling environment for [OpenDDE](https://github.com/aurekaresearch/OpenDDE), an
open-source, all-atom biomolecular foundation model for structure prediction,
constraint-conditioned co-folding, and *de novo* binder/CDR backbone design.

## Quick Start

### Prerequisites

- Mamba or Conda (mamba used below — faster)
- Python 3.12 (OpenDDE supports 3.12-3.14; 3.12 was used here)
- An NVIDIA GPU for practical inference speed (verified on 2x A100-PCIE-40GB,
  driver 580.173.02, CUDA 13.0); CPU/MPS also work but are much slower

### Installation

The following commands were tested and verified to work on this host:

```bash
# From the MCP root directory (this directory)

# Step 1: Create the conda environment
mamba create -p ./env python=3.12 -y

# Step 2: Install PyTorch matching OpenDDE's pyproject constraint (torch>=2.12.0,<2.16)
./env/bin/pip install "torch>=2.12.0,<2.16"

# Step 3: Install OpenDDE with the GPU extra (Linux x86_64 only; installs
# opendde-kernel + cuequivariance and re-pins torch to the exact CUDA 13.0 build
# those kernels were compiled against)
cd repo/OpenDDE
../../env/bin/pip install -e ".[gpu]"
cd ../..

# CPU-only alternative instead of step 3's GPU extra:
#   ./env/bin/pip install -e ./repo/OpenDDE

# Step 4: MCP-layer dependencies
./env/bin/pip install loguru
./env/bin/pip install --force-reinstall --no-cache-dir fastmcp

# Step 5: Fix a transitive PyYAML bump pulled in by fastmcp's resolver
# (opendde pins PyYAML==6.0.3 exactly)
./env/bin/pip install "PyYAML==6.0.3"

# Step 6: Bioinformatics tools used by `opendde msa`/`mt`/`prep` (not on PyPI)
mamba install -p ./env -c bioconda -c conda-forge hmmer kalign2 zstd -y
```

Verify with:

```bash
./env/bin/opendde doctor
```

This should report `torch.cuda.is_available: True`, `cuequivariance: usable`, and
`Selected inference device for auto mode: cuda:0` on a CUDA host.

### Runtime Data

OpenDDE reads checkpoints and CCD metadata from `$OPENDDE_ROOT_DIR` (defaults to
`~/.cache/opendde`). Download the common files and the two checkpoints used by the
examples below (skips the ~90 GB RNA-MSA search databases, not needed unless you run
`opendde prep`/`mt` on RNA inputs or want local template search beyond the small
auto-downloaded `pdb_seqres` file):

```bash
export OPENDDE_ROOT_DIR="$PWD/opendde_data"
export OPENDDE_PYTHON="$PWD/env/bin/python"
cd repo/OpenDDE
bash scripts/download_opendde_data.sh --root "$OPENDDE_ROOT_DIR" --skip-search-database --checkpoint opendde_v2.pt
bash scripts/download_opendde_data.sh --root "$OPENDDE_ROOT_DIR" --skip-common --skip-search-database --checkpoint opendde_v2_co.pt
cd ../..
```

This downloads ~4.7 GB total (`common/` metadata + both checkpoints, SHA-256 verified).

### Running the examples

Every example script needs `OPENDDE_ROOT_DIR` set, and the MSA/template preprocessing
script additionally needs `hmmbuild`/`hmmsearch`/etc. on `PATH`:

```bash
export OPENDDE_ROOT_DIR="$PWD/opendde_data"
export PATH="$PWD/env/bin:$PATH"
```

Then, from this directory:

```bash
./env/bin/python examples/use_case_1_cofold_predict.py \
  --input examples/data/cofold/protein_200.json --use_msa false --sample 1 --step 25
```

## Verified Use Cases

All six scripts were run end-to-end on this host's GPU (reduced `--step`/`--sample`
for the smoke test; use the documented defaults, `--step 200 --sample 5`, for
production runs). Details, inputs/outputs, and sources in
[`reports/step3_use_cases.md`](reports/step3_use_cases.md).

| Script | Description | Example Command |
|--------|-------------|-----------------|
| `examples/use_case_1_cofold_predict.py` | All-atom structure prediction / co-folding (protein, DNA, RNA, ligand, ion) | `python examples/use_case_1_cofold_predict.py --input examples/data/cofold/protein_200.json --use_msa false --sample 1 --step 25` |
| `examples/use_case_2_distance_constraint.py` | Distance-constraint conditioned prediction (site/pair, ligand pocket) | `python examples/use_case_2_distance_constraint.py --sample 1 --step 25` |
| `examples/use_case_3_tfg_antibody_antigen_docking.py` | TFG antibody-antigen constraint-guided docking (contact/epitope) + constraint checking | `python examples/use_case_3_tfg_antibody_antigen_docking.py --sample 1 --step 25 --check` |
| `examples/use_case_4_binder_design.py` | De novo binder/CDR backbone design with masked positions (`opendde_v2_co`) | `python examples/use_case_4_binder_design.py --sample 1 --step 25` |
| `examples/use_case_5_msa_template_preprocessing.py` | MSA/template/RNA-MSA preprocessing (`opendde prep`/`msa`/`mt`) | `python examples/use_case_5_msa_template_preprocessing.py --mode prep` |
| `examples/use_case_6_structure_to_json.py` | Convert PDB/CIF structures to OpenDDE input JSON | `python examples/use_case_6_structure_to_json.py --input examples/data/structures_cofold/7pzb.pdb` |

## Installed Packages

Key packages installed in `./env` (see [`reports/step3_environment.md`](reports/step3_environment.md) for the full list):

- torch==2.12.1+cu130 (GPU, bundled CUDA 13.0 runtime)
- opendde==2.0.0, opendde-kernel==1.0.0, cuequivariance==0.13.0
- rdkit==2025.9.6, biopython==1.88, biotite==1.6.0, scikit-learn==1.9.1
- loguru==0.8.0, fastmcp==4.2.6, click==8.5.1, PyYAML==6.0.3

Conda-installed system tools:

- hmmer==3.4 (`hmmbuild`, `hmmsearch`, `nhmmer`, `hmmalign`)
- kalign2==2.04, zstd==1.5.7

## Directory Structure

```
./
├── README.md                     # This file
├── env/                          # Main conda environment (Python 3.12)
├── opendde_data/                 # OPENDDE_ROOT_DIR: common/ + checkpoint/ (not search_database/)
├── src/                          # MCP server source code (later steps)
├── examples/
│   ├── use_case_1_cofold_predict.py
│   ├── use_case_2_distance_constraint.py
│   ├── use_case_3_tfg_antibody_antigen_docking.py
│   ├── use_case_4_binder_design.py
│   ├── use_case_5_msa_template_preprocessing.py
│   ├── use_case_6_structure_to_json.py
│   └── data/                     # Demo inputs (JSON jobs, precomputed MSAs, PDB/CIF)
├── reports/
│   ├── step3_environment.md
│   └── step3_use_cases.md
└── repo/OpenDDE/                 # Upstream OpenDDE repository (git clone)
```

## Troubleshooting

- **`FileNotFoundError: .../common/components.cif`**: `OPENDDE_ROOT_DIR` is unset or
  points somewhere without the downloaded runtime data; export it before running
  any `opendde` command.
- **`Could not find 'hmmsearch' as an executable path or on PATH`**: add `./env/bin`
  to `PATH`, or pass `--hmmsearch_binary_path`/`--hmmbuild_binary_path` explicitly
  (`opendde mt`/`prep` need this; `opendde msa` does not).
- **`pip's dependency resolver ... PyYAML` conflict**: harmless in isolation, but if
  it recurs after reinstalling `fastmcp`, re-run `pip install "PyYAML==6.0.3"`.
- **First `opendde mt`/`prep` call is slow**: it auto-downloads the ~220 MB
  `pdb_seqres_2022_09_28.fasta` template database to
  `$OPENDDE_ROOT_DIR/search_database/` on first use; subsequent calls reuse it.
- **RNA MSA search (`opendde prep` on an RNA input) hangs or fails**: it needs the
  NT-RNA/Rfam/RNAcentral databases (~90 GB combined), not downloaded on this host;
  run `scripts/download_opendde_data.sh` without `--skip-search-database` first.

## Notes

- Single environment strategy: OpenDDE requires Python `>=3.12,<3.15`, already above
  the `>=3.10` threshold, so no legacy build environment was needed.
- Protein MSA search uses the public ColabFold MMseqs2 API (`api.colabfold.com`) by
  default — no local sequence database required for that step; only template and
  RNA-MSA search use local HMMER + databases.
