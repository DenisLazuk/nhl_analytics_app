#!/usr/bin/env bash
# Forced command for the MoneyPuck SSH key. Writes one cache file and nothing else.
# Allow-list must match PUT_PATTERN in scripts/refresh_moneypuck_cache.py:
#   put mp_team_games_YYYY.csv
#   put en_goals_YYYY.csv
set -euo pipefail

dest_dir=/opt/hockeynumbers/data
pattern='^put (mp_team_games|en_goals)_[0-9]{4}\.csv$'
cmd=${SSH_ORIGINAL_COMMAND:-}

if [[ ! "$cmd" =~ $pattern ]]; then
  echo "denied" >&2
  exit 1
fi

name=${cmd#put }
mkdir -p "$dest_dir"
tmp=$(mktemp "$dest_dir/.mp.XXXXXX")
trap 'rm -f "$tmp"' EXIT
cat > "$tmp"

if [[ ! -s "$tmp" ]]; then
  echo "empty" >&2
  exit 1
fi
if ! head -n 1 "$tmp" | grep -q 'gameId'; then
  echo "not a csv" >&2
  exit 1
fi

install -m 644 -o www-data -g www-data "$tmp" "$dest_dir/$name"
rm -f "$tmp"
trap - EXIT
through=""
if [[ "$name" == mp_team_games_*.csv ]]; then
  through=$(/opt/hockeynumbers/.venv/bin/python -c "
import pandas as pd
p = pd.read_csv('${dest_dir}/${name}', usecols=['gameDate'])
print(int(p['gameDate'].max()) if len(p) else 0)
" 2>/dev/null || true)
fi
if [[ -n "$through" && "$through" != "0" ]]; then
  echo "ok $name through $through"
else
  echo "ok $name"
fi
