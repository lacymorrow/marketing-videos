#!/bin/bash
# Run a script inside Terminal.app on this Mac (Terminal holds the input and screen grants; an ssh shell does not) and print its output.
# Usage: [WAIT=60] interm.sh /path/to/script.sh
f=$1; out=/tmp/interm.out; rm -f $out /tmp/interm.done
osascript -e "with timeout of 60 seconds
tell application \"Terminal\" to do script \"bash $f > $out 2>&1; touch /tmp/interm.done; exit 0\"
end timeout" >/dev/null 2>&1
for i in $(seq 1 ${WAIT:-60}); do [ -f /tmp/interm.done ] && break; sleep 1; done; cat $out; [ -f /tmp/interm.done ] || echo "(still running)"
