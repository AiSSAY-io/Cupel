#!/bin/bash
# Cupel - double-click to start. Nothing to type.
cd "$(dirname "$0")/cupel" || exit 1
exec /bin/bash "./Start Cupel.command" "$@"
