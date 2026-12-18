#!/usr/bin/env bash
# Builds report/lab4_report_group_10.pdf from the Markdown source.
# Needs pandoc and a Chromium-based browser (Brave, Chrome or Chromium).
set -euo pipefail

REPORT_DIR="$(cd "$(dirname "$0")" && pwd)"
NAME="lab4_report_group_10"
HTML="$REPORT_DIR/$NAME.html"
PDF="$REPORT_DIR/$NAME.pdf"
MAX_PAGES=6

find_browser() {
  if [[ -n "${REPORT_BROWSER:-}" ]]; then echo "$REPORT_BROWSER"; return; fi
  for candidate in \
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser" \
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
    "/Applications/Chromium.app/Contents/MacOS/Chromium"; do
    [[ -x "$candidate" ]] && { echo "$candidate"; return; }
  done
  for candidate in brave-browser google-chrome chromium chromium-browser; do
    command -v "$candidate" >/dev/null && { command -v "$candidate"; return; }
  done
  echo "No Chromium-based browser found; set REPORT_BROWSER" >&2
  exit 1
}

cd "$REPORT_DIR"
pandoc "$NAME.md" --standalone --mathml --css print.css --metadata pagetitle="Lab 4 report, group 10" -o "$HTML"

BROWSER="$(find_browser)"
rm -f "$PDF"
"$BROWSER" --headless --disable-gpu --no-pdf-header-footer --virtual-time-budget=5000 \
  --print-to-pdf="$PDF" "file://$HTML" >/dev/null 2>&1

PAGES="$(pdfinfo "$PDF" | awk '/^Pages:/ {print $2}')"
echo "$PDF: $PAGES pages"
if (( PAGES > MAX_PAGES )); then
  echo "The report is longer than $MAX_PAGES pages" >&2
  exit 1
fi
