#!/usr/bin/env python3
"""Verify the OpenDDE MCP server over a real MCP stdio session.

Reproduces the client's launch conditions exactly:
  - cwd is the PROJECT directory (NucleicMCP), not the MCP directory
  - env carries ONLY what a registered env block would carry, plus PATH/HOME;
    os.environ is NOT inherited wholesale
  - the server is started as `<mcp>/env/bin/python <mcp>/src/server.py`

Then: initialize -> notifications/initialized -> tools/list -> real tools/call
requests (CPU, GPU sync, GPU async) and the job-management path.

Run with any Python >= 3.8; it only uses the standard library.
"""

from __future__ import annotations

import json
import os
import select
import subprocess
import sys
import time
from pathlib import Path

PROJECT_DIR = "/home/xux/Desktop/AgentMCP/NucleicMCP"
MCP_DIR = Path(PROJECT_DIR) / "tool-mcps" / "opendde_mcp"
SERVER = MCP_DIR / "src" / "server.py"
PYTHON = MCP_DIR / "env" / "bin" / "python"

EXPECTED_TOOLS = 15

# Exactly what the registered env block would carry, plus PATH/HOME.
LAUNCH_ENV = {
    "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
    "HOME": "/home/xux",
    "PYTHONNOUSERSITE": "1",
    "OPENDDE_ROOT_DIR": str(MCP_DIR / "opendde_data"),
    "CUDA_VISIBLE_DEVICES": "0",
}

OUT_ROOT = MCP_DIR / "output" / "verify"


class StdioClient:
    def __init__(self, proc):
        self.proc = proc
        self._next_id = 0

    def _send(self, message: dict) -> None:
        line = json.dumps(message) + "\n"
        self.proc.stdin.write(line)
        self.proc.stdin.flush()

    def _read_line(self, timeout: float) -> str:
        deadline = time.time() + timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise TimeoutError(f"No stdout line within {timeout}s")
            ready, _, _ = select.select([self.proc.stdout], [], [], min(remaining, 5.0))
            if ready:
                line = self.proc.stdout.readline()
                if line == "":
                    raise RuntimeError("Server closed stdout")
                if line.strip():
                    return line
            if self.proc.poll() is not None:
                raise RuntimeError(f"Server exited with code {self.proc.returncode}")

    def request(self, method: str, params: dict, timeout: float = 60.0) -> dict:
        self._next_id += 1
        request_id = self._next_id
        self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        deadline = time.time() + timeout
        while True:
            message = json.loads(self._read_line(max(deadline - time.time(), 1.0)))
            if message.get("id") == request_id:
                if "error" in message:
                    raise RuntimeError(f"{method} returned error: {message['error']}")
                return message["result"]

    def notify(self, method: str, params: dict) -> None:
        self._send({"jsonrpc": "2.0", "method": method, "params": params})


def tool_payload(result: dict) -> dict:
    """Unwrap a tools/call result into the dict the tool returned."""
    if isinstance(result.get("structuredContent"), dict):
        structured = result["structuredContent"]
        if set(structured.keys()) == {"result"}:
            return structured["result"]
        return structured
    for block in result.get("content", []):
        if block.get("type") == "text":
            try:
                return json.loads(block["text"])
            except json.JSONDecodeError:
                return {"text": block["text"]}
    return result


def report_files(paths) -> list:
    rows = []
    for path in paths:
        p = Path(path)
        rows.append({"path": str(p), "exists": p.is_file(),
                     "size_bytes": p.stat().st_size if p.is_file() else None})
    return rows


def main() -> int:
    findings = {"handshake_ok": False, "tool_names": [], "calls": [], "async_path_verified": False}

    print(f"launching: {PYTHON} {SERVER}")
    print(f"cwd      : {PROJECT_DIR}")
    print(f"env keys : {sorted(LAUNCH_ENV)}")
    proc = subprocess.Popen(
        [str(PYTHON), str(SERVER)],
        cwd=PROJECT_DIR,
        env=LAUNCH_ENV,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    client = StdioClient(proc)
    try:
        # ---- 1. handshake -------------------------------------------------
        init = client.request("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "opendde-mcp-verifier", "version": "1.0"},
        }, timeout=120.0)
        print("\n[initialize] serverInfo:", json.dumps(init.get("serverInfo"), indent=2))
        print("[initialize] protocolVersion:", init.get("protocolVersion"))
        client.notify("notifications/initialized", {})
        findings["handshake_ok"] = True

        # ---- 2. tools/list ------------------------------------------------
        listing = client.request("tools/list", {}, timeout=60.0)
        tools = listing["tools"]
        names = [t["name"] for t in tools]
        findings["tool_names"] = names
        print(f"\n[tools/list] {len(tools)} tools:")
        for name in names:
            print("   -", name)
        assert len(tools) == EXPECTED_TOOLS, f"expected {EXPECTED_TOOLS} tools, got {len(tools)}"

        # enum parameters must advertise their values
        schema_problems = []
        for tool in tools:
            props = tool.get("inputSchema", {}).get("properties", {})
            for param in ("model_name", "use_msa", "use_template", "use_rna_msa",
                          "use_tfg_guidance", "enable_tf32", "dtype", "device", "mode", "status"):
                if param in props:
                    blob = json.dumps(props[param])
                    if '"enum"' not in blob and '"anyOf"' not in blob and '"$ref"' not in blob:
                        schema_problems.append(f"{tool['name']}.{param}")
        print("\n[schema] enum-typed params without advertised values:",
              schema_problems or "none")
        findings["schema_problems"] = schema_problems

        # ---- 3. CPU tools/call: structure_to_json -------------------------
        cpu_out = OUT_ROOT / "uc6_json"
        t0 = time.time()
        result = client.request("tools/call", {
            "name": "structure_to_json",
            "arguments": {
                "input_file": str(MCP_DIR / "examples/data/structures_cofold/7pzb.pdb"),
                "out_dir": str(cpu_out),
            },
        }, timeout=600.0)
        elapsed = time.time() - t0
        payload = tool_payload(result)
        print(f"\n[tools/call structure_to_json] {elapsed:.1f}s ->", json.dumps(payload)[:400])
        files = report_files(payload.get("result", {}).get("output_files", []))
        print("[files]", json.dumps(files, indent=2))
        assert payload.get("status") == "success", payload
        assert files and all(f["exists"] for f in files), files
        findings["calls"].append({
            "tool": "structure_to_json",
            "input": "examples/data/structures_cofold/7pzb.pdb",
            "wall_seconds": round(elapsed, 1), "files": files,
        })

        # ---- 4. GPU tools/call: predict_cofold_structure ------------------
        gpu_out = OUT_ROOT / "uc1_cofold"
        t0 = time.time()
        result = client.request("tools/call", {
            "name": "predict_cofold_structure",
            "arguments": {
                "input_file": str(MCP_DIR / "examples/data/cofold/protein_200.json"),
                "out_dir": str(gpu_out),
                "model_name": "opendde_v2",
                "sample": 1, "step": 25, "cycle": 10,
                "use_msa": "false", "use_template": "false", "use_rna_msa": "false",
            },
        }, timeout=1800.0)
        elapsed = time.time() - t0
        payload = tool_payload(result)
        print(f"\n[tools/call predict_cofold_structure] {elapsed:.1f}s ->",
              json.dumps(payload)[:600])
        inner = payload.get("result", {})
        files = report_files(inner.get("output_files", []))
        print("[files]", json.dumps(files, indent=2))
        print("[metadata]", json.dumps(inner.get("metadata", {}), indent=2))
        assert payload.get("status") == "success", payload
        cifs = [f for f in files if f["path"].endswith(".cif") and f["exists"]]
        assert cifs, f"no .cif written: {files}"
        findings["calls"].append({
            "tool": "predict_cofold_structure",
            "input": "examples/data/cofold/protein_200.json (opendde_v2, sample 1, step 25, cycle 10)",
            "wall_seconds": round(elapsed, 1), "files": files,
            "metadata": inner.get("metadata", {}),
        })

        # ---- 5. async path: submit_cofold_prediction ----------------------
        async_out = OUT_ROOT / "uc1_cofold_async"
        t0 = time.time()
        submitted = tool_payload(client.request("tools/call", {
            "name": "submit_cofold_prediction",
            "arguments": {
                "input_file": str(MCP_DIR / "examples/data/cofold/protein_200.json"),
                "out_dir": str(async_out),
                "model_name": "opendde_v2",
                "sample": 1, "step": 25, "cycle": 10,
                "use_msa": "false", "use_template": "false", "use_rna_msa": "false",
                "job_name": "verify_async_cofold",
            },
        }, timeout=120.0))
        print("\n[tools/call submit_cofold_prediction] ->", json.dumps(submitted))
        job_id = submitted.get("job_id") or submitted.get("result", {}).get("job_id")
        assert job_id, submitted

        status = {}
        while time.time() - t0 < 1800:
            time.sleep(10)
            status = tool_payload(client.request(
                "tools/call", {"name": "get_job_status", "arguments": {"job_id": job_id}},
                timeout=120.0))
            state = status.get("job_status")
            print(f"   [get_job_status {job_id}] {state} ({time.time()-t0:.0f}s)")
            if state not in ("pending", "running"):
                break
        elapsed = time.time() - t0

        job_result = tool_payload(client.request(
            "tools/call", {"name": "get_job_result", "arguments": {"job_id": job_id}},
            timeout=120.0))
        print("[get_job_result]", json.dumps(job_result)[:700])
        assert status.get("job_status") == "completed", status
        assert job_result.get("status") == "success", job_result
        inner = job_result.get("result", {})
        files = report_files(inner.get("output_files", []))
        print("[files]", json.dumps(files, indent=2))
        assert any(f["path"].endswith(".cif") and f["exists"] for f in files), files

        job_dir = MCP_DIR / "jobs" / job_id
        job_dir_files = sorted(str(p.relative_to(job_dir)) for p in job_dir.rglob("*") if p.is_file())
        print(f"[job dir] {job_dir}: {job_dir_files}")
        assert "metadata.json" in job_dir_files and "result.json" in job_dir_files and "job.log" in job_dir_files

        log = tool_payload(client.request(
            "tools/call", {"name": "get_job_log", "arguments": {"job_id": job_id, "tail": 5}},
            timeout=60.0))
        print("[get_job_log tail=5]", json.dumps(log.get("lines", []), indent=2)[:800])

        listed = tool_payload(client.request(
            "tools/call", {"name": "list_jobs", "arguments": {"status": "completed"}},
            timeout=60.0))
        print(f"[list_jobs completed] count={listed.get('count')}")

        findings["async_path_verified"] = True
        findings["calls"].append({
            "tool": "submit_cofold_prediction + get_job_status + get_job_result",
            "input": "examples/data/cofold/protein_200.json (opendde_v2, sample 1, step 25, cycle 10)",
            "wall_seconds": round(elapsed, 1), "files": files,
            "job_id": job_id, "job_dir": str(job_dir), "job_dir_files": job_dir_files,
        })

        print("\n=== ALL CHECKS PASSED ===")
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        stderr = proc.stderr.read()
        print("\n[server stderr tail]")
        print("\n".join(stderr.splitlines()[-40:]))

    Path(MCP_DIR / "reports").mkdir(parents=True, exist_ok=True)
    out = MCP_DIR / "reports" / "mcp_stdio_verification.json"
    out.write_text(json.dumps(findings, indent=2))
    print(f"\nfindings written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
