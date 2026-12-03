#!/usr/bin/env python3
"""Probe whether a command speaks the Zed Agent Client Protocol (ACP) over stdio,
in the exact shape Hermes' `agent/copilot_acp_client.py` (the `copilot-acp` shim) expects.

It reproduces the shim's handshake order:
    initialize(protocolVersion=1) -> session/new {cwd, mcpServers:[]} -> session/prompt
streaming `session/update` notifications (agent_message_chunk / agent_thought_chunk) and
auto-DENYING `session/request_permission`, exactly like the shim does.

Exit 0 => ACP-compatible AND the prompt returned assistant text.
Non-zero => not compatible (or auth missing); stdout/stderr are printed for diagnosis.

Why run this separately: Hermes' `-z` collapses ACP failures into
"no final response was produced". This probe runs the CLI with your *real* environment
(it does NOT rewrite HOME like Hermes does), so:
  - probe fails here            -> the CLI itself isn't ACP-ready (login/args/protocol).
  - probe PASSES but bot fails  -> the failure is Hermes-specific, almost always the
                                   subprocess-HOME rewrite: add the CLI's own token-dir
                                   flag (e.g. `agy --gemini-dir <dir>`) to HERMES_COPILOT_ACP_ARGS.

Usage:
  python3 probe-acp-cli.py --cmd /abs/agy --acp-args "acp --stdio --gemini-dir /home/u/.gemini" --cwd /work
  python3 probe-acp-cli.py --cmd /abs/copilot --acp-args "--acp --stdio" --cwd /work
  python3 probe-acp-cli.py --cmd /abs/cli --acp-args "acp" --prompt "Reply with ACP_OK"
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import subprocess
import sys
import threading
import time


def main() -> int:
    ap = argparse.ArgumentParser(description="Probe an ACP stdio server for Hermes compatibility.")
    ap.add_argument("--cmd", required=True, help="absolute path to the CLI binary")
    ap.add_argument("--acp-args", default="acp --stdio",
                    help='space-separated args that start the ACP stdio server (default: "acp --stdio")')
    ap.add_argument("--cwd", default=os.getcwd(), help="working dir for the ACP session")
    ap.add_argument("--prompt", default="Reply with exactly: ACP_OK", help="test prompt")
    ap.add_argument("--timeout", type=float, default=120.0, help="seconds per request")
    a = ap.parse_args()

    args = a.acp_args.split()
    env = os.environ.copy()  # NOTE: inherits your real HOME — deliberately unlike Hermes.
    try:
        proc = subprocess.Popen([a.cmd, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, bufsize=1, cwd=a.cwd, env=env)
    except FileNotFoundError:
        print(f"FATAL: command not found: {a.cmd}", file=sys.stderr)
        return 2

    inbox: "queue.Queue[dict]" = queue.Queue()
    err_tail: list[str] = []

    def _reader() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                inbox.put(json.loads(line))
            except Exception:
                inbox.put({"__raw__": line})

    def _ereader() -> None:
        assert proc.stderr is not None
        for line in proc.stderr:
            err_tail.append(line.rstrip())

    threading.Thread(target=_reader, daemon=True).start()
    threading.Thread(target=_ereader, daemon=True).start()

    nid = [0]

    def req(method: str, params: dict, collect: list | None = None) -> dict | None:
        nid[0] += 1
        rid = nid[0]
        assert proc.stdin is not None
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params}) + "\n")
        proc.stdin.flush()
        deadline = time.time() + a.timeout
        while time.time() < deadline:
            if proc.poll() is not None:
                print(f"[process exited rc={proc.returncode}]", file=sys.stderr)
                break
            try:
                m = inbox.get(timeout=0.2)
            except queue.Empty:
                continue
            if "method" in m and "id" in m:  # server -> client request
                meth = m["method"]
                if meth == "session/update":
                    u = (m.get("params") or {}).get("update") or {}
                    if collect is not None:
                        collect.append((u.get("sessionUpdate"), (u.get("content") or {}).get("text", "")))
                    continue
                if meth == "session/request_permission":
                    result = {"outcome": {"outcome": "cancelled"}}
                    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": result}) + "\n")
                else:
                    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": m["id"],
                                                 "error": {"code": -32601, "message": "unsupported"}}) + "\n")
                proc.stdin.flush()
                continue
            if "method" in m and "id" not in m:  # notification
                u = (m.get("params") or {}).get("update") or {}
                if collect is not None:
                    collect.append((u.get("sessionUpdate"), (u.get("content") or {}).get("text", "")))
                continue
            if m.get("id") == rid:
                return m
        return None

    try:
        print("== initialize ==")
        r = req("initialize", {"protocolVersion": 1,
                               "clientCapabilities": {"fs": {"readTextFile": True, "writeTextFile": True}},
                               "clientInfo": {"name": "hermes-acp-probe", "title": "Hermes ACP probe", "version": "0.0.0"}})
        if not r or "error" in r:
            print("initialize FAILED:", json.dumps(r)[:400] if r else "no response", file=sys.stderr)
            return 1
        print("  protocolVersion:", (r.get("result") or {}).get("protocolVersion"),
              "agent:", ((r.get("result") or {}).get("agentInfo") or {}).get("name"))

        print("== session/new ==")
        r = req("session/new", {"cwd": a.cwd, "mcpServers": []})
        if not r or "error" in r:
            msg = (r or {}).get("error") or r
            print("session/new FAILED:", json.dumps(msg)[:400], file=sys.stderr)
                  file=sys.stderr)
            return 1
        sid = str((r.get("result") or {}).get("sessionId") or "")
        if not sid:
            print("session/new returned no sessionId:", json.dumps(r)[:300], file=sys.stderr)
            return 1
        print("  sessionId:", sid)

        print("== session/prompt ==")
        parts: list = []
        r = req("session/prompt", {"sessionId": sid,
                                   "prompt": [{"type": "text", "text": a.prompt}]}, collect=parts)
        if not r or "error" in r:
            print("session/prompt FAILED:", json.dumps(r)[:400] if r else "no response", file=sys.stderr)
            return 1
        text = "".join(t for k, t in parts if k == "agent_message_chunk")
        print("  stopReason:", (r.get("result") or {}).get("stopReason"))
        print("  assistant text:", repr(text[:300]))
        print("  update kinds:", [k for k, _ in parts][:20])
        if not text.strip():
            print("WARNING: connected but produced no agent_message_chunk text.", file=sys.stderr)
            return 1
        print("\nRESULT: ACP-COMPATIBLE ✓")
        return 0
    finally:
        try:
            proc.terminate()
        except Exception:
            pass
        tail = "\n".join(err_tail[-15:]).strip()
        if tail:
            print("\n== stderr tail ==\n" + tail, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())

