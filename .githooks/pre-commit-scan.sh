#!/bin/bash
# Blocks commits that contain secrets or personal data.
cd "$(git rev-parse --show-toplevel)"
files=$(git ls-files -co --exclude-standard)
[ -z "$files" ] && exit 0
pat='(Bearer [A-Za-z0-9._-]{12,}|gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY|[A-Za-z0-9._%+-]+@(gmail|yahoo|outlook|hotmail|icloud)\.com|/Users/[a-z]+/|[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12})'
hits=$(echo "$files" | grep -v '^\.githooks/' | tr '\n' '\0' | xargs -0 grep -nIE "$pat" 2>/dev/null || true)
if [ -n "$hits" ]; then echo "BLOCKED: possible secret or personal data:"; echo "$hits" | cut -c1-160; exit 1; fi
echo "secret scan: clean"
