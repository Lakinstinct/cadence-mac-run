#!/bin/bash
# walkthrough-full.sh  Every shortcut and click path from the Cadence README/SPEC (section 4 keys table), driven with real events.
# Env: OUT, APP (path to Cadence executable), C (cadence CLI), D (seeded home). Needs /tmp/sendkey /tmp/winlist.
set -u
S="$OUT/shots"; P="$OUT/proof.txt"; n=0; mkdir -p "$S"; K=/tmp/sendkey
shot(){ n=$((n+1)); screencapture -x "$S/$(printf %02d $n)-$1.png"; echo "  shot $n $1  windows: $(/tmp/winlist Cadence | wc -l)" >> "$P"; /tmp/winlist Cadence | sed 's/^/    /' >> "$P"; }
step(){ echo "== $*" >> "$P"; }
key(){ step "$*"; $K key "$@" >> "$P" 2>&1; }
MX=${MARK_X:-788}; MY=${MARK_Y:-14}

# ---- CLI (README "The CLI") ----
export CADENCE_HOME="$D"; CL="$OUT/cli.txt"
for c in "doctor" "today" "log Merged ACME-482913 retry fix @14:30" "plan add Draft the idempotency ADR" "today" "standup" "export proof --from 2026-10-01 --to 2026-10-31 -o $OUT/acme.cadence-proof.json"; do
  echo "\$ cadence $c" >> "$CL"; $C $c >> "$CL" 2>&1; echo "[exit $?]" >> "$CL"; done
$C today --json > "$OUT/cli-today.json" 2>&1

# ---- First run (empty store) ----
step "FIRST RUN: launch against an empty store"
FR=$(mktemp -d); (CADENCE_HOME="$FR" "$APP" > "$OUT/09-app-firstrun.log" 2>&1 &); sleep 8; shot firstrun-1
for i in 2 3 4 5 6; do step "first run: Cmd+Return (primary action) -> step $i"; $K key return cmd >> "$P" 2>&1; sleep 3; shot firstrun-$i; done
$K key return cmd >> "$P" 2>&1; sleep 3; shot firstrun-done
pkill -x Cadence; sleep 3

# ---- Seeded app ----
step "LAUNCH seeded"; (CADENCE_HOME="$D" "$APP" > "$OUT/09-app.log" 2>&1 &); sleep 8; shot launch
key d ctrl+opt; sleep 2; shot discreet-on
key d ctrl+opt; sleep 2; shot discreet-off
step "right-click menu-bar mark"; $K rclick $MX $MY >> "$P" 2>&1; sleep 2; shot mark-rightclick-menu; $K key esc >> "$P" 2>&1; sleep 1
step "click mark: panel"; $K click $MX $MY >> "$P" 2>&1; sleep 3; shot panel
step "panel: type a log line, Return"; $K type "Reviewed ACME-4821 retry PR for Sam @16:00" >> "$P" 2>&1; sleep 1; shot panel-typed; $K key return >> "$P" 2>&1; sleep 2; shot panel-logged
key down; sleep 1; key space; sleep 1; shot panel-task-ticked
key up; sleep 1
key return cmd; sleep 4; shot panel-action-sheet
step "sheet keys: D (done), M (move), X (drop) then esc"; $K key d >> "$P" 2>&1; sleep 1; $K key m >> "$P" 2>&1; sleep 1; shot sheet-after-d-m; $K key esc >> "$P" 2>&1; sleep 2; shot sheet-closed
key esc; sleep 1
step "click mark again then Cmd+O"; $K click $MX $MY >> "$P" 2>&1; sleep 2
key o cmd; sleep 4; shot main-window
for i in 1 2 3 4 5; do key $i cmd; sleep 3; shot section-$i; done
key left; sleep 2; shot window-prev-day
key right; sleep 2; shot window-next-day
key 2 cmd; sleep 2; key f cmd; sleep 2; $K type "ACME" >> "$P" 2>&1; sleep 2; shot log-search
key esc; sleep 1
key e cmd; sleep 3; shot export-proof
key comma cmd; sleep 4; shot settings
key 1 cmd; sleep 2

# ---- Capture bar keys ----
key l ctrl+opt; sleep 2; shot capturebar
$K type "Wrote ADR draft ACME-482913 2h #design @11:00" >> "$P" 2>&1; sleep 1; shot capturebar-chips
key tab; sleep 1; shot capturebar-tab; key tab shift; sleep 1
key return cmd; sleep 2; shot capturebar-saved-kept-open
$K type "second line" >> "$P" 2>&1; key delete; sleep 1; key up; sleep 1; shot capturebar-up-edit
key esc; sleep 2; shot capturebar-closed
key n ctrl+opt; sleep 2; shot quicknote; $K type "Idea: batch the retry metrics" >> "$P" 2>&1; $K key return >> "$P" 2>&1; sleep 3; shot quicknote-saved
step "end"; pgrep -x Cadence >/dev/null && echo "Cadence running at end" >> "$P" || echo "Cadence NOT running at end" >> "$P"
$C today > "$OUT/11-cli-today-after.txt" 2>&1
