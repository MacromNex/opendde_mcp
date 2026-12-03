# OpenDDE MCP

**All-atom co-folding, constraint-conditioned prediction, and backbone design via Docker**

An MCP (Model Context Protocol) server wrapping [OpenDDE](https://github.com/aurekaresearch/OpenDDE) v2, a 1B-parameter all-atom biomolecular foundation model. Both v2 checkpoints (`opendde_v2.pt` for co-folding, `opendde_v2_co.pt` for design) and the reference data are baked into the image:
- All-atom structure prediction and co-folding (protein, DNA, RNA, ligand, ion)
- Distance-constraint conditioned prediction (site/pair bounds, ligand pockets)
- Training-Free Guidance (TFG) constraint-guided docking, with constraint checking
- Backbone design at masked polymer positions
- MSA, template and RNA-MSA preprocessing (`opendde msa`/`mt`/`prep`)
- PDB/CIF to OpenDDE input JSON conversion
- Background job versions of every use case, plus job tracking

## Quick Start with Docker

### Approach 1: Pull Pre-built Image from GitHub
```bash
docker pull ghcr.io/macromnex/opendde_mcp:latest
claude mcp add opendde -- docker run -i --rm --user `id -u`:`id -g` --gpus all --ipc=host -v `pwd`:`pwd` ghcr.io/macromnex/opendde_mcp:latest
```

### Approach 2: Build Docker Image Locally
```bash
git clone https://github.com/MacromNex/opendde_mcp.git
cd opendde_mcp
docker build -t opendde_mcp:latest .
claude mcp add opendde -- docker run -i --rm --user `id -u`:`id -g` --gpus all --ipc=host -v `pwd`:`pwd` opendde_mcp:latest
```

**Note:** Run from your project directory; `` `pwd` `` is mounted so the server can read your inputs and write outputs.
Use absolute paths under that directory for input and output files.
The image (~28 GB) includes both OpenDDE v2 checkpoints, the CCD reference data and the PDB seqres template database. The container sets `OPENDDE_ALLOWED_ROOTS=/` so tools accept paths in your mounted directory. Protein MSA search calls the public ColabFold MMseqs2 API, so the container needs outbound network access when `use_msa` is true.

**Requirements:**
- Docker with GPU support (`nvidia-docker` or Docker with NVIDIA runtime); the PyTorch build targets CUDA 13
- Claude Code installed

**About the Docker Flags:**
- `-i` — Interactive mode for Claude Code
- `--rm` — Automatically remove container after exit
- `` --user `id -u`:`id -g` `` — Runs the container as your current user, so output files are owned by you (not root)
- `--gpus all` — Grants access to all available GPUs
- `--ipc=host` — Uses host IPC namespace for better performance
- `-v` — Mounts your project directory so the container can access your data

---

## Verify Installation

After adding the MCP server, you can verify it's working:

```bash
# List registered MCP servers
claude mcp list

# You should see 'opendde' in the output
```

In Claude Code, you can now use all 15 OpenDDE tools:
- `predict_cofold_structure` — Predict an all-atom structure, co-folding protein, DNA, RNA, ligand and ion entities
- `predict_with_distance_constraint` — Predict a structure conditioned on distance constraints (site, pair, ligand pocket)
- `preprocess_msa_and_templates` — Search MSAs, templates and RNA MSAs, writing an updated input JSON
- `structure_to_json` — Convert PDB/CIF structures into OpenDDE inference input JSONs
- `submit_cofold_prediction` — Submit an all-atom co-folding prediction as a background job
- `submit_distance_constraint_prediction` — Submit a distance-constraint conditioned prediction as a background job
- `submit_tfg_antibody_antigen_docking` — Submit Training-Free Guidance constraint-guided docking as a background job
- `submit_binder_design` — Submit backbone design at masked positions as a background job
- `submit_msa_template_preprocessing` — Submit MSA / template / RNA-MSA preprocessing as a background job
- `submit_structure_to_json` — Submit PDB/CIF to OpenDDE input JSON conversion as a background job
- `get_job_status` — Get the status of a submitted job
- `get_job_result` — Get the result of a finished job
- `get_job_log` — Get the tail of a job's log
- `cancel_job` — Request cancellation of a running job
- `list_jobs` — List submitted jobs, most recent first

---

## Next Steps

- **Detailed documentation**: See [detail.md](detail.md) for comprehensive guides on:
  - Local setup with conda (alternative to Docker)
  - Runtime data and checkpoint download
  - Verified use cases and directory structure
  - Known installation issues

---

## Usage Examples

Once registered, you can use the OpenDDE tools directly in Claude Code:

### Example 1: Co-folding a complex

```
Run submit_cofold_prediction on /path/to/complex.json with out_dir /path/to/results/cofold/, use_msa true and step 25. Track the job until it completes and report pLDDT, pTM and ipTM.
```

### Example 2: Constraint-conditioned prediction

```
Use predict_with_distance_constraint on /path/to/constrained.json, which carries a distance_constraint block, with out_dir /path/to/results/constraint/. Compare the confidence scores against an unconstrained run of the same complex.
```

### Example 3: From a deposited structure to a prediction

```
Convert /path/to/7pzb.pdb to an OpenDDE input JSON with structure_to_json, run preprocess_msa_and_templates on it with mode mt, then submit a co-folding prediction from the prepared input.
```

---

## Troubleshooting

**Docker not found?**
```bash
docker --version  # Install Docker if missing
```

**GPU not accessible?**
- Ensure NVIDIA Docker runtime is installed
- Check with `docker run --gpus all ubuntu nvidia-smi`

**Claude Code not found?**
```bash
# Install Claude Code
npm install -g @anthropic-ai/claude-code
```

**Low confidence scores on a quick run?**
- The defaults `use_msa false` and a low `step` are fast but much less accurate. For production runs set `use_msa true`, and use `step 200` for difficult targets.

**RNA-MSA preprocessing fails?**
- The RNA search databases (nt_rna, Rfam, RNAcentral; ~90 GB) are not baked into the image. For `mode prep` with an RNA chain, mount them and pass the `ntrna_database_path`, `rfam_database_path` and `rna_central_database_path` arguments. Protein MSA and template search (`mode msa`/`mt`) work without them.

---

## License

- Code, tooling and `opendde_v1` weights: [Apache-2.0](https://github.com/aurekaresearch/OpenDDE/blob/main/LICENSE)
- `opendde_v2` weights (baked into this image): [OpenDDE-v2 Community License](https://github.com/aurekaresearch/OpenDDE/blob/main/LICENSE-OpenDDE-v2.md). Free for research, internal R&D and drug discovery; **offering it as a hosted or public inference service requires a prior written agreement with Aureka**, and attribution/onward-transfer obligations apply to molecules it materially contributed to. Review the licence before publishing this image or exposing it as a service.
