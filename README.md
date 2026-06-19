# project_manager

A project-agnostic scaffold that runs two cooperating **Claude Code** agents to
build a software project autonomously, around the clock:

- **IC** (Individual Contributor): a Claude Code instance that builds the project
  directly in your project directory.
- **PM** (Project Manager / QA lead): a Claude Code instance that wakes up on a
  schedule (default every 15 min), checks the IC's progress, **opens the running
  app in a real browser and verifies features actually work**, points out bugs
  and test gaps, encourages the IC, wakes it back up if it has stopped, and flips
  a **completion switch** when the project is genuinely done.

Both agents run **Claude Opus 4.8**, are fully empowered to run any shell
command, and bill to a **single Anthropic API key**. The system runs in
perpetuity until the PM marks the project complete, the key runs out of credit,
or you stop it.

> ⚠️ Read the **[Security](#security--read-before-you-run-anything)** section
> first. Both agents run with `--dangerously-skip-permissions` (no approval
> prompts), so they can run *any* command your account can. Treat this like
> handing a stranger a terminal on your machine.

---

## Quick start

```bash
cd /Users/adamyedidia/project_manager

# 1. Install Node.js + Claude Code CLI + a Chromium for the PM's browser.
./setup.sh

# 2. Harden the machine (see Security section), then edit config.env:
#    - ANTHROPIC_API_KEY  (a fresh, capped key)
#    - PROJECT_DIR        (e.g. /Users/adamyedidia/minions)
$EDITOR config.env

# 3. Go.
./start.sh          # runs in foreground; or: nohup ./start.sh & 

# To stop:
./stop.sh
```

Watch the agents think and work with the live feed:

```bash
./feed.sh              # combined IC + PM feed: thoughts 💬, reasoning 🧠, actions 🔧, results
./feed.sh --thoughts   # just the high-level narration + reasoning (no action spam)
```

Live logs land in `runs/<project>/logs/`:
- `feed.log`              – combined chronological feed of both agents (what `feed.sh` tails)
- `ic.log` / `ic.jsonl`   – the builder's activity (pretty / raw)
- `pm.log` / `pm.jsonl`   – the reviewer's activity (pretty / raw)
- `pm_report.md`          – the PM's running QA report
- `appserver.log`         – the app's dev-server output

In the pretty logs and feed: `💬` = the agent's high-level narration (its
"out-loud" message, like foreground chat text), `🧠` = condensed reasoning,
`🔧` = a tool/command it ran, `⏹` = end-of-turn result + cost.

---

## How it works

```
                ┌─────────────────────────────────────────────┐
                │            orchestrator.py (Python)          │
                │  single controller; never calls the model    │
                └───────┬───────────────┬───────────────┬──────┘
                        │               │               │
              keeps alive│      schedules│        manages│
                        ▼               ▼               ▼
                 ┌────────────┐  ┌────────────┐  ┌──────────────┐
                 │  IC turn   │  │  PM turn   │  │ dev server   │
                 │ claude -p  │  │ claude -p  │  │ (app under   │
                 │  (builds)  │  │ +Playwright│  │  test)       │
                 └─────┬──────┘  └─────┬──────┘  └──────────────┘
                       │ files          │ files
                       ▼                ▼
                 runs/<project>/state/  (shared mailbox + flags)
```

- The **orchestrator** is the only thing that launches `claude`. It:
  - kicks off the IC and keeps it advancing (`IC_IDLE_POLICY=auto`), or only
    advances it when the PM asks (`IC_IDLE_POLICY=pm`);
  - launches a PM check-in every `PM_INTERVAL_MINUTES`;
  - keeps the app's dev server running so the PM always has something to test;
  - shuts everything down on the completion switch, a fatal billing/auth error,
    or too many consecutive failed turns.
- A **turn** is one `claude -p` invocation that runs the agent to completion and
  exits. Sessions are resumed with a fixed `--session-id`, so each agent keeps
  its full memory across turns.
- The PM and IC never talk to each other directly. They communicate through
  files in `runs/<project>/state/` (the PM writes notes; the orchestrator
  delivers them at the top of the IC's next turn).

### The dev-server contract

So the PM can test the live app, the IC declares how to run it by writing:

```
$PROJECT_DIR/.pm_harness/serve.json
```
```json
{
  "start_cmd": "npm --prefix frontend run dev -- --port 5173 --host",
  "url": "http://localhost:5173",
  "health_path": "/"
}
```

The orchestrator runs `start_cmd` in its own process group (so it survives the
IC's turn churn), restarts it if it dies, and the PM tests it at `url`. The IC is
told to maintain this file; until it exists, the PM simply notes that the app
isn't servable yet.

### The completion switch

The PM flips it by running `scripts/mark_complete.sh "reason"`, which writes
`runs/<project>/state/project_complete`. The orchestrator sees that file and
shuts the whole system down cleanly. The PM is instructed to only do this when
the project verifiably satisfies its entire spec (including its win/finish
conditions) and is well-tested.

### Running out of money / auth failure

When the key runs dry (or auth breaks), `claude` turns start failing. The runner
flags fatal billing/auth markers, and the orchestrator stops after the first
fatal signal or after `MAX_CONSECUTIVE_FAILURES` consecutive failed turns. Set a
hard spending cap on the key in the Anthropic console as your real backstop.

---

## Configuration

All knobs live in `config.env` (copied from `config.env.example`). Key ones:

| Variable | Meaning |
| --- | --- |
| `ANTHROPIC_API_KEY` | The single fresh key both agents bill to. |
| `PROJECT_DIR` | The project skeleton the IC builds in. |
| `INSTRUCTIONS_FILE` / `CHECKLIST_FILE` | Spec + checklist, relative to `PROJECT_DIR`. |
| `MODEL` | `claude-opus-4-8` for both agents. |
| `PM_INTERVAL_MINUTES` | How often the PM checks in (default 15). |
| `IC_IDLE_POLICY` | `auto` (keep building continuously) or `pm` (only the PM wakes the IC). |
| `APP_URL` | Fallback URL the PM tests (overridden by `serve.json`). |
| `MAX_CONSECUTIVE_FAILURES` | Stop after this many failed turns. |
| `CAFFEINATE` | Keep the Mac awake while running. |

---

## Files

```
project_manager/
├── README.md                 # this file
├── config.env.example        # config template (copy to config.env)
├── pm_instructions.txt        # the PM's role/persona (you provided this)
├── setup.sh                  # install Node + Claude Code + Playwright Chromium
├── start.sh                  # launch the orchestrator (optionally caffeinated)
├── stop.sh                   # graceful stop
├── orchestrator.py           # the single controller
├── lib/
│   ├── common.py             # config + paths + logging
│   └── runner.py             # invoke claude headless, stream logs
├── prompts/
│   ├── ic_initial.md         # IC first-turn briefing
│   ├── ic_continue.md        # IC resume prompt (+ PM notes)
│   ├── pm_briefing.md        # PM first-shift briefing
│   └── pm_checkin.md         # PM recurring check-in
├── scripts/                  # tools the PM runs during its turn
│   ├── ic_status.sh          # is the IC running? recent activity
│   ├── serve_status.sh       # is the app up? what URL?
│   ├── project_status.sh     # checklist + git history
│   ├── note_to_ic.sh         # send feedback to the IC
│   ├── request_wake.sh       # wake the IC if idle
│   └── mark_complete.sh      # THE completion switch
├── mcp/
│   └── pm.mcp.json           # Playwright MCP (PM's browser)
└── runs/<project>/           # runtime state + logs (gitignored)
```
