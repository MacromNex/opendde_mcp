#!/usr/bin/env python3
"""
Script: use_case_5_msa_template_preprocessing.py
Description: MSA / template / RNA-MSA preprocessing with `opendde msa`, `mt` and `prep`.

Searches for the features an input JSON lacks and writes an updated JSON with
the discovered feature paths filled in, so a later `opendde pred` run can be
done offline. Three granularities, in increasing order:
  - `msa`:  protein MSA only, via the public ColabFold MMseqs2 API.
  - `mt`:   protein MSA + template search (needs hmmbuild/hmmsearch and the
            ~220 MB pdb_seqres database, auto-downloaded to
            $OPENDDE_ROOT_DIR/search_database/ on first use).
  - `prep`: `mt` plus RNA MSA search when the input has an RNA chain (needs
            nhmmer/hmmalign/hmmbuild and the much larger NT-RNA / Rfam /
            RNAcentral databases).

All three modes require outbound network access for the MMseqs2 query, and
`mt`/`prep` may trigger a large one-time database download.

Original Use Case: examples/use_case_5_msa_template_preprocessing.py
Dependencies Removed: none (a thin `opendde msa|mt|prep` CLI wrapper); the
    cwd-relative defaults were made absolute, the database and binary path
    overrides were exposed, and the ad-hoc stdout preview was replaced with a
    JSON result block naming the updated JSON.

Usage:
    python scripts/use_case_5_msa_template_preprocessing.py --input <job_json> --out_dir <dir> --mode prep

Example:
    env/bin/python scripts/use_case_5_msa_template_preprocessing.py \\
        --input examples/data/cofold/input.json --out_dir output/uc5_prep --mode msa
"""

from __future__ import annotations

import argparse

from lib.common import (
    DEFAULT_OUTPUT_ROOT,
    EXAMPLES_DATA_DIR,
    add_common_args,
    config_defaults,
    emit_result,
    find_files,
    opt,
    prepare_io,
    run_opendde,
)

MODE_CHOICES = ("msa", "mt", "prep")

DEFAULT_CONFIG = {
    "mode": "prep",
    "seqres_database_path": None,
    "ntrna_database_path": None,
    "rfam_database_path": None,
    "rna_central_database_path": None,
    "nhmmer_n_cpu": None,
}


def main() -> dict:
    cfg = config_defaults(DEFAULT_CONFIG)
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        *opt("input"), "-i",
        default=str(EXAMPLES_DATA_DIR / "cofold" / "input.json"),
        help="Input JSON to update (mode msa also accepts a protein FASTA).",
    )
    parser.add_argument(
        *opt("out_dir"), "-o",
        default=str(DEFAULT_OUTPUT_ROOT / "uc5_prep"),
        help="Output directory.",
    )
    parser.add_argument(*opt("mode"), default=cfg["mode"], choices=MODE_CHOICES,
                        help="Search granularity: msa, mt (msa+template) or prep "
                             "(mt+RNA MSA).")
    parser.add_argument(*opt("seqres_database_path"), default=cfg["seqres_database_path"],
                        help="pdb_seqres database for template search (mt, prep). "
                             "Auto-downloaded when unset.")
    parser.add_argument(*opt("ntrna_database_path"), default=cfg["ntrna_database_path"],
                        help="NT-RNA database for RNA MSA search (prep).")
    parser.add_argument(*opt("rfam_database_path"), default=cfg["rfam_database_path"],
                        help="Rfam database for RNA MSA search (prep).")
    parser.add_argument(*opt("rna_central_database_path"), default=cfg["rna_central_database_path"],
                        help="RNAcentral database for RNA MSA search (prep).")
    parser.add_argument(*opt("nhmmer_n_cpu"), type=int, default=cfg["nhmmer_n_cpu"],
                        help="CPU count for nhmmer (prep).")
    add_common_args(parser)
    args = parser.parse_args()

    input_path, out_dir = prepare_io(args.input, args.out_dir)

    cmd = [args.mode, "-i", str(input_path), "-o", str(out_dir)]
    if args.mode in ("mt", "prep") and args.seqres_database_path:
        cmd += ["--seqres_database_path", str(args.seqres_database_path)]
    if args.mode == "prep":
        for flag, value in (
            ("--ntrna_database_path", args.ntrna_database_path),
            ("--rfam_database_path", args.rfam_database_path),
            ("--rna_central_database_path", args.rna_central_database_path),
            ("--nhmmer_n_cpu", args.nhmmer_n_cpu),
        ):
            if value is not None:
                cmd += [flag, str(value)]
    run_info = run_opendde(cmd)

    updated = find_files(out_dir, "*-final-updated.json") or find_files(out_dir, "*-update-msa.json")
    output_files = sorted(set(updated + find_files(out_dir, "*.a3m")))

    return emit_result(
        {
            "status": "success",
            "output_dir": str(out_dir),
            "output_files": output_files,
            "metadata": {
                "input_file": str(input_path),
                "mode": args.mode,
                "updated_json": updated[-1] if updated else None,
                **run_info,
            },
        },
        args.result_json,
    )


if __name__ == "__main__":
    main()
