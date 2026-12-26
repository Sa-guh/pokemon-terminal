#!/bin/bash
# Double-click to start the Pokémon terminal and open it in your browser. Close this window (or press Ctrl+C) to stop it.
cd "$(dirname "$0")"
PORT=8777
if lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Already running on port $PORT; opening it."
  open "http://127.0.0.1:$PORT"
  exit 0
fi
( sleep 4; open "http://127.0.0.1:$PORT" ) &
exec python3 terminal.py $PORT
