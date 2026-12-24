#!/bin/bash
# Run shot.sh inside Terminal (which holds the input and screen grants) and wait for it. Usage: [ENV=..] shoot.sh NAME MAXSEC "line"
cd "$(dirname "$0")"; rm -f /tmp/shot.done; printf '%s\n' "$3" > /tmp/shot.line; [ -n "$LINE2" ] && printf '%s\n' "$LINE2" > /tmp/shot.line2 || rm -f /tmp/shot.line2
osascript -e "with timeout of 60 seconds
tell application \"Terminal\" to do script \"cd $PWD; LINE2=\\\"\$(cat /tmp/shot.line2 2>/dev/null)\\\" DEMOCHROME=$DEMOCHROME DEMOURL=$DEMOURL RESTART=$RESTART QUIET=$QUIET FORCE=$FORCE NEW=$NEW GAP2=$GAP2 TAIL=$TAIL KEEP='$KEEP' LEAVE='$LEAVE' bash shot.sh $1 $2 \\\"\$(cat /tmp/shot.line)\\\" > /tmp/shot.out 2>&1; touch /tmp/shot.done; exit 0\"
end timeout" >/dev/null 2>&1
for i in $(seq 1 $(( $2 + 60 ))); do [ -f /tmp/shot.done ] && break; sleep 1; done; cat /tmp/shot.out
