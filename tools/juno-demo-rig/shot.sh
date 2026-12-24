#!/bin/bash
# One typed line, one recording. Runs inside Terminal on the recording Mac (see shoot.sh).
# Usage: shot.sh NAME MAXSEC "line to type"      Output: public/takes/shot-NAME-<stamp>.mov, end screenshot, /tmp/shot.out
cd "$(dirname "$0")"; . ./lib.sh
NAME=$1; MAX=${2:-120}; LINE=$3; TAKE="$OUT/shot-$NAME-$(date +%m%d-%H%M).mov"; mkdir -p "$OUT"
[ "$FORCE" != 1 ] && [ "$(idle)" -lt 120 ] && { echo "REFUSED: someone used this Mac $(idle)s ago"; exit 9; }
for p in $(osascript -e 'tell application "System Events" to get name of every process whose visible is true and background only is false' | tr ',' '\n' | sed 's/^ *//' | grep -v -x "juno\|Finder" | tr ' ' '_'); do
  [ "${KEEP#*$p}" != "$KEEP" ] && continue; osascript -e "tell application \"System Events\" to set visible of process \"${p//_/ }\" to false" >/dev/null 2>&1; done
if [ "$DEMOCHROME" = 1 ]; then   # a clean Chrome profile on the debugging port; the person's own Chrome is hidden by pid, since both share one name
  pkill -f "user-data-dir=$CACHE/chrome-profile" 2>/dev/null; sleep 2
  open -na "Google Chrome" --args --user-data-dir=$CACHE/chrome-profile --remote-debugging-port=9222 --no-first-run --no-default-browser-check --window-size=1180,800 --window-position=300,150 "${DEMOURL:-about:blank}"; sleep 6
  D=$(pgrep -f "Google Chrome.app/Contents/MacOS/Google Chrome .*user-data-dir=$CACHE/chrome-profile" | head -1)
  for q in $(osascript -e 'tell application "System Events" to get unix id of every process whose name is "Google Chrome"' | tr ',' ' '); do [ "$q" = "$D" ] || osascript -e "tell application \"System Events\" to set visible of (first process whose unix id is $q) to false" >/dev/null 2>&1; done; fi
osascript -e 'tell application "Finder" to close every window' >/dev/null 2>&1
pkill -x ContinuityCaptureOnboardingUI 2>/dev/null; osascript "$DIR/tools/dismiss-banners.applescript" >/dev/null 2>&1
if [ "$RESTART" != 0 ]; then osascript -e 'quit app "Juno"' >/dev/null 2>&1; sleep 3; pkill -f "Juno.app/Contents/MacOS/juno" 2>/dev/null; open -a Juno; sleep 15; fi   # a restart is the only sure way to an empty chat
jw(){ osascript -l JavaScript winlist.js | awk -F' [|] ' '$1=="Juno" && ($5=="L3"||$5=="L0") {print $4; exit}' | sed -E 's/[, x]+/ /g'; }
ready(){ set -- $(jw); [ "${3:-0}" -ge 400 ]; }
for try in 1 2 3 4; do ready && break; set -- $(jw); cliclick m:$(( $1+148 )),$(( $2+80 )) w:700 m:$(( $1+119 )),$(( $2+78 )) w:400 c:$(( $1+119 )),$(( $2+78 )); sleep 2.5
  ready && break; set -- $(jw); cliclick m:$(( $1+$3/2 )),$(( $2+$4/2+10 )) w:500 c:$(( $1+$3/2 )),$(( $2+$4/2+10 )); sleep 2.5; done
ready || { echo "REFUSED: could not open the island ($(jw))"; exit 1; }
osascript -e 'tell application "Juno" to activate'; sleep 0.6; [ "$NEW" = 1 ] && { cliclick kd:cmd t:n ku:cmd; sleep 1.5; }
set -- $(jw); cliclick c:$(( $1+110 )),$(( $2+$4-43 )); sleep 0.4; cliclick kd:cmd t:a ku:cmd kp:delete; sleep 0.4; cliclick m:1500,950; echo "island: $(jw)"
started(){ tail -n +$((N0+1)) "$(jlog)" | grep -c .; }
send(){ local b=$(started); osascript -e 'tell application "System Events" to key code 36'; sleep 3; [ "$(started)" -gt "$b" ] && return 0
  set -- $(jw); local y; for y in 60 43 52; do cliclick c:$(( $1+334 )),$(( $2+$4-y )); sleep 2.5; [ "$(started)" -gt "$b" ] && break; done; cliclick m:1500,950; [ "$(started)" -gt "$b" ] || echo "WARN: send not confirmed in log"; }
N0=$(wc -l < "$(jlog)")
ffmpeg -hide_banner -loglevel error -f avfoundation -framerate 30 -pixel_format nv12 -capture_cursor 1 -i "Capture screen 0:none" -t $((MAX+8)) -c:v h264_videotoolbox -b:v 14M -pix_fmt yuv420p -y "$TAKE" </dev/null >/dev/null 2>&1 & REC=$!
sleep 2.5; cliclick -w 55 t:"$LINE"; sleep 0.8; send; T0=$(date +%s)
[ -n "$LINE2" ] && { sleep ${GAP2:-6}; osascript -e 'tell application "Juno" to activate'; sleep 0.4; cliclick -w 55 t:"$LINE2"; sleep 0.6; send; }
Q=0; PL=0; while [ $(( $(date +%s) - T0 )) -lt $MAX ]; do sleep 2; NL=$(grep -vcE "heartbeat|geoloc|Location" "$(jlog)"); [ "$NL" = "$PL" ] && Q=$((Q+2)) || Q=0; PL=$NL
  [ $Q -ge ${QUIET:-14} ] && tail -n +$((N0+1)) "$(jlog)" | grep -qE "Agent execution finished|Agent run complete" && break; done
sleep ${TAIL:-5}; screencapture -x -D 1 "$OUT/shot-$NAME-end.png"; kill -INT $REC 2>/dev/null; wait $REC 2>/dev/null
echo "TAKE $TAKE $(( $(date +%s) - T0 ))s"; echo "TOOLS: $(tail -n +$((N0+1)) "$(jlog)" | grep -oE "tool[_ ](call|use|name)[^,]{0,60}|Executing tool[^,]{0,60}" | sort | uniq -c | sort -rn | head -12 | tr '\n' ';')"
echo "SESSIONS: $(tail -n +$((N0+1)) "$(jlog)" | grep -ciE "begin_session|session started|agent session")  CURSOR: $(tail -n +$((N0+1)) "$(jlog)" | grep -ciE "cursor_overlay|agent-cursor")"
for a in Calculator Chess TextEdit Numbers "Numbers Creator Studio" Reminders "System Settings"; do [ "${LEAVE#*$a}" != "$LEAVE" ] && continue; pgrep -xq "$a" && osascript -e "tell application \"$a\" to quit" >/dev/null 2>&1; done
