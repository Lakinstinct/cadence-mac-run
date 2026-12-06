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
run(){ echo "\$ cadence $*" >> "$CL"; "$C" "$@" >> "$CL" 2>&1; echo "[exit $?]" >> "$CL"; }
run doctor; run today
run log "Merged ACME-482913 retry fix @14:30"
run plan add "Draft the idempotency ADR"
run today; run standup
run export proof --from 2026-10-01 --to 2026-10-31 -o "$OUT/acme.cadence-proof.json"
$C today --json > "$OUT/cli-today.json" 2>&1

# ---- First run (empty store) ----
FOCUS(){ $K click 500 640 >> "$P" 2>&1; sleep 1; }
OPENMENU(){ $K rclick $MX $MY >> "$P" 2>&1; sleep 2; }
step "FIRST RUN: launch against an empty store, then right-click mark > Open Cadence"
FR=$(mktemp -d); (CADENCE_HOME="$FR" "$APP" > "$OUT/09-app-firstrun.log" 2>&1 &); sleep 8; shot firstrun-launch
OPENMENU; shot firstrun-menu; $K click 828 72 >> "$P" 2>&1; sleep 4; shot firstrun-open
for i in 2 3 4 5 6; do step "first run: focus click, Cmd+Return -> step $i"; FOCUS; $K key return cmd >> "$P" 2>&1; sleep 3; shot firstrun-$i; done
pkill -x Cadence; sleep 3

# ---- Seeded app ----
step "LAUNCH seeded"; (CADENCE_HOME="$D" "$APP" > "$OUT/09-app.log" 2>&1 &); sleep 8; shot launch
key d ctrl+opt; sleep 2; shot discreet-on
key d ctrl+opt; sleep 2; shot discreet-off
OPENMENU; shot mark-rightclick-menu; $K key esc >> "$P" 2>&1; sleep 2
step "click mark: panel (retry once if no window)"; $K click $MX $MY >> "$P" 2>&1; sleep 3
[ "$(/tmp/winlist Cadence | wc -l)" -ge 1 ] || { $K click $MX $MY >> "$P" 2>&1; sleep 3; }
shot panel
step "panel: type a log line, Return"; $K type "Reviewed ACME-4821 retry PR for Sam @16:00" >> "$P" 2>&1; sleep 1; shot panel-typed; $K key return >> "$P" 2>&1; sleep 2; shot panel-logged
key down; sleep 1; key space; sleep 1; shot panel-task-ticked
key up; sleep 1
key return cmd; sleep 4; shot panel-action-sheet
step "sheet keys: D, M, then esc"; $K key d >> "$P" 2>&1; sleep 1; $K key m >> "$P" 2>&1; sleep 1; shot sheet-after-d-m; $K key esc >> "$P" 2>&1; sleep 2; shot sheet-closed
key esc; sleep 1
step "open the main window: right-click mark > Open Cadence (menu item)"; OPENMENU; $K click 828 72 >> "$P" 2>&1; sleep 4; shot main-window
step "click each toolbar tab: Today Log Insights Proof (Recap is last: it froze the app in the previous run)"
n2=0; for x in 372 442 512 653; do n2=$((n2+1)); $K click $x 57 >> "$P" 2>&1; sleep 3; shot tab-click-$n2; done
step "focus click then Cmd+1,2,3,5"; FOCUS
for i in 1 2 3 5; do key $i cmd; sleep 3; shot cmd-$i; done
step "focus click then arrows"; FOCUS; key left; sleep 2; shot window-prev-day; key right; sleep 2; shot window-next-day
step "Log tab, Cmd+F search"; $K click 442 57 >> "$P" 2>&1; sleep 2; FOCUS; key f cmd; sleep 2; $K type "ACME" >> "$P" 2>&1; sleep 2; shot log-search; key esc; sleep 1
step "Proof via Cmd+E"; FOCUS; key e cmd; sleep 3; shot export-proof
step "click Inbox button"; $K click 953 57 >> "$P" 2>&1; sleep 3; shot inbox
step "click Settings gear"; $K click 993 57 >> "$P" 2>&1; sleep 3; shot settings-click
step "Cmd+, with focus"; FOCUS; key comma cmd; sleep 3; shot settings-cmd-comma
$K click 372 57 >> "$P" 2>&1; sleep 2

# ---- Capture bar keys ----
key l ctrl+opt; sleep 2; shot capturebar
$K type "Wrote ADR draft ACME-482913 2h #design @11:00" >> "$P" 2>&1; sleep 1; shot capturebar-chips
key tab; sleep 1; shot capturebar-tab; key tab shift; sleep 1
key return cmd; sleep 2; shot capturebar-saved-kept-open
$K type "second line" >> "$P" 2>&1; key delete; sleep 1; key up; sleep 1; shot capturebar-up-edit
key esc; sleep 2; shot capturebar-closed
key n ctrl+opt; sleep 2; shot quicknote; $K type "Idea: batch the retry metrics" >> "$P" 2>&1; $K key return >> "$P" 2>&1; sleep 3; shot quicknote-saved
step "RECAP last (Cmd+4), two shots 12 s apart to detect a freeze"; $K click 500 640 >> "$P" 2>&1; key 4 cmd; sleep 6; shot recap-a; sleep 12; shot recap-b
$K key right >> "$P" 2>&1; sleep 3; shot recap-right
step "end"; pgrep -x Cadence >/dev/null && echo "Cadence running at end" >> "$P" || echo "Cadence NOT running at end" >> "$P"
$C today > "$OUT/11-cli-today-after.txt" 2>&1
