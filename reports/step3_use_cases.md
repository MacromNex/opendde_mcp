# Step 3: Use Cases Report

## Scan Information

- **Scan date**: 2026-12-01
- **Filter applied**: all-atom structure prediction and co-folding with `opendde pred`
  (protein, DNA, RNA, ligand, ion); distance-constraint conditioned prediction
  (site/pair, pocket); TFG antibody-antigen constraint-guided docking
  (contact/epitope) with constraint checking; de novo binder/CDR backbone design
  with masked positions using `opendde_v2_co`; MSA and template preprocessing with
  `opendde prep`/`msa`/`mt`; convert PDB/CIF to OpenDDE input JSON
- **Python version**: 3.12.16
- **Environment strategy**: single (`./env`)
- **Sources scanned**: `repo/OpenDDE/README.md`, `docs/design.md`, `docs/constraints.md`,
  `docs/tfg_constraint_guidance.md`, `docs/msa_template_pipeline.md`,
  `examples/cofold/README.md`, `examples/tfg/README.md`, `examples/tfg/check_constraints.py`,
  `runner/batch_inference.py --help` for each subcommand

All six use cases below were run end-to-end on this host's GPU (2x A100-40GB) with
reduced settings (`--step 25`, `--sample 1`) as a smoke test; production runs should
use the documented defaults (`--step 200`, `--sample 5`).

## Use Cases

### UC-001: All-atom co-folding structure prediction

- **Description**: Predicts an all-atom structure for a job mixing protein, DNA, RNA,
  ligand, and ion entities from an input JSON, via `opendde pred`.
- **Script path**: `examples/use_case_1_cofold_predict.py`
- **Complexity**: Simple
- **Priority**: High
- **Environment**: `./env`
- **Source**: `README.md#running-your-first-prediction`, `examples/cofold/README.md`
- **Parameters**: `--input`, `--output`, `--model_name {opendde_v1,opendde_v2}`,
  `--use_msa`, `--use_template`, `--use_rna_msa`, `--sample`, `--step`, `--cycle`

**Inputs**

| Name | Type | Description | Parameter |
|------|------|-------------|-----------|
| input | file | OpenDDE input JSON (list of jobs) | `--input` |

**Outputs**

| Name | Type | Description |
|------|------|-------------|
| predictions | dir | `<out>/<job>/seed_<seed>/predictions/*_sample_<n>.cif` plus confidence JSONs |

**Example usage**

```bash
export OPENDDE_ROOT_DIR=/home/xux/Desktop/AgentMCP/NucleicMCP/tool-mcps/opendde_mcp/opendde_data
python examples/use_case_1_cofold_predict.py \
  --input examples/data/cofold/protein_200.json --output output/cofold \
  --use_msa false --sample 1 --step 25
```

**Example data**: `examples/data/cofold/protein_200.json` (synthetic 200-residue protein,
no MSA needed), `examples/data/cofold/input.json` (693-residue protein, searches MSA
when `--use_msa true`)

**Verified**: yes — `synthetic_protein_200_sample_0.cif` produced in 53s (25 steps, 1 sample).

---

### UC-002: Distance-constraint conditioned prediction (site/pair, pocket)

- **Description**: Native `distance_constraint` conditioning inside `opendde_v2`'s
  trunk (constraint embedder, no extra CLI flag). Covers antibody-antigen epitope
  (`site`), residue-residue (`pair`), and protein-ligand pocket (`pair`) constraints.
- **Script path**: `examples/use_case_2_distance_constraint.py`
- **Complexity**: Medium
- **Priority**: High
- **Environment**: `./env`
- **Source**: `docs/constraints.md#1-constraint_embedder-distance_constraint-opendde_v2-only`

**Inputs**

| Name | Type | Description | Parameter |
|------|------|-------------|-----------|
| input | file | Input JSON with `distance_constraint.site`/`.pair` (precomputed MSAs bundled) | `--input` |

**Outputs**

| Name | Type | Description |
|------|------|-------------|
| predictions | dir | 5 jobs (7ST3 base/site/pair baselines, 5SAK base/ligand-pocket) |

**Example usage**

```bash
python examples/use_case_2_distance_constraint.py --sample 1 --step 25
```

**Example data**: `examples/data/constraint/example_constraint_msa.json` +
`examples/data/constraint/msa/{5sak,7st3}/...` (precomputed protein MSAs, no network needed)

**Verified**: yes — all 5 jobs completed (opendde_v2 only; `opendde_v1` raises an error
on `distance_constraint` by design).

---

### UC-003: TFG antibody-antigen constraint-guided docking (contact/epitope)

- **Description**: Training-Free Guidance (TFG) steers the diffusion sampler toward a
  known antibody-antigen interface at inference time (`--use_tfg_guidance true`),
  using either `constraint.contact` (residue pairs) or `constraint.epitope` (antigen
  pocket residues, no antibody side). Includes constraint satisfaction checking.
- **Script path**: `examples/use_case_3_tfg_antibody_antigen_docking.py`
- **Complexity**: Complex
- **Priority**: High
- **Environment**: `./env`
- **Source**: `docs/constraints.md#2-training-free-guidance-constraint-opendde_v2-and-opendde_v1`,
  `examples/tfg/README.md`, `examples/tfg/check_constraints.py`

**Inputs**

| Name | Type | Description | Parameter |
|------|------|-------------|-----------|
| input | file | Input JSON with `constraint.contact` or `constraint.epitope` | `--input` |

**Outputs**

| Name | Type | Description |
|------|------|-------------|
| predictions | dir | Guided structure prediction(s) |
| constraint check | stdout | Per-sample distance/reach report from `check_constraints.py` |

**Example usage**

```bash
python examples/use_case_3_tfg_antibody_antigen_docking.py \
  --input examples/data/tfg/1a14/1a14_contact.json --sample 1 --step 25 --check
```

**Example data**: `examples/data/tfg/1a14/1a14_contact.json` (Fv-antigen complex,
4 contact pairs) + `examples/data/tfg/1a14/msa/{H,L,N}/*.a3m` (precomputed MSAs) +
`examples/data/tfg/check_constraints.py` (checker, copied verbatim from the repo)

**Verified**: yes — `1a14_contact_sample_0.cif` produced in 75s; checker reported
"SATISFIED" with all 4 contact pairs within [3.5, 8.0] Å.

---

### UC-004: De novo binder/CDR backbone design with masked positions (`opendde_v2_co`)

- **Description**: Generates backbones at masked polymer positions (`X` for protein,
  `N`/`X` for RNA/DNA) directly through `opendde pred`, using the design-optimized
  `opendde_v2_co.pt` checkpoint. The bundled case keeps a VHH framework fixed,
  replaces CDR-H3 with `XXXXXXXXXX`, and conditions onto an antigen epitope via
  `distance_constraint.site`.
- **Script path**: `examples/use_case_4_binder_design.py`
- **Complexity**: Complex
- **Priority**: High
- **Environment**: `./env`
- **Source**: `docs/design.md#case-1-epitope-conditioned-vhh-cdr-h3-backbone-design-opendde_v2`

**Inputs**

| Name | Type | Description | Parameter |
|------|------|-------------|-----------|
| input | file | Input JSON with masked (`X`) CDR positions | `--input` |
| checkpoint | file | `opendde_v2_co.pt` | `--checkpoint` (defaults to `$OPENDDE_ROOT_DIR/checkpoint/opendde_v2_co.pt`) |

**Outputs**

| Name | Type | Description |
|------|------|-------------|
| predictions | dir | Designed backbone(s) (`UNK` at masked positions) |

**Example usage**

```bash
python examples/use_case_4_binder_design.py --sample 1 --step 25
```

**Example data**: `examples/data/design/7st3_vhh_h3_design.json` (antigen chain reuses
the UC-002 precomputed 7ST3 MSA; designed VHH chain has an empty MSA)

**Verified**: yes — `7st3_vhh_h3_design_sample_0.cif` produced in 53s.

**Downstream (not automated here)**: decode the masked positions from the output
`.cif` with an external inverse-folding model (SolubleMPNN/ProteinMPNN), then refold
the decoded sequence with UC-001 (`opendde_v2`, no mask) to rank candidates.

---

### UC-005: MSA and template preprocessing (`opendde prep`/`msa`/`mt`)

- **Description**: Searches for protein MSA (via the public ColabFold MMseqs2 API),
  template (via local HMMER against `pdb_seqres`), and RNA MSA (via local HMMER
  against NT-RNA/Rfam/RNAcentral, skipped here since the demo input has no RNA
  chain) features that an input JSON lacks, writing an updated JSON.
- **Script path**: `examples/use_case_5_msa_template_preprocessing.py`
- **Complexity**: Medium
- **Priority**: Medium
- **Environment**: `./env` (+ `hmmer`/`kalign2`/`zstd` conda packages on `PATH`)
- **Source**: `docs/msa_template_pipeline.md`, `examples/cofold/README.md#generate-the-msa-and-templates`

**Inputs**

| Name | Type | Description | Parameter |
|------|------|-------------|-----------|
| input | file | Input JSON lacking MSA/template paths | `--input` |
| mode | str | `msa` \| `mt` \| `prep` | `--mode` |

**Outputs**

| Name | Type | Description |
|------|------|-------------|
| updated JSON | file | `<out>/.opendde_preprocessed/<hash>/<name>-final-updated.json` with feature paths filled in |
| a3m files | dir | `<out>/<job_name>/msa/<n>/{pairing,non_pairing,hmmsearch}.a3m` |

**Example usage**

```bash
python examples/use_case_5_msa_template_preprocessing.py --mode prep
```

**Example data**: `examples/data/cofold/input.json` (693-residue protein, no RNA, so
`prep` behaves like `mt` and needs no RNA-MSA database download)

**Verified**: yes — MSA search against `api.colabfold.com` completed in 2s; template
search auto-downloaded `pdb_seqres_2022_09_28.fasta` (~220 MB) on first use and
completed `hmmbuild`/`hmmsearch` in ~10s.

**Not exercised**: RNA MSA search (needs ~90 GB of NT-RNA/Rfam/RNAcentral databases,
out of scope for this host — see `reports/step3_environment.md`). Pass an input with
an `rnaSequence` entry and `--mode prep` to trigger it once those databases are
downloaded (`scripts/download_opendde_data.sh` without `--skip-search-database`).

---

### UC-006: Convert PDB/CIF structures to OpenDDE input JSON

- **Description**: Parses a PDB or CIF file (or directory) into one OpenDDE inference
  input JSON per structure, via `opendde json`.
- **Script path**: `examples/use_case_6_structure_to_json.py`
- **Complexity**: Simple
- **Priority**: Medium
- **Environment**: `./env`
- **Source**: `examples/cofold/README.md#convert-a-structure-to-an-input-json`

**Inputs**

| Name | Type | Description | Parameter |
|------|------|-------------|-----------|
| input | file/dir | PDB or CIF file(s) | `--input` |
| altloc | str | `first` or an explicit altloc letter | `--altloc` |
| assembly_id | str | Optional assembly ID for structure extension | `--assembly_id` |

**Outputs**

| Name | Type | Description |
|------|------|-------------|
| json | file | `<out>/<structure_name>.json` |

**Example usage**

```bash
python examples/use_case_6_structure_to_json.py \
  --input examples/data/structures_cofold/7pzb.pdb --altloc first
```

**Example data**: `examples/data/structures_cofold/7pzb.pdb` (protein + DNA + ligand),
`examples/data/structures_cofold/2lwu.cif`

**Verified**: yes — `7pzb.json` produced in 5s.

---

## Summary

| Metric | Count |
|--------|-------|
| Total found (within filter) | 6 |
| Scripts created | 6 |
| High priority | 4 |
| Medium priority | 2 |
| Low priority | 0 |
| Demo data copied | ✅ |
| End-to-end GPU-verified | 6 / 6 |

## Demo Data Index

| Source | Destination | Description |
|--------|-------------|-------------|
| `repo/OpenDDE/examples/cofold/input.json` | `examples/data/cofold/input.json` | Single 693-residue protein, MSA searched when enabled |
| `repo/OpenDDE/examples/cofold/protein_200.json` | `examples/data/cofold/protein_200.json` | Synthetic 200-residue protein for fast `--use_msa false` runs |
| `repo/OpenDDE/examples/cofold/structures/7pzb.pdb` | `examples/data/structures_cofold/7pzb.pdb` | Protein + DNA + ligand structure for `opendde json` |
| `repo/OpenDDE/examples/cofold/structures/2lwu.cif` | `examples/data/structures_cofold/2lwu.cif` | CIF structure for `opendde json` (assembly extension) |
| `repo/OpenDDE/examples/constraint/example_constraint_msa.json` + `msa/` | `examples/data/constraint/` | 7ST3 (site/pair) and 5SAK (ligand pocket) constraint jobs with precomputed MSAs |
| `repo/OpenDDE/examples/tfg/1a14/*.json` + `msa/` | `examples/data/tfg/1a14/` | Fv-antigen complex with contact/pocket TFG constraints and precomputed MSAs |
| `repo/OpenDDE/examples/tfg/check_constraints.py` | `examples/data/tfg/check_constraints.py` | Constraint-satisfaction checker script |
| (new, derived from `docs/design.md` Case 1) | `examples/data/design/7st3_vhh_h3_design.json` + `empty.a3m` | VHH CDR-H3 masked-design job, antigen MSA reused from the 7ST3 constraint example |

Paths inside the copied JSON files were rewritten (`./examples/constraint/msa/...` ->
`./examples/data/constraint/msa/...`, etc.) so every script resolves its inputs relative
to the MCP root directory, as re-verified by rerunning each script after the rewrite.
