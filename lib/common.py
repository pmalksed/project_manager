"""Shared helpers: config loading, path resolution, logging."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _strip_quotes(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
        return v[1:-1]
    return v


def load_config(path: Path | None = None) -> dict:
    """Parse the simple KEY=VALUE config.env file."""
    path = path or (ROOT / "config.env")
    if not path.exists():
        sys.exit(
            f"[config] {path} not found. Copy config.env.example to config.env "
            f"and fill it in (or run ./setup.sh)."
        )
    cfg: dict[str, str] = {}
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        cfg[key.strip()] = _strip_quotes(val)

    defaults = {
        "INSTRUCTIONS_FILE": "instructions.txt",
        "CHECKLIST_FILE": "checklist.txt",
        "MODEL": "claude-opus-4-8",
        "PM_INTERVAL_MINUTES": "15",
        "IC_IDLE_POLICY": "auto",
        "IC_MAX_TURNS": "2000",
        "PM_MAX_TURNS": "120",
        "APP_URL": "http://localhost:5173",
        "MAX_CONSECUTIVE_FAILURES": "4",
        "CAFFEINATE": "1",
    }
    for k, v in defaults.items():
        cfg.setdefault(k, v)

    if not cfg.get("ANTHROPIC_API_KEY"):
        sys.exit("[config] ANTHROPIC_API_KEY is empty in config.env.")
    if not cfg.get("PROJECT_DIR"):
        sys.exit("[config] PROJECT_DIR is empty in config.env.")
    cfg["PROJECT_DIR"] = str(Path(cfg["PROJECT_DIR"]).expanduser().resolve())
    if not Path(cfg["PROJECT_DIR"]).is_dir():
        sys.exit(f"[config] PROJECT_DIR does not exist: {cfg['PROJECT_DIR']}")
    return cfg


def project_name(cfg: dict) -> str:
    return Path(cfg["PROJECT_DIR"]).name


def run_dir(cfg: dict) -> Path:
    d = ROOT / "runs" / project_name(cfg)
    (d / "logs").mkdir(parents=True, exist_ok=True)
    (d / "state").mkdir(parents=True, exist_ok=True)
    return d


def state_dir(cfg: dict) -> Path:
    return run_dir(cfg) / "state"


def logs_dir(cfg: dict) -> Path:
    return run_dir(cfg) / "logs"


def serve_contract_path(cfg: dict) -> Path:
    """File the IC writes to tell the harness how to serve the app."""
    return Path(cfg["PROJECT_DIR"]) / ".pm_harness" / "serve.json"


def ts() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def log(scope: str, msg: str) -> None:
    print(f"[{ts()}] [{scope}] {msg}", flush=True)


def child_env(cfg: dict) -> dict:
    """Environment for spawned claude processes: force the configured API key."""
    env = os.environ.copy()
    env["ANTHROPIC_API_KEY"] = cfg["ANTHROPIC_API_KEY"]
    # Make sure we don't accidentally bill a logged-in subscription / other auth.
    for k in ("ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN"):
        env.pop(k, None)
    return env
