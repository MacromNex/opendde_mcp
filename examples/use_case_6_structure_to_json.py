#!/usr/bin/env python3
"""Use Case 6: Convert PDB/CIF structures to OpenDDE input JSON (`opendde json`).

Parses a PDB or CIF file (or a directory of them) and writes one OpenDDE
inference input JSON per structure, ready to feed to `opendde pred` (use
case 1) or augment with constraints (use cases 2-4).

Requires: $OPENDDE_ROOT_DIR/common/components.cif (chemical component
dictionary used to resolve ligand/residue identities).
Run from the MCP root directory.

Example:
    python examples/use_case_6_structure_to_json.py \\
        --input examples/data/structures_cofold/7pzb.pdb --altloc first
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
    parser.add_argument("--input", default="examples/data/structures_cofold/7pzb.pdb",
                         help="PDB/CIF file or directory.")
    parser.add_argument("--output", default="output/json")
    parser.add_argument("--altloc", default="first", help="'first' or an altloc letter ('A', 'B', ...).")
    parser.add_argument("--assembly_id", default=None, help="Assembly ID for structure extension.")
    args = parser.parse_args()

    os.environ.setdefault("OPENDDE_ROOT_DIR", str(MCP_ROOT / "opendde_data"))

    cmd = [str(OPENDDE_BIN), "json", "-i", args.input, "-o", args.output, "--altloc", args.altloc]
    if args.assembly_id:
        cmd += ["--assembly_id", args.assembly_id]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=MCP_ROOT)


if __name__ == "__main__":
    main()
