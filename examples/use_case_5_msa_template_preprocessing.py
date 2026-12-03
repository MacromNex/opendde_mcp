#!/usr/bin/env python3
"""Use Case 5: MSA and template preprocessing with `opendde prep`/`msa`/`mt`.

Searches for the MSA, template, and (if the input has RNA) RNA-MSA features
an input JSON lacks, and writes an updated JSON with the discovered feature
paths filled in. Three granularities, in increasing order:
  - `msa`: protein MSA only, via the public ColabFold MMseqs2 API.
  - `mt`:  protein MSA + template search (needs `hmmbuild`/`hmmsearch` and the
           ~220 MB pdb_seqres database, auto-downloaded to
           $OPENDDE_ROOT_DIR/search_database/ on first use).
  - `prep`: `mt` plus RNA MSA search when the input has an RNA chain (needs
           `nhmmer`/`hmmalign`/`hmmbuild` and much larger NT-RNA/Rfam/
           RNAcentral databases; skip RNA inputs to avoid that download).

Requires: $OPENDDE_ROOT_DIR/common/ files, and `hmmer` on PATH
(`mamba install -c bioconda hmmer kalign2 zstd`).
Run from the MCP root directory.

Example:
    python examples/use_case_5_msa_template_preprocessing.py --mode prep
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parent.parent
OPENDDE_BIN = Path(sys.executable).parent / "opendde"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="examples/data/cofold/input.json")
    parser.add_argument("--output", default="output/prep")
    parser.add_argument("--mode", default="prep", choices=["msa", "mt", "prep"])
    args = parser.parse_args()

    os.environ.setdefault("OPENDDE_ROOT_DIR", str(MCP_ROOT / "opendde_data"))

    env = dict(os.environ)
    env["PATH"] = f"{OPENDDE_BIN.parent}{os.pathsep}{env.get('PATH', '')}"

    cmd = [str(OPENDDE_BIN), args.mode, "-i", args.input, "-o", args.output]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=MCP_ROOT, env=env)

    updated = sorted((MCP_ROOT / args.output / ".opendde_preprocessed").rglob("*-final-updated.json"))
    if not updated:
        updated = sorted((MCP_ROOT / args.output / ".opendde_preprocessed").rglob("*-update-msa.json"))
    if updated:
        print(f"\nUpdated JSON: {updated[-1]}")
        print(json.dumps(json.loads(updated[-1].read_text())[0]["sequences"][0], indent=2)[:500])


if __name__ == "__main__":
    main()
