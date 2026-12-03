#!/usr/bin/env python3
"""Use Case 1: All-atom structure prediction and co-folding with `opendde pred`.

Predicts the structure of an arbitrary mix of protein, DNA, RNA, ligand, and
ion entities from an OpenDDE input JSON (see docs/infer_json_format.md in the
repo for the schema).

Requires: $OPENDDE_ROOT_DIR/checkpoint/opendde_v2.pt and common/ files
(download with repo/OpenDDE/scripts/download_opendde_data.sh --skip-search-database).

Run from the MCP root directory (./env/bin/python examples/use_case_1_cofold_predict.py ...)
so the default --input path resolves.

Example:
    python examples/use_case_1_cofold_predict.py \\
        --input examples/data/cofold/protein_200.json \\
        --output output/cofold \\
        --use_msa false --sample 1 --step 25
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
    parser.add_argument("--input", default="examples/data/cofold/protein_200.json",
                         help="Input JSON file or directory.")
    parser.add_argument("--output", default="output/cofold", help="Output directory.")
    parser.add_argument("--model_name", default="opendde_v2", choices=["opendde_v1", "opendde_v2"])
    parser.add_argument("--use_msa", default="false", choices=["true", "false"])
    parser.add_argument("--use_template", default="false", choices=["true", "false"])
    parser.add_argument("--use_rna_msa", default="false", choices=["true", "false"])
    parser.add_argument("--sample", type=int, default=1)
    parser.add_argument("--step", type=int, default=25, help="Diffusion steps (200 for production).")
    parser.add_argument("--cycle", type=int, default=10)
    args = parser.parse_args()

    os.environ.setdefault("OPENDDE_ROOT_DIR", str(MCP_ROOT / "opendde_data"))

    cmd = [
        str(OPENDDE_BIN), "pred",
        "-i", args.input,
        "-o", args.output,
        "-n", args.model_name,
        "--use_msa", args.use_msa,
        "--use_template", args.use_template,
        "--use_rna_msa", args.use_rna_msa,
        "--sample", str(args.sample),
        "--step", str(args.step),
        "--cycle", str(args.cycle),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=MCP_ROOT)


if __name__ == "__main__":
    main()
