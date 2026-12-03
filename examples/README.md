# Examples

Six standalone use-case scripts, each runnable as `python examples/<script>.py [args]`
from the MCP root directory with `OPENDDE_ROOT_DIR` exported (see the root
[`README.md`](../README.md)). Details, verified outputs, and sources are in
[`reports/step3_use_cases.md`](../reports/step3_use_cases.md).

| Script | Use case |
|--------|----------|
| `use_case_1_cofold_predict.py` | All-atom structure prediction / co-folding (protein, DNA, RNA, ligand, ion) |
| `use_case_2_distance_constraint.py` | Distance-constraint conditioned prediction (site/pair, ligand pocket) |
| `use_case_3_tfg_antibody_antigen_docking.py` | TFG antibody-antigen constraint-guided docking (contact/epitope), with constraint checking |
| `use_case_4_binder_design.py` | De novo binder/CDR backbone design with masked positions (`opendde_v2_co`) |
| `use_case_5_msa_template_preprocessing.py` | MSA/template/RNA-MSA preprocessing (`opendde prep`/`msa`/`mt`) |
| `use_case_6_structure_to_json.py` | Convert PDB/CIF structures to OpenDDE input JSON |

## `data/`

Demo inputs copied from `repo/OpenDDE/examples/`, with MSA path references rewritten
to point at `examples/data/...` (relative to the MCP root):

```
data/
├── cofold/
│   ├── input.json            # 693-residue protein (MSA searched when enabled)
│   └── protein_200.json      # synthetic 200-residue protein (fast, no MSA)
├── structures_cofold/
│   ├── 7pzb.pdb               # protein + DNA + ligand
│   └── 2lwu.cif
├── constraint/
│   ├── example_constraint_msa.json   # 7ST3 site/pair + 5SAK ligand-pocket jobs
│   └── msa/{5sak,7st3}/...           # precomputed protein MSAs
├── tfg/
│   ├── 1a14/
│   │   ├── 1a14_contact.json
│   │   ├── 1a14_pocket.json
│   │   ├── 1a14_unconstrained.json
│   │   └── msa/{H,L,N}/...           # precomputed protein MSAs
│   └── check_constraints.py          # constraint-satisfaction checker (from repo)
└── design/
    ├── 7st3_vhh_h3_design.json        # VHH CDR-H3 masked-design job (derived from docs/design.md)
    └── empty.a3m                      # empty MSA placeholder for the masked chain
```
