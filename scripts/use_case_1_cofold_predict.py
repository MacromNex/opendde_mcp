#!/usr/bin/env python3
"""
Script: use_case_1_cofold_predict.py
Description: All-atom structure prediction and co-folding with `opendde pred`.

Predicts the structure of an arbitrary mix of protein, DNA, RNA, ligand and ion
entities from an OpenDDE input JSON. Defaults match the bundled example (one
sample, 25 diffusion steps) so the script runs in well under a minute on the
200-residue demo input; raise `sample` to 5 and `step` to 200 for production
quality.

MSA, template and RNA-MSA search are all off by default, which keeps the run
offline. Turning `use_msa` on makes OpenDDE query the public ColabFold MMseqs2
API for any chain whose MSA the input JSON does not already supply.

Original Use Case: examples/use_case_1_cofold_predict.py
Dependencies Removed: none (already a thin `opendde pred` CLI wrapper); the
    cwd-relative default paths were replaced with absolute ones and a JSON
    result block was added.

Usage:
    python scripts/use_case_1_cofold_predict.py --input <job_json> --out_dir <dir>

Example:
    env/bin/python scripts/use_case_1_cofold_predict.py \\
        --input examples/data/cofold/protein_200.json \\
        --out_dir output/uc1_cofold --model_name opendde_v2 --sample 1 --step 25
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
    "use_msa": "false",
    "use_template": "false",
    "use_rna_msa": "false",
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
        default=str(EXAMPLES_DATA_DIR / "cofold" / "protein_200.json"),
        help="OpenDDE input JSON file, or a directory of them.",
    )
    parser.add_argument(
        *opt("out_dir"), "-o",
        default=str(DEFAULT_OUTPUT_ROOT / "uc1_cofold"),
        help="Output directory.",
    )
    parser.add_argument(*opt("model_name"), default=cfg["model_name"], choices=MODEL_CHOICES,
                        help="Model name.")
    parser.add_argument(*opt("use_msa"), default=cfg["use_msa"], choices=BOOL_CHOICES,
                        help="Search/use a protein MSA (needs internet when the JSON has none).")
    parser.add_argument(*opt("use_template"), default=cfg["use_template"], choices=BOOL_CHOICES,
                        help="Search/use structural templates.")
    parser.add_argument(*opt("use_rna_msa"), default=cfg["use_rna_msa"], choices=BOOL_CHOICES,
                        help="Search/use an RNA MSA (needs the large NT-RNA/Rfam databases).")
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
        "--use_template", args.use_template,
        "--use_rna_msa", args.use_rna_msa,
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
