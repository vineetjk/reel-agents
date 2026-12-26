#!/bin/bash
# Claude's own virtual desktop. It needs no monitor, and is separate from the Pi's normal screen.
# Only programs on the Pi can reach it; look at it from a PC with: ssh -L 5905:localhost:5905 USER@PI, then a VNC viewer on localhost:5905
D="${1:-:5}"
Xtigervnc "$D" -geometry 1280x800 -depth 24 -rfbport $((5900 + ${D#:})) -localhost -SecurityTypes None -nolisten tcp -AlwaysShared &
X=$!
for _ in $(seq 50); do DISPLAY="$D" xdpyinfo >/dev/null 2>&1 && break; sleep 0.2; done
DISPLAY="$D" openbox &
wait $X   # if the screen dies the service restarts both
