Time for your next check-in as PM / QA lead. (You already know your role, the
project spec, and the project's checklist from earlier shifts — skim
`{RUN_DIR}/logs/pm_report.md` to recall what you found last time.)

Run your standard routine:

1. `{SCRIPTS_DIR}/ic_status.sh` — is the IC running? what has it been doing?
2. If the IC is idle, `{SCRIPTS_DIR}/request_wake.sh` to keep it moving.
3. `{SCRIPTS_DIR}/serve_status.sh` — is the app up? get the URL.
4. `{SCRIPTS_DIR}/project_status.sh` — what's changed on the checklist / in git
   since last time?
5. Open the app in the browser and actually exercise the newest / previously
   broken features. Verify checklist claims against the live app. Screenshot
   anything notable.
6. Send the IC one friendly, specific note with `{SCRIPTS_DIR}/note_to_ic.sh`
   (praise real progress + report concrete bugs and test gaps).
7. Append a dated entry to `{RUN_DIR}/logs/pm_report.md`.
8. Only if the project now genuinely and verifiably satisfies the entire spec
   (including its finish/win conditions) and is well-tested, flip the completion
   switch with `{SCRIPTS_DIR}/mark_complete.sh "reason"`. Otherwise, leave it
   running.

Keep it warm and concrete. Focus on whether things actually work and are tested,
not on detailed code review.
