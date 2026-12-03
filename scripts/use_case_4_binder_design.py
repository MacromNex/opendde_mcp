#!/usr/bin/env python3
"""
Script: use_case_4_binder_design.py
Description: De novo binder / CDR backbone design with masked positions (`opendde_v2_co`).

OpenDDE generates backbones at masked polymer positions directly through
`opendde pred`: masked residues are written as `X` in `proteinChain.sequence`
(or `N`/`X` for RNA/DNA) and their MSA/template identity is cleared
automatically. Design quality depends on the design-optimized checkpoint
`opendde_v2_co.pt`, which shares the opendde_v2 architecture -- hence
`model_name opendde_v2` together with an explicit `--load_checkpoint_path`.

The bundled input keeps a VHH framework and CDR1/CDR2 fixed, replaces the
10-residue CDR-H3 loop with `XXXXXXXXXX`, and conditions the design onto an
antigen epitope with `distance_constraint.site`.

Downstream: run an inverse-folding model (SolubleMPNN, ProteinMPNN) on the
output .cif to decode the masked positions, then refold with opendde_v2
(use case 1) to rank candidates.

Original Use Case: examples/use_case_4_binder_design.py
Dependencies Removed: none (a thin `opendde pred` CLI wrapper); cwd-relative
    defaults were made absolute, the checkpoint is now resolved and checked
    for existence before launching, and a JSON result block was added.

Usage:
    python scripts/use_case_4_binder_design.py --input <design_json> --out_dir <dir>

Example:
    env/bin/python scripts/use_case_4_binder_design.py \\
        --input examples/data/design/7st3_vhh_h3_design.json \\
        --out_dir output/uc4_design --sample 5 --step 200
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from lib.common import (
    BOOL_CHOICES,
    DEFAULT_OPENDDE_ROOT_DIR,
    DEFAULT_OUTPUT_ROOT,
    DEVICE_CHOICES,
    DTYPE_CHOICES,
    EXAMPLES_DATA_DIR,
    MODEL_CHOICES,
    add_common_args,
    config_defaults,
    emit_result,
    opt,
    prediction_outputs,
    prepare_io,
    run_opendde,
)

DEFAULT_CONFIG = {
    "model_name": "opendde_v2",
    "checkpoint": None,
    "use_msa": "true",
    "sample": 5,
    "step": 200,
    "cycle": 10,
    "seeds": None,
    "dtype": "bf16",
    "device": "auto",
}


def main() -> dict:
    cfg = config_defaults(DEFAULT_CONFIG)
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        *opt("input"), "-i",
        default=str(EXAMPLES_DATA_DIR / "design" / "7st3_vhh_h3_design.json"),
        help="Design job JSON with masked (X / N) polymer positions.",
    )
    parser.add_argument(
        *opt("out_dir"), "-o",
        default=str(DEFAULT_OUTPUT_ROOT / "uc4_design"),
        help="Output directory.",
    )
    parser.add_argument(*opt("checkpoint"), default=cfg["checkpoint"],
                        help="Path to the design checkpoint. Defaults to "
                             "$OPENDDE_ROOT_DIR/checkpoint/opendde_v2_co.pt.")
    parser.add_argument(*opt("model_name"), default=cfg["model_name"], choices=MODEL_CHOICES,
                        help="Architecture the checkpoint belongs to; opendde_v2_co.pt "
                             "is an opendde_v2 model.")
    parser.add_argument(*opt("use_msa"), default=cfg["use_msa"], choices=BOOL_CHOICES,
                        help="Use MSAs. The bundled design input ships an empty MSA for "
                             "the masked chain.")
    parser.add_argument(*opt("sample"), type=int, default=cfg["sample"],
                        help="Number of designed backbones to generate.")
    parser.add_argument(*opt("step"), type=int, default=cfg["step"],
                        help="Diffusion steps. Design quality degrades sharply below 200.")
    parser.add_argument(*opt("cycle"), type=int, default=cfg["cycle"],
                        help="Pairformer recycling cycles.")
    parser.add_argument(*opt("seeds"), default=cfg["seeds"],
                        help="Comma-separated seeds; overrides modelSeeds in the input JSON.")
    parser.add_argument(*opt("dtype"), default=cfg["dtype"], choices=DTYPE_CHOICES,
                        help="Inference dtype.")
    parser.add_argument(*opt("device"), default=cfg["device"], choices=DEVICE_CHOICES,
                        help="Inference device.")
    add_common_args(parser)
    args = parser.parse_args()

    input_path, out_dir = prepare_io(args.input, args.out_dir)

    root_dir = Path(os.environ.get("OPENDDE_ROOT_DIR", str(DEFAULT_OPENDDE_ROOT_DIR)))
    checkpoint = Path(args.checkpoint) if args.checkpoint else root_dir / "checkpoint" / "opendde_v2_co.pt"
    if not checkpoint.is_file():
        raise FileNotFoundError(
            f"Design checkpoint not found: {checkpoint}. Download it with "
            "repo/OpenDDE/scripts/download_opendde_data.sh --checkpoint opendde_v2_co.pt "
            "--skip-common --skip-search-database"
        )

    cmd = [
        "pred",
        "-i", str(input_path),
        "-o", str(out_dir),
        "-n", args.model_name,
        "--load_checkpoint_path", str(checkpoint),
        "--use_msa", args.use_msa,
        "--sample", str(args.sample),
        "--step", str(args.step),
        "--cycle", str(args.cycle),
        "--dtype", args.dtype,
        "--device", args.device,
    ]
    if args.seeds:
        cmd += ["--seeds", str(args.seeds)]
    run_info = run_opendde(cmd, opendde_root_dir=root_dir)

    return emit_result(
        {
            "status": "success",
            "output_dir": str(out_dir),
            "output_files": prediction_outputs(out_dir),
            "metadata": {
                "input_file": str(input_path),
                "checkpoint": str(checkpoint),
                **run_info,
            },
        },
        args.result_json,
    )


if __name__ == "__main__":
    main()
