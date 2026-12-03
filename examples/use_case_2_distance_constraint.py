#!/usr/bin/env python3
"""Use Case 2: Distance-constraint conditioned prediction (site/pair, pocket).

Runs `opendde_v2`'s native `distance_constraint` conditioning (trained
constraint embedder, no extra CLI flag needed), covering:
  - `site`: a residue lies within max_distance of a source entity (antibody
    epitope example).
  - `pair`: two residue/ligand groups lie within [min_distance, max_distance]
    (residue-residue and protein-ligand pocket examples).

The bundled example runs five jobs: 7ST3 unconstrained/site/pair baselines
and 5SAK unconstrained/ligand-pocket baselines, each with a precomputed MSA.

Requires: $OPENDDE_ROOT_DIR/checkpoint/opendde_v2.pt and common/ files.
Run from the MCP root directory.

Example:
    python examples/use_case_2_distance_constraint.py --sample 1 --step 25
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
    parser.add_argument("--input", default="examples/data/constraint/example_constraint_msa.json")
    parser.add_argument("--output", default="output/constraint")
    parser.add_argument("--sample", type=int, default=1)
    parser.add_argument("--step", type=int, default=25, help="Diffusion steps (200 for production).")
    args = parser.parse_args()

    os.environ.setdefault("OPENDDE_ROOT_DIR", str(MCP_ROOT / "opendde_data"))

    cmd = [
        str(OPENDDE_BIN), "pred",
        "-i", args.input,
        "-o", args.output,
        "-n", "opendde_v2",
        "--use_msa", "true",
        "--sample", str(args.sample),
        "--step", str(args.step),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=MCP_ROOT)


if __name__ == "__main__":
    main()
