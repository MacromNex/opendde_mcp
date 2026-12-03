#!/usr/bin/env python3
"""
Script: use_case_3_tfg_antibody_antigen_docking.py
Description: TFG antibody-antigen constraint-guided docking (contact / epitope).

Training-Free Guidance (TFG) steers the diffusion sampler at inference time
toward a known antibody-antigen interface, without retraining. The interface
knowledge is declared in the input JSON `constraint` field in one of two forms:
  - `constraint.contact`: known antibody residue <-> antigen residue pairs.
  - `constraint.epitope`: known antigen epitope residues, antibody side free.

TF32 is disabled (`enable_tf32 false`), as the guidance gradients are sensitive
to the reduced mantissa. With `--check`, the bundled `check_constraints.py`
reports whether each sampled structure actually satisfies the constraint.

Original Use Case: examples/use_case_3_tfg_antibody_antigen_docking.py
Dependencies Removed: none (a thin `opendde pred` wrapper plus the upstream
    constraint checker); cwd-relative defaults were made absolute, the
    prediction directory is now discovered from the output tree rather than
    reconstructed from a seed string, and a JSON result block was added.

Usage:
    python scripts/use_case_3_tfg_antibody_antigen_docking.py --input <job_json> --out_dir <dir>

Example:
    env/bin/python scripts/use_case_3_tfg_antibody_antigen_docking.py \\
        --input examples/data/tfg/1a14/1a14_contact.json \\
        --out_dir output/uc3_tfg --sample 1 --step 25 --check
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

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
    find_files,
    opt,
    prediction_outputs,
    prepare_io,
    run_opendde,
)

CHECK_SCRIPT = EXAMPLES_DATA_DIR / "tfg" / "check_constraints.py"

DEFAULT_CONFIG = {
    "model_name": "opendde_v2",
    "use_msa": "true",
    "use_tfg_guidance": "true",
    "enable_tf32": "false",
    "seeds": "101",
    "sample": 1,
    "step": 25,
    "cycle": 10,
}


def _check_constraints(input_path: Path, out_dir: Path) -> list[dict]:
    """Run the upstream constraint checker on every predictions/ dir produced."""
    reports = []
    prediction_dirs = sorted({Path(p).parent for p in find_files(out_dir, "*.cif")})
    for predictions_dir in prediction_dirs:
        command = [sys.executable, str(CHECK_SCRIPT), str(input_path), str(predictions_dir)]
        print(f"+ {' '.join(command)}", flush=True)
        completed = subprocess.run(command, capture_output=True, text=True)
        print(completed.stdout, flush=True)
        if completed.stderr:
            print(completed.stderr, file=sys.stderr, flush=True)
        reports.append({
            "predictions_dir": str(predictions_dir),
            "returncode": completed.returncode,
            "report": completed.stdout.splitlines(),
        })
    return reports


def main() -> dict:
    cfg = config_defaults(DEFAULT_CONFIG)
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        *opt("input"), "-i",
        default=str(EXAMPLES_DATA_DIR / "tfg" / "1a14" / "1a14_contact.json"),
        help="Input JSON with a `constraint.contact` or `constraint.epitope` field.",
    )
    parser.add_argument(
        *opt("out_dir"), "-o",
        default=str(DEFAULT_OUTPUT_ROOT / "uc3_tfg"),
        help="Output directory.",
    )
    parser.add_argument(*opt("model_name"), default=cfg["model_name"], choices=MODEL_CHOICES,
                        help="Model name. TFG works with opendde_v2 and opendde_v1.")
    parser.add_argument(*opt("use_msa"), default=cfg["use_msa"], choices=BOOL_CHOICES,
                        help="Use MSAs. The bundled 1a14 input ships precomputed MSAs.")
    parser.add_argument(*opt("use_tfg_guidance"), default=cfg["use_tfg_guidance"],
                        choices=BOOL_CHOICES,
                        help="Enable Training-Free Guidance. Set false for an "
                             "unconstrained baseline on the same input.")
    parser.add_argument(*opt("enable_tf32"), default=cfg["enable_tf32"], choices=BOOL_CHOICES,
                        help="Enable TF32 matmuls. Off for TFG: the guidance gradients "
                             "need the full FP32 mantissa.")
    parser.add_argument(*opt("seeds"), default=cfg["seeds"],
                        help="Comma-separated seeds.")
    parser.add_argument(*opt("sample"), type=int, default=cfg["sample"],
                        help="Number of diffusion samples.")
    parser.add_argument(*opt("step"), type=int, default=cfg["step"],
                        help="Diffusion steps (200 for production).")
    parser.add_argument(*opt("cycle"), type=int, default=cfg["cycle"],
                        help="Pairformer recycling cycles.")
    parser.add_argument(*opt("dtype"), default="bf16", choices=DTYPE_CHOICES,
                        help="Inference dtype.")
    parser.add_argument(*opt("device"), default="auto", choices=DEVICE_CHOICES,
                        help="Inference device.")
    parser.add_argument(*opt("check"), action="store_true",
                        help="Run check_constraints.py on the predictions afterward.")
    add_common_args(parser)
    args = parser.parse_args()

    input_path, out_dir = prepare_io(args.input, args.out_dir)

    cmd = [
        "pred",
        "-i", str(input_path),
        "-o", str(out_dir),
        "-n", args.model_name,
        "--use_msa", args.use_msa,
        "--use_tfg_guidance", args.use_tfg_guidance,
        "--enable_tf32", args.enable_tf32,
        "--seeds", str(args.seeds),
        "--sample", str(args.sample),
        "--step", str(args.step),
        "--cycle", str(args.cycle),
        "--dtype", args.dtype,
        "--device", args.device,
    ]
    run_info = run_opendde(cmd)

    metadata = {"input_file": str(input_path), **run_info}
    if args.check:
        metadata["constraint_check"] = _check_constraints(input_path, out_dir)

    return emit_result(
        {
            "status": "success",
            "output_dir": str(out_dir),
            "output_files": prediction_outputs(out_dir),
            "metadata": metadata,
        },
        args.result_json,
    )


if __name__ == "__main__":
    main()
