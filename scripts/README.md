# scripts/

One CLI script per OpenDDE use case, derived from the `examples/use_case_*.py`
demos but with the cwd-relative defaults replaced by absolute paths, the
hard-coded knobs exposed as options, and a JSON result block printed on stdout
(and written to `$OPENDDE_RESULT_PATH` when the job manager sets it).

These are what `src/server.py` invokes; nothing here imports OpenDDE's Python
internals, every script shells out to the `opendde` CLI resolved from
`<mcp_root>/env/bin/opendde`.

| Script | Use case | OpenDDE subcommand |
|--------|----------|--------------------|
| `use_case_1_cofold_predict.py` | All-atom prediction / co-folding (protein, DNA, RNA, ligand, ion) | `pred` |
| `use_case_2_distance_constraint.py` | Distance-constraint conditioned prediction (site / pair, ligand pocket) | `pred` |
| `use_case_3_tfg_antibody_antigen_docking.py` | TFG antibody-antigen constraint-guided docking, with constraint checking | `pred` |
| `use_case_4_binder_design.py` | De novo binder / CDR backbone design at masked positions (`opendde_v2_co`) | `pred` |
| `use_case_5_msa_template_preprocessing.py` | MSA / template / RNA-MSA preprocessing | `msa`, `mt`, `prep` |
| `use_case_6_structure_to_json.py` | PDB/CIF to OpenDDE input JSON | `json` |

## Running them

Always use this MCP's own interpreter, with the host's user site-packages
disabled:

```
cd <mcp_root>
PYTHONNOUSERSITE=1 env/bin/python scripts/use_case_6_structure_to_json.py \
    --input examples/data/structures_cofold/7pzb.pdb --out_dir output/uc6_json
```

`OPENDDE_ROOT_DIR` defaults to `<mcp_root>/opendde_data` (checkpoints and
`common/components.cif`); export it to point somewhere else.

## Conventions

- Every script takes explicit `--input` / `--out_dir`; nothing resolves against
  the process cwd.
- Multi-word options are accepted in both spellings, `--out_dir` and
  `--out-dir`, so the job manager's rendering and OpenDDE's own CLI spelling
  agree.
- `--config <file.json>` layers the matching `configs/use_case_N_config.json`
  (or any other JSON) over the script's `DEFAULT_CONFIG`; an explicit flag
  still wins.
- `--result_json <path>` (or `$OPENDDE_RESULT_PATH`) persists the result block
  `{status, output_dir, output_files, metadata}`. `metadata` carries the exact
  argv, the resolved `OPENDDE_ROOT_DIR`, `CUDA_VISIBLE_DEVICES` as inherited,
  the return code and the wall time — all read back from the command that ran,
  none of it inferred.
- `lib/common.py` holds the shared CLI invocation and config/result helpers;
  `lib/path_utils.py` holds the containment checks used by the job manager.

## Runtimes measured on this host (2x A100-PCIE-40GB)

- `use_case_6` on `7pzb.pdb`: 9.0 s measured at the CLI, 10.0 s through the MCP
  `structure_to_json` tool (job-manager overhead included). CPU only.
- `use_case_1` on `protein_200.json` (opendde_v2, sample 1, step 25, cycle 10,
  no MSA/template): 200 tokens, 1671 atoms; 34.4 s for the `opendde` subprocess
  including the 1.02 B-parameter checkpoint load, 35.0 s end-to-end through the
  MCP tool.
- `use_case_2` on `example_constraint_msa.json` (five jobs, sample 1, step 25,
  precomputed MSAs): 220.1 s, five structures.
- `use_case_3` and `use_case_4` were not timed here. Both run far longer than
  the cases above -- TFG adds a guidance gradient at every diffusion step with
  TF32 off, and design needs 5 samples at 200 steps -- so the server exposes
  them as submit-only tools.

OpenDDE logs that the sm80 `flashpairformer` CUDA kernel cannot be built on
this host ("Could not find an nvcc compiler matching PyTorch CUDA 13.0") and
falls back to a portable Triton member. Results are correct; throughput is
lower. This is expected, not a failure.
