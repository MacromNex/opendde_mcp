"""Shared helpers for the OpenDDE MCP scripts: CLI invocation, config and result I/O.

OpenDDE exposes its full functionality through one CLI
(`opendde json/msa/mt/prep/pred`), so these scripts drive it through a
subprocess rather than importing repo internals -- the same shape the
bundled `examples/use_case_*.py` scripts use, minus their reliance on the
process cwd for input/output paths.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional, Union

LIB_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = LIB_DIR.parent
MCP_ROOT = SCRIPTS_DIR.parent
EXAMPLES_DATA_DIR = MCP_ROOT / "examples" / "data"
CONFIGS_DIR = MCP_ROOT / "configs"
DEFAULT_OUTPUT_ROOT = MCP_ROOT / "output"

# Resolve the CLI from this MCP's own conda env rather than from PATH, so the
# scripts work no matter which interpreter or cwd invoked them.
OPENDDE_BIN = MCP_ROOT / "env" / "bin" / "opendde"

# OpenDDE reads checkpoints and the chemical component dictionary from
# $OPENDDE_ROOT_DIR; the MCP ships them under <mcp_root>/opendde_data.
DEFAULT_OPENDDE_ROOT_DIR = MCP_ROOT / "opendde_data"

# OpenDDE's CLI takes its switches as the literal words "true"/"false"
# (click BOOLEAN), not as presence flags.
BOOL_CHOICES = ("true", "false")
MODEL_CHOICES = ("opendde_v1", "opendde_v2")
DTYPE_CHOICES = ("bf16", "fp32")
DEVICE_CHOICES = ("auto", "cpu", "cuda", "mps")


def opt(name: str) -> tuple[str, ...]:
    """Option strings for a parameter: ``--name`` plus its dashed alias.

    The job manager renders tool arguments as ``--key-with-dashes`` while
    OpenDDE's own CLI (and these scripts) spell them with underscores.
    Registering both spellings on one ``dest`` keeps the two conventions from
    drifting apart. Single-word names get one spelling only.
    """
    underscored = f"--{name}"
    dashed = f"--{name.replace('_', '-')}"
    return (underscored,) if dashed == underscored else (underscored, dashed)


def add_common_args(parser: argparse.ArgumentParser) -> None:
    """Add the ``--config`` / ``--result_json`` flags every use-case script takes."""
    parser.add_argument(*opt("config"), help="JSON file overriding DEFAULT_CONFIG.")
    parser.add_argument(
        *opt("result_json"),
        default=None,
        help="Write the JSON result block here (defaults to $OPENDDE_RESULT_PATH).",
    )


def run_opendde(
    args: list[str],
    opendde_root_dir: Union[str, Path, None] = None,
) -> dict:
    """Run the `opendde` CLI from the MCP's conda env and stream its output.

    Returns a dict describing what actually ran: the argv, the resolved
    $OPENDDE_ROOT_DIR, CUDA_VISIBLE_DEVICES as inherited, the return code and
    the wall time. Nothing here is inferred -- every field is read back from
    the command and environment the subprocess was given.
    """
    if not OPENDDE_BIN.exists():
        sys.exit(
            f"opendde CLI not found at {OPENDDE_BIN}. "
            "Run this script with the MCP's env interpreter, e.g.:\n"
            f"  {MCP_ROOT / 'env' / 'bin' / 'python'} {sys.argv[0]} ..."
        )
    cmd = [str(OPENDDE_BIN), *args]
    env = os.environ.copy()
    # Put the env's bin/ first on PATH so OpenDDE's shutil.which() finds the
    # hmmer/kalign binaries bundled in this conda env (template and RNA MSA search).
    env["PATH"] = f"{OPENDDE_BIN.parent}{os.pathsep}{env.get('PATH', '')}"
    if opendde_root_dir is not None:
        env["OPENDDE_ROOT_DIR"] = str(opendde_root_dir)
    else:
        env.setdefault("OPENDDE_ROOT_DIR", str(DEFAULT_OPENDDE_ROOT_DIR))
    env.setdefault("PYTHONNOUSERSITE", "1")
    print(f"+ OPENDDE_ROOT_DIR={env['OPENDDE_ROOT_DIR']} {' '.join(cmd)}", flush=True)
    started = time.time()
    completed = subprocess.run(cmd, check=True, cwd=MCP_ROOT, env=env)
    return {
        "command": cmd,
        "opendde_root_dir": env["OPENDDE_ROOT_DIR"],
        "cuda_visible_devices": env.get("CUDA_VISIBLE_DEVICES"),
        "returncode": completed.returncode,
        "runtime_seconds": round(time.time() - started, 2),
    }


def find_files(root: Union[Path, str], pattern: str) -> list[str]:
    """Recursively glob `root` for `pattern`, returning sorted string paths."""
    root = Path(root)
    if not root.exists():
        return []
    return sorted(str(p) for p in root.rglob(pattern))


def prepare_io(input_path: Union[str, Path], out_dir: Union[str, Path]) -> tuple[Path, Path]:
    """Resolve an input path (must exist) and create the output directory."""
    resolved_input = Path(input_path).expanduser().resolve()
    if not resolved_input.exists():
        raise FileNotFoundError(f"Input path not found: {resolved_input}")
    resolved_out = Path(out_dir).expanduser().resolve()
    resolved_out.mkdir(parents=True, exist_ok=True)
    return resolved_input, resolved_out


def load_config(config_path: Union[Path, str, None], defaults: dict) -> dict:
    """Merge a JSON config file (if given) over `defaults`. Keys starting with `_` are ignored."""
    if not config_path:
        return dict(defaults)
    overrides = json.loads(Path(config_path).read_text())
    return {**defaults, **{k: v for k, v in overrides.items() if not k.startswith("_")}}


def config_defaults(defaults: dict) -> dict:
    """Pre-parse a `--config` flag out of sys.argv and merge it over `defaults`.

    Use the result as argparse `default=` values so precedence is:
    explicit CLI flag > --config file > DEFAULT_CONFIG.
    """
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument(*opt("config"))
    pre_args, _ = pre.parse_known_args()
    return load_config(pre_args.config, defaults)


def emit_result(result: dict[str, Any], result_json: Optional[str] = None) -> dict:
    """Print the result as JSON and, if asked, persist it for the job manager."""
    text = json.dumps(result, indent=2)
    print(text, flush=True)
    target = result_json or os.environ.get("OPENDDE_RESULT_PATH")
    if target:
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        Path(target).write_text(text)
    return result


# `opendde pred` writes, per sample: the structure, a small summary-confidence
# JSON and a large full-data JSON (per-atom/per-token confidence). All three are
# results; the staging JSON under .opendde_preprocessed/ is not, and matches
# none of these patterns.
PREDICTION_PATTERNS = (
    "*.cif",
    "*summary_confidence*.json",
    "*confidence*.json",
    "*full_data*.json",
)


def prediction_outputs(out_dir: Union[Path, str]) -> list[str]:
    """Collect the files an `opendde pred` run writes under `out_dir`."""
    seen: list[str] = []
    for pattern in PREDICTION_PATTERNS:
        for path in find_files(out_dir, pattern):
            if path not in seen:
                seen.append(path)
    return sorted(seen)
