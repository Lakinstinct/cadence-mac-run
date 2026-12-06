#!/bin/bash
# Grants Accessibility, Screen Recording, PostEvent, ListenEvent to the common CLI tools on a GitHub-hosted macOS runner
# (SIP is disabled there, so the TCC databases are writable with sudo). Ephemeral VM only. Do not run on a personal Mac.
for db in "$HOME/Library/Application Support/com.apple.TCC/TCC.db" "/Library/Application Support/com.apple.TCC/TCC.db"; do
  for c in /bin/bash /bin/zsh /usr/sbin/screencapture /usr/bin/osascript /usr/bin/swift /usr/bin/swiftc "$(command -v ffmpeg)" "$@"; do
    [ -n "$c" ] || continue
    for s in kTCCServiceScreenCapture kTCCServiceAccessibility kTCCServicePostEvent kTCCServiceListenEvent; do
      sudo sqlite3 "$db" "INSERT OR REPLACE INTO access (service,client,client_type,auth_value,auth_reason,auth_version,flags) VALUES('$s','$c',1,2,4,1,0);"
    done
  done
done
sudo killall tccd 2>/dev/null; killall tccd 2>/dev/null; sleep 2
echo "TCC rows written, tccd restarted"
