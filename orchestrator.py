#!/usr/bin/env python3
"""project_manager orchestrator.

Single controller that:
  * launches and keeps the IC (builder) Claude Code session advancing,
  * schedules the PM (QA/manager) Claude Code session every N minutes,
  * keeps the app's dev server alive (via a contract file the IC writes),
  * watches the completion switch and shuts everything down cleanly,
  * stops the world if the API key dies (billing/auth) or too many turns fail.

The PM and IC are separate `claude` processes that share state through files in
runs/<project>/state.  See README.md for the architecture.
"""
from __future__ import annotations

import json
import signal
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from lib import common, runner

ROOT = common.ROOT


# --------------------------------------------------------------------------- #
# small file helpers
# --------------------------------------------------------------------------- #
def read_text(p: Path) -> str:
    try:
        return p.read_text()
    except FileNotFoundError:
        return ""


def write_json(p: Path, obj: dict) -> None:
    p.write_text(json.dumps(obj, indent=2))


def get_or_make_session_id(p: Path) -> str:
    if p.exists():
        return p.read_text().strip()
    sid = str(uuid.uuid4())
    p.write_text(sid)
    return sid


def render(template_path: Path, ctx: dict) -> str:
    text = template_path.read_text()
    for k, v in ctx.items():
        text = text.replace("{" + k + "}", str(v))
    return text


# --------------------------------------------------------------------------- #
# dev-server manager (keeps the app up so the PM can test it)
# --------------------------------------------------------------------------- #
class ServerManager(threading.Thread):
    def __init__(self, cfg: dict, stop_event: threading.Event):
        super().__init__(daemon=True)
        self.cfg = cfg
        self.stop_event = stop_event
        self.proc: subprocess.Popen | None = None
        self.current_cmd: str | None = None
        self.contract = common.serve_contract_path(cfg)
        self.log_path = common.logs_dir(cfg) / "appserver.log"

    def _read_contract(self) -> dict | None:
        try:
            data = json.loads(self.contract.read_text())
            if isinstance(data, dict) and data.get("start_cmd"):
                return data
        except Exception:
            return None
        return None

    def _alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def _launch(self, cmd: str) -> None:
        self._kill()
        common.log("server", f"starting dev server: {cmd}")
        logf = self.log_path.open("a")
        logf.write(f"\n\n===== {common.ts()} starting: {cmd} =====\n")
        logf.flush()
        self.proc = subprocess.Popen(
            ["bash", "-lc", cmd],
            cwd=self.cfg["PROJECT_DIR"],
            env=common.child_env(self.cfg),
            stdout=logf,
            stderr=subprocess.STDOUT,
            start_new_session=True,  # own process group -> survives turn churn
        )
        self.current_cmd = cmd

    def _kill(self) -> None:
        if self.proc and self.proc.poll() is None:
            try:
                import os

                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
            except Exception:
                self.proc.terminate()
        self.proc = None

    def run(self) -> None:
        backoff = 5
        while not self.stop_event.is_set():
            contract = self._read_contract()
            if contract:
                cmd = contract["start_cmd"]
                if cmd != self.current_cmd or not self._alive():
                    if cmd != self.current_cmd:
                        backoff = 5
                    self._launch(cmd)
                    time.sleep(backoff)
                    if not self._alive():
                        backoff = min(backoff * 2, 120)
            time.sleep(5)
        self._kill()


# --------------------------------------------------------------------------- #
# turn execution in background threads
# --------------------------------------------------------------------------- #
class TurnThread(threading.Thread):
    def __init__(self, name: str, fn):
        super().__init__(daemon=True, name=name)
        self.fn = fn
        self.result: runner.TurnResult | None = None

    def run(self) -> None:
        self.result = self.fn()


# --------------------------------------------------------------------------- #
# orchestrator
# --------------------------------------------------------------------------- #
class Orchestrator:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.state = common.state_dir(cfg)
        self.logs = common.logs_dir(cfg)
        self.interval = float(cfg["PM_INTERVAL_MINUTES"]) * 60.0
        self.policy = cfg["IC_IDLE_POLICY"].strip().lower()
        self.max_fail = int(cfg["MAX_CONSECUTIVE_FAILURES"])

        self.ic_session = get_or_make_session_id(self.state / "ic_session_id")
        self.pm_session = get_or_make_session_id(self.state / "pm_session_id")

        self.ic_started_flag = self.state / "ic_session_started"
        self.pm_started_flag = self.state / "pm_session_started"

        self.notes_file = self.state / "pm_to_ic.md"
        self.wake_flag = self.state / "pm_request_wake"
        self.complete_flag = self.state / "project_complete"
        self.stop_flag = self.state / "stop"

        self.ic_thread: TurnThread | None = None
        self.pm_thread: TurnThread | None = None
        self.last_pm = 0.0
        self.consec_fail = 0
        self.fatal = False
        self.stop_event = threading.Event()

        self.scripts = ROOT / "scripts"
        self.mcp = ROOT / "mcp" / "pm.mcp.json"

    # ---- prompt contexts ------------------------------------------------- #
    def _ctx(self) -> dict:
        return {
            "ROOT": str(ROOT),
            "PROJECT_DIR": self.cfg["PROJECT_DIR"],
            "INSTRUCTIONS_FILE": self.cfg["INSTRUCTIONS_FILE"],
            "CHECKLIST_FILE": self.cfg["CHECKLIST_FILE"],
            "APP_URL": self.cfg["APP_URL"],
            "PM_INTERVAL_MINUTES": self.cfg["PM_INTERVAL_MINUTES"],
            "SCRIPTS_DIR": str(self.scripts),
            "RUN_DIR": str(common.run_dir(self.cfg)),
            "STATE_DIR": str(self.state),
            "NOTES_FILE": str(self.notes_file),
            "SERVE_CONTRACT": str(common.serve_contract_path(self.cfg)),
            "PM_INSTRUCTIONS": str(ROOT / "pm_instructions.txt"),
        }

    # ---- IC -------------------------------------------------------------- #
    def _ic_prompt(self, resume: bool) -> str:
        ctx = self._ctx()
        if not resume:
            return render(ROOT / "prompts" / "ic_initial.md", ctx)
        notes = read_text(self.notes_file).strip()
        if notes:
            # consume the notes so the IC doesn't see them twice
            self.notes_file.write_text("")
            ctx["PM_NOTES"] = notes
        else:
            ctx["PM_NOTES"] = "(no new notes from the PM this time.)"
        return render(ROOT / "prompts" / "ic_continue.md", ctx)

    def _start_ic(self) -> None:
        resume = self.ic_started_flag.exists()
        prompt = self._ic_prompt(resume)

        def fn():
            return runner.run_turn(
                self.cfg,
                role="ic",
                prompt=prompt,
                session_id=self.ic_session,
                resume=resume,
                cwd=self.cfg["PROJECT_DIR"],
                max_turns=int(self.cfg["IC_MAX_TURNS"]),
            )

        self.ic_thread = TurnThread("ic", fn)
        self.ic_thread.start()
        self.ic_started_flag.touch()
        if self.wake_flag.exists():
            self.wake_flag.unlink()
        self._write_status("ic", "running")

    # ---- PM -------------------------------------------------------------- #
    def _pm_prompt(self, resume: bool) -> str:
        ctx = self._ctx()
        name = "pm_checkin.md" if resume else "pm_briefing.md"
        return render(ROOT / "prompts" / name, ctx)

    def _start_pm(self) -> None:
        resume = self.pm_started_flag.exists()
        prompt = self._pm_prompt(resume)
        mcp = str(self.mcp) if self.mcp.exists() else None

        def fn():
            return runner.run_turn(
                self.cfg,
                role="pm",
                prompt=prompt,
                session_id=self.pm_session,
                resume=resume,
                cwd=str(ROOT),
                max_turns=int(self.cfg["PM_MAX_TURNS"]),
                add_dirs=[self.cfg["PROJECT_DIR"]],
                mcp_config=mcp,
            )

        self.pm_thread = TurnThread("pm", fn)
        self.pm_thread.start()
        self.pm_started_flag.touch()
        self.last_pm = time.time()

    # ---- status bookkeeping --------------------------------------------- #
    def _write_status(self, role: str, state: str, result: runner.TurnResult | None = None) -> None:
        path = self.state / f"{role}_status.json"
        obj = {"role": role, "state": state, "updated": common.ts()}
        if result is not None:
            obj.update(
                {
                    "last_ok": result.ok,
                    "last_subtype": result.subtype,
                    "last_cost_usd": round(result.cost_usd, 4),
                    "last_final_text": result.final_text[:1000],
                }
            )
        # preserve cumulative cost
        try:
            prev = json.loads(path.read_text())
            obj["total_cost_usd"] = round(
                float(prev.get("total_cost_usd", 0.0))
                + (result.cost_usd if result else 0.0),
                4,
            )
        except Exception:
            obj["total_cost_usd"] = round(result.cost_usd if result else 0.0, 4)
        write_json(path, obj)

    def _handle_finished_turn(self, role: str, result: runner.TurnResult | None) -> None:
        if result is None:
            return
        self._write_status(role, "idle", result)
        if result.fatal:
            self.fatal = True
            common.log("orch", f"{role} hit a fatal billing/auth condition -> stopping")
        if result.ok:
            self.consec_fail = 0
        else:
            self.consec_fail += 1
            common.log("orch", f"{role} turn not ok ({result.subtype}); consec_fail={self.consec_fail}")

    # ---- main loop ------------------------------------------------------- #
    def should_stop(self) -> str | None:
        if self.complete_flag.exists():
            return "project marked complete by the PM"
        if self.stop_flag.exists():
            return "manual stop flag present"
        if self.fatal:
            return "fatal billing/auth condition"
        if self.consec_fail >= self.max_fail:
            return f"{self.consec_fail} consecutive failed turns (key may be out of credit)"
        return None

    def loop(self) -> None:
        # Clear a stale stop flag from a previous run so a restart actually runs.
        if self.stop_flag.exists():
            self.stop_flag.unlink()
        common.log("orch", f"project={common.project_name(self.cfg)} policy={self.policy} interval={self.interval/60:.0f}m")
        common.log("orch", f"IC session={self.ic_session[:8]} PM session={self.pm_session[:8]}")

        server = ServerManager(self.cfg, self.stop_event)
        server.start()

        # kick the IC off immediately
        self._start_ic()

        while True:
            reason = self.should_stop()
            if reason:
                common.log("orch", f"shutting down: {reason}")
                break

            # ---- IC lifecycle ----
            if self.ic_thread is not None and not self.ic_thread.is_alive():
                self._handle_finished_turn("ic", self.ic_thread.result)
                self.ic_thread = None

            if self.ic_thread is None and not self.fatal:
                if self.policy == "auto":
                    self._start_ic()
                elif self.policy == "pm" and self.wake_flag.exists():
                    common.log("orch", "PM requested wake -> resuming IC")
                    self._start_ic()
                # else: idle, waiting for the PM to wake it

            # ---- PM lifecycle ----
            if self.pm_thread is not None and not self.pm_thread.is_alive():
                self._handle_finished_turn("pm", self.pm_thread.result)
                self.pm_thread = None

            due = (time.time() - self.last_pm) >= self.interval
            if self.pm_thread is None and (due or self.last_pm == 0.0):
                common.log("orch", "starting PM check-in")
                self._start_pm()

            time.sleep(3)

        self._shutdown()

    def _shutdown(self) -> None:
        self.stop_event.set()
        for t in (self.ic_thread, self.pm_thread):
            if t and t.is_alive():
                common.log("orch", f"waiting up to 60s for {t.name} turn to finish...")
                t.join(timeout=60)
        common.log("orch", "stopped.")


def main() -> None:
    cfg = common.load_config()
    orch = Orchestrator(cfg)

    def handle_sig(signum, frame):  # noqa: ANN001
        common.log("orch", f"received signal {signum}; creating stop flag")
        orch.stop_flag.touch()

    signal.signal(signal.SIGINT, handle_sig)
    signal.signal(signal.SIGTERM, handle_sig)
    try:
        orch.loop()
    except KeyboardInterrupt:
        orch._shutdown()
        sys.exit(0)


if __name__ == "__main__":
    main()
