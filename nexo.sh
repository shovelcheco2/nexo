#!/usr/bin/env bash
export PYTHONPATH="$HOME/.local/share/nexo${PYTHONPATH:+:$PYTHONPATH}"
exec /usr/bin/python3 -m nexo "$@"
