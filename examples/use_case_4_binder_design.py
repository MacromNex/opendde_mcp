#!/usr/bin/env python3
"""Use Case 4: De novo binder/CDR backbone design with masked positions (`opendde_v2_co`).

OpenDDE generates backbones at masked polymer positions directly through
`opendde pred`. Masked residues use `X` for protein (`proteinChain.sequence`)
or `N`/`X` for RNA/DNA, and their MSA/template identity is cleared
automatically. For design, use the design-optimized checkpoint
`opendde_v2_co.pt`.

The bundled example keeps a VHH framework and CDR1/CDR2 fixed, replaces the
10-residue CDR-H3 loop with `XXXXXXXXXX`, and conditions the design onto an
antigen epitope with `distance_constraint.site`.

Requires: $OPENDDE_ROOT_DIR/checkpoint/opendde_v2_co.pt and common/ files
(download with --checkpoint opendde_v2_co.pt --skip-common --skip-search-database).
Run from the MCP root directory.

Example:
    python examples/use_case_4_binder_design.py --sample 1 --step 25

Downstream: run an external inverse-folding model (e.g. SolubleMPNN,
ProteinMPNN) on the output .cif to decode the masked positions, then refold
with opendde_v2 (use_case_1) to rank candidates.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parent.parent
OPENDDE_BIN = Path(sys.executable).parent / "opendde"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="examples/data/design/7st3_vhh_h3_design.json")
    parser.add_argument("--output", default="output/design")
    parser.add_argument("--checkpoint", default=None,
                         help="Path to opendde_v2_co.pt. Defaults to "
                              "$OPENDDE_ROOT_DIR/checkpoint/opendde_v2_co.pt.")
    parser.add_argument("--sample", type=int, default=5)
    parser.add_argument("--step", type=int, default=200, help="Diffusion steps.")
    parser.add_argument("--cycle", type=int, default=10)
    args = parser.parse_args()

    root_dir = os.environ.setdefault(
        "OPENDDE_ROOT_DIR", str(MCP_ROOT / "opendde_data")
    )
    checkpoint = args.checkpoint or str(Path(root_dir) / "checkpoint" / "opendde_v2_co.pt")

    cmd = [
        str(OPENDDE_BIN), "pred",
        "-i", args.input,
        "-o", args.output,
        "-n", "opendde_v2",
        "--load_checkpoint_path", checkpoint,
        "--use_msa", "true",
        "--sample", str(args.sample),
        "--step", str(args.step),
        "--cycle", str(args.cycle),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=MCP_ROOT)


if __name__ == "__main__":
    main()
