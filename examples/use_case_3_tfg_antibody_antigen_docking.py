#!/usr/bin/env python3
"""Use Case 3: TFG antibody-antigen constraint-guided docking (contact/epitope).

Training-Free Guidance (TFG) steers the diffusion sampler at inference time
toward a known antibody-antigen interface, without retraining. Supports
`opendde_v2` and `opendde_v1`.

Two knowledge kinds, declared in the input JSON `constraint` field:
  - `constraint.contact`: known antibody residue <-> antigen residue pairs.
  - `constraint.epitope`: known antigen epitope residues (no antibody side).

After prediction, `check_constraints.py` reports whether each sampled
structure actually satisfies the constraint.

Requires: $OPENDDE_ROOT_DIR/checkpoint/opendde_v2.pt (or opendde_abag.pt /
opendde.pt for opendde_v1) and common/ files. Run from the MCP root directory.

Example:
    python examples/use_case_3_tfg_antibody_antigen_docking.py \\
        --input examples/data/tfg/1a14/1a14_contact.json \\
        --sample 1 --step 25 --check
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parent.parent
OPENDDE_BIN = Path(sys.executable).parent / "opendde"
CHECK_SCRIPT = MCP_ROOT / "examples" / "data" / "tfg" / "check_constraints.py"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="examples/data/tfg/1a14/1a14_contact.json",
                         help="Input JSON with a `constraint.contact` or `constraint.epitope` field.")
    parser.add_argument("--output", default="output/tfg")
    parser.add_argument("--model_name", default="opendde_v2", choices=["opendde_v1", "opendde_v2"])
    parser.add_argument("--sample", type=int, default=1)
    parser.add_argument("--seeds", default="101")
    parser.add_argument("--step", type=int, default=25, help="Diffusion steps (200 for production).")
    parser.add_argument("--check", action="store_true",
                         help="Run check_constraints.py on the predictions afterward.")
    args = parser.parse_args()

    os.environ.setdefault("OPENDDE_ROOT_DIR", str(MCP_ROOT / "opendde_data"))

    cmd = [
        str(OPENDDE_BIN), "pred",
        "-i", args.input,
        "-o", args.output,
        "-n", args.model_name,
        "--use_msa", "true",
        "--use_tfg_guidance", "true",
        "--enable_tf32", "false",
        "--seeds", args.seeds,
        "--sample", str(args.sample),
        "--step", str(args.step),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=MCP_ROOT)

    if args.check:
        job_name = Path(args.input).stem
        seed = args.seeds.split(",")[0]
        predictions_dir = MCP_ROOT / args.output / job_name / f"seed_{seed}" / "predictions"
        check_cmd = [sys.executable, str(CHECK_SCRIPT), str(MCP_ROOT / args.input), str(predictions_dir)]
        print("Running:", " ".join(check_cmd))
        subprocess.run(check_cmd, check=True, cwd=MCP_ROOT)


if __name__ == "__main__":
    main()
