#!/usr/bin/env python3
"""Re-verify the OpenDDE MCP after renaming the tool parameter `input` -> `input_file`.

Same launch conditions as tests/verify_mcp_stdio.py: cwd is the PROJECT dir, the
env carries only the registered block plus PATH/HOME, and os.environ is not
inherited. Checks the tool count and the parameter surface, then makes one real
CPU tools/call to prove argv construction still works.
"""

from __future__ import annotations

import json
import select
import subprocess
import sys
import time
from pathlib import Path

PROJECT_DIR = "/home/xux/Desktop/AgentMCP/NucleicMCP"
MCP_DIR = Path(PROJECT_DIR) / "tool-mcps" / "opendde_mcp"
EXPECTED_TOOLS = 15
EXPECTED_INPUT_TOOLS = 10

LAUNCH_ENV = {
    "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
    "HOME": "/home/xux",
    "PYTHONNOUSERSITE": "1",
    "OPENDDE_ROOT_DIR": str(MCP_DIR / "opendde_data"),
    "CUDA_VISIBLE_DEVICES": "0",
}


class StdioClient:
    def __init__(self, proc):
        self.proc = proc
        self._next_id = 0

    def _send(self, message):
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()

    def _read_line(self, timeout):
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

    def request(self, method, params, timeout=60.0):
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

    def notify(self, method, params):
        self._send({"jsonrpc": "2.0", "method": method, "params": params})


def tool_payload(result):
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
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


def main():
    proc = subprocess.Popen(
        [str(MCP_DIR / "env/bin/python"), str(MCP_DIR / "src/server.py")],
        cwd=PROJECT_DIR, env=LAUNCH_ENV,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, bufsize=1,
    )
    client = StdioClient(proc)
    try:
        init = client.request("initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "opendde-mcp-verifier", "version": "1.0"},
        }, timeout=120.0)
        print("[initialize] serverInfo:", json.dumps(init.get("serverInfo")))
        client.notify("notifications/initialized", {})

        tools = client.request("tools/list", {}, timeout=60.0)["tools"]
        print(f"\n[tools/list] {len(tools)} tools")
        assert len(tools) == EXPECTED_TOOLS, f"expected {EXPECTED_TOOLS}, got {len(tools)}"

        with_input_file, with_input = [], []
        print(f"\n{'tool':<42} {'input param':<12} required")
        for tool in tools:
            schema = tool.get("inputSchema", {})
            props = schema.get("properties", {})
            required = schema.get("required", [])
            has_new, has_old = "input_file" in props, "input" in props
            if has_new:
                with_input_file.append(tool["name"])
            if has_old:
                with_input.append(tool["name"])
            label = "input_file" if has_new else ("input" if has_old else "-")
            print(f"{tool['name']:<42} {label:<12} {required}")

        print(f"\ntools exposing input_file: {len(with_input_file)} -> {with_input_file}")
        print(f"tools exposing input      : {len(with_input)} -> {with_input}")
        assert with_input == [], f"these tools still expose `input`: {with_input}"
        assert len(with_input_file) == EXPECTED_INPUT_TOOLS, with_input_file
        for tool in tools:
            if tool["name"] in with_input_file:
                required = tool["inputSchema"].get("required", [])
                assert required == ["input_file", "out_dir"], (tool["name"], required)

        out_dir = MCP_DIR / "output" / "verify_rename" / "uc6_json"
        t0 = time.time()
        payload = tool_payload(client.request("tools/call", {
            "name": "structure_to_json",
            "arguments": {
                "input_file": str(MCP_DIR / "examples/data/structures_cofold/7pzb.pdb"),
                "out_dir": str(out_dir),
            },
        }, timeout=600.0))
        elapsed = time.time() - t0
        inner = payload.get("result", {})
        print(f"\n[tools/call structure_to_json] {elapsed:.1f}s status={payload.get('status')}")
        print("[argv]", json.dumps(inner.get("metadata", {}).get("command", []), indent=2))
        files = []
        for path in inner.get("output_files", []):
            p = Path(path)
            files.append({"path": str(p), "exists": p.is_file(),
                          "size_bytes": p.stat().st_size if p.is_file() else None})
        print("[files]", json.dumps(files, indent=2))
        assert payload.get("status") == "success", payload
        assert files and all(f["exists"] for f in files), files

        print("\n=== RENAME VERIFIED: 15 tools, 10 expose input_file, 0 expose input ===")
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
