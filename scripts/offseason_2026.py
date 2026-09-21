#!/usr/bin/env python
"""Поправка прайоров 2026-27 на летние переходы (сценарий «межсезонье» для sim_playoff_odds).

Два слоя, оба только из NHL API (кэш api_cache):

1. Вратари — по данным. Тандем 2026-27 = два вратаря из текущего ростера клуба
   (`roster/{team}/20262027`) с наибольшим числом матчей НХЛ в 2025-26. Sv% каждого —
   сейвы/броски за 2025-26 и 2024-25 (вес 0,5), сжатые к среднему по лиге (K = 800 бросков).
   Δsv = 0,6·старт + 0,4·бэкап − то же для вратарей, реально игравших за клуб в 2025-26
   (веса по броскам). Δga_pg = −Δsv · броски по воротам клуба за игру.

2. Полевые — по роли и результативности 2025-26, одинаково для всех 32 клубов.
   Ушёл/пришёл = последний клуб НХЛ игрока в 2025-26 не совпадает с ростером 2026-27.
   Ярусы (п.п. xG%): нападающий ≥17:00 или ≥0,6 очка за матч → 0,5, ≥14:00 → 0,25;
   защитник ≥21:00 → 0,5, ≥17:30 → 0,25; звезда (нападающий ≥0,9 очка за матч,
   защитник ≥0,7) → 0,75 независимо от времени. Вес = min(1, матчей/60).
   Без истории НХЛ (новички, КХЛ) → 0. Потолок ±2,0 п.п. на клуб.

Ручные правки — data/offseason_2026/overrides.csv (team,key,value,note):
   starter_id / backup_id / w_starter / dxg_pp_extra.

    python scripts/offseason_2026.py           # пишет data/offseason_2026/*.csv, печатает сводку

Затем: python scripts/sim_playoff_odds.py --offseason
"""

from __future__ import annotations

import csv
import difflib
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nhl_api.client import API_WEB, DATA_DIR, get_json  # noqa: E402
from nhl_api.standings import get_standings  # noqa: E402
from nhl_api.team_stats import get_team_summary  # noqa: E402

PRIOR_ASOF = date(2026, 4, 17)
LAST_SEASON = 20252026
PREV_SEASON = 20242025
NEXT_SEASON = 20262027
OUT_DIR = DATA_DIR / "offseason_2026"
OVERRIDES = OUT_DIR / "overrides.csv"

K_SHOTS = 800.0          # сжатие Sv% вратаря к лиге
PREV_WEIGHT = 0.5        # вес сезона 2024-25
W_STARTER = 0.6          # доля стартов первого вратаря
MIN_GP_OUT = 10          # ушедших с меньшим числом матчей не считаем
TEAM_CAP = 2.0           # потолок поправки xG%, п.п.

ROLE_F = ((17 * 60, 0.5), (14 * 60, 0.25))
ROLE_D = ((21 * 60, 0.5), (17 * 60 + 30, 0.25))
TOP_PPG_F = 0.6          # нападающий с такой результативностью — верхняя шестёрка и при <17 мин
STAR_PPG = {"F": 0.9, "D": 0.7}  # очков за матч → ярус «звезда»
STAR_DELTA = 0.75


def _name(row: dict, key: str) -> str:
    value = row.get(key)
    return value.get("default", "") if isinstance(value, dict) else str(value or "")


def team_names() -> dict[str, str]:
    payload = get_json(f"{API_WEB}/standings/{PRIOR_ASOF.isoformat()}")
    return {row["teamName"]["default"]: row["teamAbbrev"]["default"] for row in payload["standings"]}


def to_abbrev(name: str, names: dict[str, str]) -> str | None:
    if name in names:
        return names[name]
    match = difflib.get_close_matches(name, list(names), n=1, cutoff=0.6)
    return names[match[0]] if match else None


def nhl_rows(player_id: int, season: int) -> list[dict]:
    landing = get_json(f"{API_WEB}/player/{player_id}/landing")
    rows = [
        r for r in landing.get("seasonTotals", [])
        if r.get("season") == season and r.get("gameTypeId") == 2 and r.get("leagueAbbrev") == "NHL"
    ]
    return sorted(rows, key=lambda r: r.get("sequence", 0))


def last_team(player_id: int, names: dict[str, str]) -> str | None:
    rows = nhl_rows(player_id, LAST_SEASON)
    if not rows:
        return None
    return to_abbrev(_name(rows[-1], "teamName"), names)


def load_overrides() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    if not OVERRIDES.exists():
        return out
    with OVERRIDES.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if not row.get("team") or row["team"].startswith("#"):
                continue
            out.setdefault(row["team"], {})[row["key"]] = row["value"]
    return out


# ------------------------------------------------------------------ goalies

def goalie_shots(player_id: int) -> tuple[float, float, float, float, int]:
    """saves25, shots25, saves24, shots24, gp25 по НХЛ, регулярка."""
    s25 = sa25 = s24 = sa24 = 0.0
    gp25 = 0
    for row in nhl_rows(player_id, LAST_SEASON):
        sa25 += row.get("shotsAgainst") or 0
        s25 += (row.get("shotsAgainst") or 0) - (row.get("goalsAgainst") or 0)
        gp25 += row.get("gamesPlayed") or 0
    for row in nhl_rows(player_id, PREV_SEASON):
        sa24 += row.get("shotsAgainst") or 0
        s24 += (row.get("shotsAgainst") or 0) - (row.get("goalsAgainst") or 0)
    return s25, sa25, s24, sa24, gp25


def project_sv(player_id: int, league: float) -> tuple[float, int]:
    s25, sa25, s24, sa24, gp25 = goalie_shots(player_id)
    num = s25 + PREV_WEIGHT * s24 + K_SHOTS * league
    den = sa25 + PREV_WEIGHT * sa24 + K_SHOTS
    return num / den, gp25


def league_sv(teams: list[str]) -> float:
    saves = shots = 0.0
    for team in teams:
        for g in get_json(f"{API_WEB}/club-stats/{team}/{LAST_SEASON}/2")["goalies"]:
            shots += g["shotsAgainst"]
            saves += g["shotsAgainst"] - g["goalsAgainst"]
    return saves / shots


def goalie_adjustment(team: str, league: float, sa_pg: float, override: dict[str, str]) -> dict:
    club = get_json(f"{API_WEB}/club-stats/{team}/{LAST_SEASON}/2")["goalies"]
    total_shots = sum(g["shotsAgainst"] for g in club) or 1.0
    baseline = 0.0
    for g in club:
        proj, _gp = project_sv(g["playerId"], league)
        baseline += proj * g["shotsAgainst"] / total_shots

    roster = get_json(f"{API_WEB}/roster/{team}/{NEXT_SEASON}")["goalies"]
    candidates = []
    for g in roster:
        proj, gp25 = project_sv(g["id"], league)
        candidates.append((gp25, proj, g["id"], f"{_name(g, 'firstName')} {_name(g, 'lastName')}"))
    candidates.sort(key=lambda c: (-c[0], -c[1]))
    by_id = {c[2]: c for c in candidates}

    def pick(key: str, default: tuple | None) -> tuple | None:
        if key in override:
            pid = int(override[key])
            if pid not in by_id:
                proj, gp25 = project_sv(pid, league)
                by_id[pid] = (gp25, proj, pid, f"id {pid}")
            return by_id[pid]
        return default

    starter = pick("starter_id", candidates[0] if candidates else None)
    backup = pick("backup_id", next((c for c in candidates if starter and c[2] != starter[2]), None))
    w_starter = float(override.get("w_starter", W_STARTER))
    sv_starter = starter[1] if starter else league
    sv_backup = backup[1] if backup else league
    tandem = w_starter * sv_starter + (1 - w_starter) * sv_backup
    dsv = tandem - baseline
    return {
        "team": team,
        "starter": starter[3] if starter else "",
        "starter_id": starter[2] if starter else "",
        "starter_gp25": starter[0] if starter else 0,
        "starter_sv": round(sv_starter, 4),
        "backup": backup[3] if backup else "",
        "backup_id": backup[2] if backup else "",
        "backup_gp25": backup[0] if backup else 0,
        "backup_sv": round(sv_backup, 4),
        "w_starter": w_starter,
        "team_sv_2025": round(baseline, 4),
        "tandem_sv_2026": round(tandem, 4),
        "dsv": round(dsv, 4),
        "dga_pg": round(-dsv * sa_pg, 3),
        "roster_goalies": len(roster),
    }


# ------------------------------------------------------------------ skaters

def role_delta(pos: str, toi_sec: float, gp: int, pts: int) -> float:
    """Ярус игрока по времени на льду и очкам за матч, взвешенный по числу матчей."""
    kind = "D" if pos == "D" else "F"
    table = ROLE_D if kind == "D" else ROLE_F
    ppg = pts / gp if gp else 0.0
    base = next((delta for floor, delta in table if toi_sec >= floor), 0.0)
    if kind == "F" and ppg >= TOP_PPG_F:
        base = max(base, 0.5)
    if ppg >= STAR_PPG[kind]:
        base = STAR_DELTA
    return base * min(1.0, gp / 60.0)


def skater_moves(team: str, names: dict[str, str]) -> list[dict]:
    club = get_json(f"{API_WEB}/club-stats/{team}/{LAST_SEASON}/2")["skaters"]
    roster = get_json(f"{API_WEB}/roster/{team}/{NEXT_SEASON}")
    roster_players = roster["forwards"] + roster["defensemen"]
    roster_ids = {p["id"] for p in roster_players}
    moves: list[dict] = []

    for s in club:
        pid = s["playerId"]
        if pid in roster_ids or s["gamesPlayed"] < MIN_GP_OUT:
            continue
        if last_team(pid, names) != team:
            continue  # ушёл ещё по ходу сезона — не летний переход
        delta = -role_delta(s["positionCode"], s["avgTimeOnIcePerGame"], s["gamesPlayed"], s["points"])
        moves.append({
            "team": team, "direction": "out", "player": f"{_name(s, 'firstName')} {_name(s, 'lastName')}",
            "player_id": pid, "pos": s["positionCode"], "gp25": s["gamesPlayed"],
            "toi25": round(s["avgTimeOnIcePerGame"] / 60, 1), "pts25": s["points"], "other_team": "",
            "dxg_pp": round(delta, 3),
        })

    club_ids = {s["playerId"] for s in club}
    for p in roster_players:
        pid = p["id"]
        if pid in club_ids:
            continue
        rows = nhl_rows(pid, LAST_SEASON)
        if not rows:
            moves.append({
                "team": team, "direction": "in", "player": f"{_name(p, 'firstName')} {_name(p, 'lastName')}",
                "player_id": pid, "pos": p["positionCode"], "gp25": 0, "toi25": 0.0, "pts25": 0,
                "other_team": "—", "dxg_pp": 0.0,
            })
            continue
        prev = to_abbrev(_name(rows[-1], "teamName"), names)
        if prev == team:
            continue
        gp = sum(r.get("gamesPlayed") or 0 for r in rows)
        pts = sum(r.get("points") or 0 for r in rows)
        toi_sec = 0.0
        for r in rows:
            mm, ss = (r.get("avgToi") or "0:00").split(":")
            toi_sec += (int(mm) * 60 + int(ss)) * (r.get("gamesPlayed") or 0)
        toi_sec = toi_sec / gp if gp else 0.0
        delta = role_delta(p["positionCode"], toi_sec, gp, pts)
        moves.append({
            "team": team, "direction": "in", "player": f"{_name(p, 'firstName')} {_name(p, 'lastName')}",
            "player_id": pid, "pos": p["positionCode"], "gp25": gp, "toi25": round(toi_sec / 60, 1),
            "pts25": pts, "other_team": prev or "?", "dxg_pp": round(delta, 3),
        })
    return moves


# ------------------------------------------------------------------ main

def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    names = team_names()
    teams = sorted(names.values())
    standings = get_standings(PRIOR_ASOF)
    summary = get_team_summary("2025-09-01", PRIOR_ASOF.isoformat(), standings)
    overrides = load_overrides()
    league = league_sv(teams)
    print(f"league sv 2025-26: {league:.4f}", flush=True)

    goalies: list[dict] = []
    moves: list[dict] = []
    adjustments: list[dict] = []
    for team in teams:
        ov = overrides.get(team, {})
        g = goalie_adjustment(team, league, summary[team]["sa_pg"], ov)
        goalies.append(g)
        team_moves = skater_moves(team, names)
        moves.extend(team_moves)
        raw = sum(m["dxg_pp"] for m in team_moves) + float(ov.get("dxg_pp_extra", 0.0))
        dxg = max(-TEAM_CAP, min(TEAM_CAP, raw))
        adjustments.append({
            "team": team,
            "dsv": g["dsv"],
            "dga_pg": g["dga_pg"],
            "dxg_pp": round(dxg, 3),
            "dxg_pp_raw": round(raw, 3),
            "n_in": sum(m["direction"] == "in" for m in team_moves),
            "n_out": sum(m["direction"] == "out" for m in team_moves),
            "tandem": f"{g['starter']} / {g['backup']}",
        })
        print(
            f"{team:3} dsv {g['dsv']:+.4f} ({g['starter']} {g['starter_gp25']}gp / "
            f"{g['backup']} {g['backup_gp25']}gp)  dxg {dxg:+.2f} п.п. "
            f"(in {adjustments[-1]['n_in']}, out {adjustments[-1]['n_out']})",
            flush=True,
        )

    write_csv(OUT_DIR / "goalies.csv", goalies)
    write_csv(OUT_DIR / "skater_moves.csv", moves)
    write_csv(OUT_DIR / "adjustments.csv", adjustments)
    if not OVERRIDES.exists():
        OVERRIDES.write_text(
            "team,key,value,note\n# key: starter_id | backup_id | w_starter | dxg_pp_extra\n",
            encoding="utf-8",
        )
    print(f"\nWrote {OUT_DIR / 'goalies.csv'}, skater_moves.csv, adjustments.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
