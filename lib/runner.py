"""Invoke the Claude Code CLI headlessly and stream its output to logs.

A single call == one agent "turn" (one `claude -p ...` invocation that runs the
agent to completion and then exits).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import common

# Markers that indicate the API key is out of money / unusable, as opposed to a
# normal model error we can retry.
_FATAL_MARKERS = (
    "credit balance is too low",
    "insufficient credit",
    "billing",
    "payment",
    "quota",
    "authentication_error",
    "invalid x-api-key",
    "invalid api key",
    "permission_error",
    "your account",
)


def find_claude() -> str:
    found = shutil.which("claude")
    if found:
        return found
    # Common npm global locations when PATH is minimal (non-login shells).
    for cand in (
        "/opt/homebrew/bin/claude",
        "/usr/local/bin/claude",
        str(Path.home() / ".npm-global/bin/claude"),
        "/opt/homebrew/lib/node_modules/.bin/claude",
    ):
        if Path(cand).exists():
            return cand
    raise FileNotFoundError(
        "Could not find the `claude` CLI. Run ./setup.sh to install Claude Code."
    )


@dataclass
class TurnResult:
    ok: bool = False
    fatal: bool = False          # looks like billing/auth death -> stop everything
    subtype: str = ""
    cost_usd: float = 0.0
    final_text: str = ""
    error_text: str = ""
    events: int = 0
    extra: dict = field(default_factory=dict)


def _summarize_input(inp) -> str:
    if not isinstance(inp, dict):
        return ""
    for key in ("command", "file_path", "path", "url", "pattern", "description"):
        if key in inp and isinstance(inp[key], str):
            s = inp[key].replace("\n", " ")
            return s[:160]
    try:
        return json.dumps(inp)[:160]
    except Exception:
        return ""


def run_turn(
    cfg: dict,
    *,
    role: str,                      # "ic" or "pm"
    prompt: str,
    session_id: str,
    resume: bool,
    cwd: str,
    max_turns: int,
    add_dirs: list[str] | None = None,
    mcp_config: str | None = None,
    pretty_log: Path | None = None,
) -> TurnResult:
    """Run one claude turn. Streams stream-json: raw -> <role>.jsonl, condensed
    human-readable -> <role>.log (and stdout)."""
    claude = find_claude()
    args = [
        claude,
        "-p",
        prompt,
        "--output-format",
        "stream-json",
        "--verbose",
        "--model",
        cfg["MODEL"],
        "--max-turns",
        str(max_turns),
        "--dangerously-skip-permissions",
    ]
    if resume:
        args += ["--resume", session_id]
    else:
        args += ["--session-id", session_id]
    for d in add_dirs or []:
        args += ["--add-dir", d]
    if mcp_config:
        args += ["--mcp-config", mcp_config]

    logs = common.logs_dir(cfg)
    raw_path = logs / f"{role}.jsonl"
    pretty_log = pretty_log or (logs / f"{role}.log")
    feed_path = logs / "feed.log"  # combined IC + PM chronological feed

    res = TurnResult()
    env = common.child_env(cfg)

    def emit(line: str) -> None:
        stamp = f"[{common.ts()}] [{role.upper()}] {line}"
        print(stamp, flush=True)
        with pretty_log.open("a") as f:
            f.write(stamp + "\n")
        with feed_path.open("a") as f:
            f.write(stamp + "\n")

    emit(f"=== turn start (resume={resume}, session={session_id[:8]}) ===")
    try:
        proc = subprocess.Popen(
            args,
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
    except Exception as e:  # noqa: BLE001
        res.error_text = f"failed to launch claude: {e}"
        emit(res.error_text)
        return res

    raw_f = raw_path.open("a")
    try:
        for line in proc.stdout:  # type: ignore[union-attr]
            raw_f.write(line)
            line = line.strip()
            if not line:
                continue
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                continue
            res.events += 1
            etype = evt.get("type")
            if etype == "assistant":
                for block in evt.get("message", {}).get("content", []):
                    btype = block.get("type")
                    if btype == "text":
                        txt = (block.get("text") or "").strip()
                        if txt:
                            res.final_text = txt
                            emit("💬 " + txt[:800])
                    elif btype == "thinking":
                        thought = (block.get("thinking") or "").strip().replace("\n", " ")
                        if thought:
                            emit("🧠 " + thought[:300])
                    elif btype == "tool_use":
                        emit(f"🔧 {block.get('name')}: {_summarize_input(block.get('input'))}")
            elif etype == "result":
                res.subtype = evt.get("subtype", "")
                res.cost_usd = float(evt.get("total_cost_usd") or 0.0)
                res.ok = not evt.get("is_error", False) and res.subtype == "success"
                if evt.get("result"):
                    res.final_text = str(evt.get("result"))[:2000]
                emit(f"⏹ result: subtype={res.subtype} ok={res.ok} cost=${res.cost_usd:.4f}")
    finally:
        proc.wait()
        raw_f.close()

    stderr = (proc.stderr.read() if proc.stderr else "") or ""
    if proc.returncode != 0 and not res.subtype:
        res.error_text = stderr.strip()[:2000]
        emit(f"⚠ claude exited {proc.returncode}: {res.error_text[:300]}")

    haystack = (res.error_text + " " + res.final_text + " " + stderr).lower()
    if any(m in haystack for m in _FATAL_MARKERS):
        res.fatal = True
        emit("🛑 detected fatal billing/auth condition")

    emit(f"=== turn end (ok={res.ok}, fatal={res.fatal}, cost=${res.cost_usd:.4f}) ===")
    return res
