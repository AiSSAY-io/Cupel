#!/bin/bash
# AiSSAY Cupel — double-click to start on your phone. Nothing to type.
cd "$(dirname "$0")" || exit 1
# A Python that can run Cupel (3.9 or newer, and 3.10 or newer before a 3.9). The ones this window knows of first, then the
# usual places a Python from python.org or Homebrew lands: a window opened by a double-click does not always list them.
PLACES="${CUPEL_START_PLACES-/usr/local/bin/python3 /opt/homebrew/bin/python3 /Library/Frameworks/Python.framework/Versions/3.*/bin/python3}"
PY=""
for want in 3,10 3,9; do
  for c in python3 python $PLACES; do
    p="$(command -v "$c" 2>/dev/null)" || continue
    [ -x "$p" ] || continue
    # On a Mac, /usr/bin/python3 is a stand-in until Apple's developer tools are installed: running it only brings up an
    # offer to install them. So ask about the tools first, and never run the stand-in. With the tools there it is a
    # Python 3.9, and Cupel runs on it.
    if [ "$p" = "/usr/bin/python3" ] && [ "$(uname)" = "Darwin" ] && ! xcode-select -p >/dev/null 2>&1; then continue; fi
    if "$p" -c "import sys; sys.exit(0 if sys.version_info >= ($want) else 1)" 2>/dev/null; then PY="$p"; break 2; fi
  done
done
if [ -z "$PY" ]; then
  cat <<'MSG'

  Cupel needs Python to run, and this computer does not have a new enough one yet.
  Python is a free program from python.org. Cupel needs version 3.9 or newer.

    1. Go to https://www.python.org/downloads/
    2. Press the Download button and open the file it gives you.
    3. Follow its steps to the end.
    4. Come back and double-click this again.

MSG
  if [ -z "$CUPEL_START_NO_OPEN" ]; then
    read -r -p "  Press Return to open that page now, or close this window. " _
    command -v open >/dev/null 2>&1 && open "https://www.python.org/downloads/"
  fi
  exit 1
fi
exec "$PY" cupel_start.py --phone "$@"
