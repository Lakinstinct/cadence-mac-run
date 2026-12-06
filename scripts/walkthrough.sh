#!/bin/bash
# walkthrough.sh  Drives the Cadence macOS app through its screens with real key presses and a menu-bar click.
# Env: OUT (proof dir), CADENCE_HOME. Needs /tmp/sendkey and /tmp/winlist (compiled from scripts/*.swift).
set -u
S="$OUT/shots"; P="$OUT/proof.txt"; n=0; mkdir -p "$S"
K=/tmp/sendkey
shot(){ n=$((n+1)); screencapture -x "$S/$(printf %02d $n)-$1.png"; echo "  shot $n $1  windows: $(/tmp/winlist Cadence | wc -l)" >> "$P"; /tmp/winlist Cadence | sed 's/^/    /' >> "$P"; }
step(){ echo "== $*" >> "$P"; }
step "launch"; sleep 2; shot launch
step "Ctrl+Opt+D (discreet on)"; $K key d ctrl+opt >> "$P" 2>&1; sleep 2; shot discreet-on
step "Ctrl+Opt+D (discreet off)"; $K key d ctrl+opt >> "$P" 2>&1; sleep 2; shot discreet-off
step "click menu-bar mark at ${MARK_X:-788},${MARK_Y:-14}"; $K click "${MARK_X:-788}" "${MARK_Y:-14}" >> "$P" 2>&1; sleep 3; shot panel-after-mark-click
step "Cmd+O in panel (Open Cadence)"; $K key o cmd >> "$P" 2>&1; sleep 4; shot main-window
for i in 1 2 3 4 5; do step "Cmd+$i"; $K key $i cmd >> "$P" 2>&1; sleep 3; shot section-$i; done
step "Cmd+F (search the log)"; $K key f cmd >> "$P" 2>&1; sleep 3; shot search
step "Cmd+E (export proof)"; $K key e cmd >> "$P" 2>&1; sleep 3; shot export-proof
step "Cmd+, (settings)"; $K key comma cmd >> "$P" 2>&1; sleep 4; shot settings
step "Cmd+1 back to first section"; $K key 1 cmd >> "$P" 2>&1; sleep 3; shot back
step "Ctrl+Opt+N quick note, type, Return"; $K key n ctrl+opt >> "$P" 2>&1; sleep 2; shot note-open
$K type "Pairing on the retry metrics" >> "$P" 2>&1; sleep 1; shot note-typed
$K key return >> "$P" 2>&1; sleep 3; shot note-saved
