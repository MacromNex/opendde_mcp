#!/usr/bin/env python3
"""
Script: use_case_6_structure_to_json.py
Description: Convert PDB/CIF structures to OpenDDE input JSON (`opendde json`).

Parses a PDB or CIF file (or a directory of them) and writes one OpenDDE
inference input JSON per structure, ready to feed to `opendde pred` (use case 1)
or to augment with constraints (use cases 2-4). Ligand and residue identities
are resolved against $OPENDDE_ROOT_DIR/common/components.cif, so no network
access is needed.

CPU-only and fast: the bundled 7pzb.pdb (protein + DNA + ligand) converts in
9.0 s on this host.

Original Use Case: examples/use_case_6_structure_to_json.py
Dependencies Removed: none (a thin `opendde json` CLI wrapper); the
    cwd-relative defaults were made absolute, `include_discont_poly_poly_bonds`
    was exposed, and a JSON result block was added.

Usage:
    python scripts/use_case_6_structure_to_json.py --input <pdb_or_cif> --out_dir <dir>

Example:
    env/bin/python scripts/use_case_6_structure_to_json.py \\
        --input examples/data/structures_cofold/7pzb.pdb \\
        --out_dir output/uc6_json --altloc first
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

DEFAULT_CONFIG = {
    "altloc": "first",
    "assembly_id": None,
    "include_discont_poly_poly_bonds": False,
}


def main() -> dict:
    cfg = config_defaults(DEFAULT_CONFIG)
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        *opt("input"), "-i",
        default=str(EXAMPLES_DATA_DIR / "structures_cofold" / "7pzb.pdb"),
        help="PDB/CIF file, or a directory of them.",
    )
    parser.add_argument(
        *opt("out_dir"), "-o",
        default=str(DEFAULT_OUTPUT_ROOT / "uc6_json"),
        help="Output directory.",
    )
    parser.add_argument(*opt("altloc"), default=cfg["altloc"],
                        help="'first' for the first altloc conformation of each residue, "
                             "or an altloc letter ('A', 'B', ...).")
    parser.add_argument(*opt("assembly_id"), default=cfg["assembly_id"],
                        help="Assembly ID for structure extension (default: no extension).")
    parser.add_argument(*opt("include_discont_poly_poly_bonds"), action="store_true",
                        default=cfg["include_discont_poly_poly_bonds"],
                        help="Include discontinuous polymer-polymer bonds.")
    add_common_args(parser)
    args = parser.parse_args()

    input_path, out_dir = prepare_io(args.input, args.out_dir)

    cmd = ["json", "-i", str(input_path), "-o", str(out_dir), "--altloc", str(args.altloc)]
    if args.assembly_id:
        cmd += ["--assembly_id", str(args.assembly_id)]
    if args.include_discont_poly_poly_bonds:
        cmd += ["--include_discont_poly_poly_bonds"]
    run_info = run_opendde(cmd)

    return emit_result(
        {
            "status": "success",
            "output_dir": str(out_dir),
            "output_files": find_files(out_dir, "*.json"),
            "metadata": {
                "input_file": str(input_path),
                "altloc": args.altloc,
                "assembly_id": args.assembly_id,
                "include_discont_poly_poly_bonds": args.include_discont_poly_poly_bonds,
                **run_info,
            },
        },
        args.result_json,
    )


if __name__ == "__main__":
    main()
