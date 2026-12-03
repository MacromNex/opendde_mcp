#!/usr/bin/env python3
"""
Script: use_case_2_distance_constraint.py
Description: Distance-constraint conditioned prediction (site / pair, ligand pocket).

Runs opendde_v2's native `distance_constraint` conditioning. The constraint is
declared in the input JSON, not on the command line -- opendde_v2 carries a
trained constraint embedder, so no extra CLI flag is needed. Two constraint
kinds are supported:
  - `site`: a residue must lie within max_distance of a source entity
    (the antibody-epitope case).
  - `pair`: two residue or ligand groups must lie within
    [min_distance, max_distance] (residue-residue and protein-ligand pockets).

The bundled input runs five jobs: 7ST3 unconstrained / site / pair and 5SAK
unconstrained / ligand-pocket, each with a precomputed MSA, so `use_msa`
defaults to true and still runs offline.

Original Use Case: examples/use_case_2_distance_constraint.py
Dependencies Removed: none (already a thin `opendde pred` CLI wrapper); the
    hard-coded model name and MSA switch were exposed as options, cwd-relative
    defaults were made absolute, and a JSON result block was added.

Usage:
    python scripts/use_case_2_distance_constraint.py --input <job_json> --out_dir <dir>

Example:
    env/bin/python scripts/use_case_2_distance_constraint.py \\
        --input examples/data/constraint/example_constraint_msa.json \\
        --out_dir output/uc2_constraint --sample 1 --step 25
"""

from __future__ import annotations

import argparse

from lib.common import (
    BOOL_CHOICES,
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
    "use_msa": "true",
    "sample": 1,
    "step": 25,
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
        default=str(EXAMPLES_DATA_DIR / "constraint" / "example_constraint_msa.json"),
        help="Input JSON carrying a `distance_constraint` field (site and/or pair).",
    )
    parser.add_argument(
        *opt("out_dir"), "-o",
        default=str(DEFAULT_OUTPUT_ROOT / "uc2_constraint"),
        help="Output directory.",
    )
    parser.add_argument(*opt("model_name"), default=cfg["model_name"], choices=MODEL_CHOICES,
                        help="Model name. Only opendde_v2 has the trained constraint embedder.")
    parser.add_argument(*opt("use_msa"), default=cfg["use_msa"], choices=BOOL_CHOICES,
                        help="Use MSAs. The bundled input ships precomputed MSAs, so this "
                             "stays offline.")
    parser.add_argument(*opt("sample"), type=int, default=cfg["sample"],
                        help="Number of diffusion samples.")
    parser.add_argument(*opt("step"), type=int, default=cfg["step"],
                        help="Diffusion steps (200 for production).")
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

    cmd = [
        "pred",
        "-i", str(input_path),
        "-o", str(out_dir),
        "-n", args.model_name,
        "--use_msa", args.use_msa,
        "--sample", str(args.sample),
        "--step", str(args.step),
        "--cycle", str(args.cycle),
        "--dtype", args.dtype,
        "--device", args.device,
    ]
    if args.seeds:
        cmd += ["--seeds", str(args.seeds)]
    run_info = run_opendde(cmd)

    return emit_result(
        {
            "status": "success",
            "output_dir": str(out_dir),
            "output_files": prediction_outputs(out_dir),
            "metadata": {"input_file": str(input_path), **run_info},
        },
        args.result_json,
    )


if __name__ == "__main__":
    main()
