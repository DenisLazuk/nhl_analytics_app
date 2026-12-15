"""Preseason 2026-27 playoff odds: 2025-26 ratings + official schedule.

Same method as the CH-14 cards (WSH 49% / MIN 78% / TBL 79%):

  python scripts/sim_playoff_odds.py
  python scripts/sim_playoff_odds.py --offseason   # + поправка на межсезонье (offseason_2026.py)
  python scripts/sim_playoff_odds.py --offseason --age-k 1.0   # + возраст состава (backtest_age.py)

Writes data/sims/playoff_odds_2026_27.csv (all 32 teams) plus games + meta.
Regulation wins only (2 points, no OTL). Base run: no summer 2026 roster changes.
`--offseason` reads data/offseason_2026/adjustments.csv (dsv, dga_pg, dxg_pp) and writes
*_offseason.* files next to the base ones; `--age-k K` adds K п.п. xG% per year of team age
below the league mean (data/sims/team_ages_2025.csv) and appends `_age` to the file names.
The base files are left untouched.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nhl_api.client import API_WEB, DATA_DIR, get_json  # noqa: E402
from nhl_api.standings import get_standings  # noqa: E402
from nhl_api.team_stats import get_team_summary  # noqa: E402
from nhl_predict import (  # noqa: E402
    EN_PRIOR_ADJ,
    TeamState,
    load_moneypuck_season,
    predict,
)

SEASON_ID = "20262027"
PRIOR_ASOF = date(2026, 4, 17)
N_SIMS = 10_000
RNG = 42
OUT_DIR = DATA_DIR / "sims"
ADJUSTMENTS = DATA_DIR / "offseason_2026" / "adjustments.csv"
TEAM_AGES = OUT_DIR / "team_ages_2025.csv"  # из backtest_age.py
TOP6 = ("WSH", "MIN", "TBL", "TOR", "CHI", "PIT", "MTL")


def apply_age(priors: dict[str, dict], k: float) -> dict[str, float]:
    """Что-если: xg5v5 += k/100 · (средний возраст лиги − возраст команды), k — п.п. за год."""
    applied: dict[str, float] = {}
    with TEAM_AGES.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            team = row["team"]
            if team in priors:
                shift = -k / 100 * float(row["age_rel"])
                priors[team]["xg5v5"] += shift
                applied[team] = round(100 * shift, 3)
    return applied


def apply_offseason(priors: dict[str, dict]) -> dict[str, dict]:
    """Сдвиг прайоров по data/offseason_2026/adjustments.csv; возвращает применённые сдвиги."""
    applied: dict[str, dict] = {}
    with ADJUSTMENTS.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            team = row["team"]
            if team not in priors:
                continue
            dsv, dga, dxg = float(row["dsv"]), float(row["dga_pg"]), float(row["dxg_pp"])
            priors[team]["sv"] += dsv
            priors[team]["ga_pg"] += dga
            priors[team]["xg5v5"] += dxg / 100
            applied[team] = {"dsv": dsv, "dga_pg": dga, "dxg_pp": dxg, "tandem": row["tandem"]}
    return applied


def team_meta() -> dict[str, dict]:
    payload = get_json(f"{API_WEB}/standings/{PRIOR_ASOF.isoformat()}")
    out: dict[str, dict] = {}
    for row in payload["standings"]:
        abbr = row["teamAbbrev"]["default"]
        out[abbr] = {
            "name": row["teamName"]["default"],
            "conf": row["conferenceAbbrev"],
            "div": row["divisionAbbrev"],
        }
    return out


def build_priors() -> dict[str, dict]:
    standings = get_standings(PRIOR_ASOF)
    summary = get_team_summary("2025-09-01", PRIOR_ASOF.isoformat(), standings)
    mp = load_moneypuck_season(2025)
    priors: dict[str, dict] = {}
    for abbrev, sm in summary.items():
        ev = mp[(mp["team"] == abbrev) & (mp["situation"] == "5on5")]
        al = mp[(mp["team"] == abbrev) & (mp["situation"] == "all")]
        xf = ev["scoreVenueAdjustedxGoalsFor"].sum()
        xa = ev["scoreVenueAdjustedxGoalsAgainst"].sum()
        priors[abbrev] = {
            "xg5v5": xf / (xf + xa) if (xf + xa) else 0.5,
            "gf_pg": sm["gf_pg"] - EN_PRIOR_ADJ,
            "ga_pg": sm["ga_pg"] - EN_PRIOR_ADJ,
            "pp": sm["pp"],
            "pk": sm["pk"],
            "sv": sm["sv"],
            "xgf_pg": al["xGoalsFor"].sum() / len(al) if len(al) else 3.0,
            "xga_pg": al["xGoalsAgainst"].sum() / len(al) if len(al) else 3.0,
        }
    league = {
        key: sum(p[key] for p in priors.values()) / len(priors)
        for key in next(iter(priors.values()))
    }
    priors["__league__"] = league
    return priors


def load_schedule(teams: list[str]) -> list[dict]:
    by_id: dict[int, dict] = {}
    for abbr in teams:
        payload = get_json(f"{API_WEB}/club-schedule-season/{abbr}/{SEASON_ID}")
        for game in payload.get("games") or []:
            if game.get("gameType") != 2:
                continue
            gid = game["id"]
            if gid in by_id:
                continue
            by_id[gid] = {
                "id": gid,
                "date": datetime.strptime(game["gameDate"], "%Y-%m-%d").date(),
                "home": game["homeTeam"]["abbrev"],
                "away": game["awayTeam"]["abbrev"],
            }
    return sorted(by_id.values(), key=lambda row: (row["date"], row["id"]))


def state_from_prior(
    abbrev: str, prior: dict, *, b2b: bool, rest_days: int
) -> TeamState:
    return TeamState(
        abbrev=abbrev,
        record="0-0-0",
        l10_record="0-0-0",
        l10_pts_pct=0.5,
        gf_adj=prior["gf_pg"],
        ga_adj=prior["ga_pg"],
        gf_l15=prior["gf_pg"],
        ga_l15=prior["ga_pg"],
        pp=prior["pp"],
        pk=prior["pk"],
        sv=prior["sv"],
        xg5v5=prior["xg5v5"],
        xg5v5_l10=prior["xg5v5"],
        xgf_pg=prior["xgf_pg"],
        xga_pg=prior["xga_pg"],
        b2b=b2b,
        motiv=None,
        gp=82,
        rest_days=rest_days,
    )


def attach_p_home(games: list[dict], priors: dict) -> None:
    last_date: dict[str, date] = {}
    league_en = 0.30
    for game in games:
        rest: dict[str, int] = {}
        b2b: dict[str, bool] = {}
        for side in ("home", "away"):
            team = game[side]
            prev = last_date.get(team)
            if prev is None:
                rest[side] = 30
                b2b[side] = False
            else:
                gap = (game["date"] - prev).days
                rest[side] = gap
                b2b[side] = gap == 1
        home_prior = priors.get(game["home"], priors["__league__"])
        away_prior = priors.get(game["away"], priors["__league__"])
        home = state_from_prior(
            game["home"], home_prior, b2b=b2b["home"], rest_days=rest["home"]
        )
        away = state_from_prior(
            game["away"], away_prior, b2b=b2b["away"], rest_days=rest["away"]
        )
        game["p_home"] = predict(home, away, league_en)["p_home"]
        last_date[game["home"]] = game["date"]
        last_date[game["away"]] = game["date"]


def playoff_mask(
    points: np.ndarray, wins: np.ndarray, teams: list[str], meta: dict
) -> np.ndarray:
    """points, wins: (n_sims, n_teams) -> bool playoff (n_sims, n_teams).

    NHL regular-season: top 3 in each division, then 2 wild cards per conference.
    Tie-break here: points, then regulation wins (no OTL in this sim).
    """
    n_sims, n_teams = points.shape
    idx = {team: i for i, team in enumerate(teams)}
    out = np.zeros((n_sims, n_teams), dtype=bool)
    divs: dict[str, list[int]] = defaultdict(list)
    confs: dict[str, list[int]] = defaultdict(list)
    for team in teams:
        divs[meta[team]["div"]].append(idx[team])
        confs[meta[team]["conf"]].append(idx[team])
    order_key = points * 1000 + wins
    for sim in range(n_sims):
        in_po: set[int] = set()
        key = order_key[sim]
        for members in divs.values():
            ranked = sorted(members, key=lambda i: -key[i])
            in_po.update(ranked[:3])
        for members in confs.values():
            rest = [i for i in sorted(members, key=lambda i: -key[i]) if i not in in_po]
            in_po.update(rest[:2])
        for i in in_po:
            out[sim, i] = True
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offseason", action="store_true",
                        help="применить data/offseason_2026/adjustments.csv к прайорам")
    parser.add_argument("--age-k", type=float, default=0.0,
                        help="что-если: поправка на возраст, п.п. xG% за год (backtest_age.py); "
                             "пишет *_age файлы")
    args = parser.parse_args()
    suffix = ("_offseason" if args.offseason else "") + ("_age" if args.age_k else "")

    meta = team_meta()
    teams = sorted(meta)
    print(f"teams {len(teams)}", flush=True)
    priors = build_priors()
    print("priors", len(priors) - 1, flush=True)
    applied = apply_offseason(priors) if args.offseason else {}
    if args.offseason:
        print(f"offseason adjustments applied: {len(applied)} teams", flush=True)
    age_applied = apply_age(priors, args.age_k) if args.age_k else {}
    if args.age_k:
        print(f"age adjustment k={args.age_k}: {len(age_applied)} teams", flush=True)
    games = load_schedule(teams)
    print(f"games {len(games)}", flush=True)
    attach_p_home(games, priors)

    p_home = np.array([game["p_home"] for game in games], dtype=float)
    home_idx = np.array([teams.index(game["home"]) for game in games])
    away_idx = np.array([teams.index(game["away"]) for game in games])

    rng = np.random.default_rng(RNG)
    home_win = rng.random((N_SIMS, len(games))) < p_home
    wins = np.zeros((N_SIMS, len(teams)), dtype=np.int32)
    np.add.at(
        wins, (np.arange(N_SIMS)[:, None], home_idx), home_win.astype(np.int32)
    )
    np.add.at(
        wins, (np.arange(N_SIMS)[:, None], away_idx), (~home_win).astype(np.int32)
    )
    points = wins * 2
    made = playoff_mask(points, wins, teams, meta)
    odds = made.mean(axis=0)
    exp_pts = points.mean(axis=0)
    exp_wins = wins.mean(axis=0)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    team_path = OUT_DIR / f"playoff_odds_2026_27{suffix}.csv"
    games_path = OUT_DIR / f"playoff_odds_2026_27{suffix}_games.csv"
    meta_path = OUT_DIR / f"playoff_odds_2026_27{suffix}.meta.json"

    rows = sorted(
        zip(teams, odds, exp_pts, exp_wins, strict=True),
        key=lambda row: (-row[1], row[0]),
    )
    with team_path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(
            "team,name,conference,division,playoff_pct,expected_points,expected_wins\n"
        )
        for team, odd, pts, w_exp in rows:
            handle.write(
                f"{team},{meta[team]['name']},{meta[team]['conf']},"
                f"{meta[team]['div']},{odd:.6f},{pts:.4f},{w_exp:.4f}\n"
            )

    with games_path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("game_id,date,home,away,p_home\n")
        for game in games:
            handle.write(
                f"{game['id']},{game['date'].isoformat()},"
                f"{game['home']},{game['away']},{game['p_home']:.6f}\n"
            )

    snapshot = {
        "asof": date.today().isoformat(),
        "season_id": SEASON_ID,
        "prior_asof": PRIOR_ASOF.isoformat(),
        "n_sims": N_SIMS,
        "rng": RNG,
        "n_teams": len(teams),
        "n_games": len(games),
        "method": (
            "TeamState from 2025-26 season priors; moneyline via nhl_predict.predict; "
            "each game independent Bernoulli(p_home); 2 pts for a win, 0 for a loss "
            "(no OT/SO). Playoffs: top 3 per division + 2 wild cards per conference; "
            "tie-break points then wins. "
            + (
                "Summer 2026 roster moves applied via data/offseason_2026/adjustments.csv "
                "(goalie tandem sv/ga shift + role-based 5v5 xG% shift, see offseason_2026.py)."
                if args.offseason
                else "Summer 2026 roster moves not applied."
            )
        ),
        "top6_playoff_pct": {
            team: round(float(odds[teams.index(team)]), 6)
            for team in TOP6
            if team in teams
        },
        "outputs": {
            "teams": f"data/sims/playoff_odds_2026_27{suffix}.csv",
            "games": f"data/sims/playoff_odds_2026_27{suffix}_games.csv",
        },
    }
    if args.offseason:
        snapshot["offseason_adjustments"] = applied
    if args.age_k:
        snapshot["age_adjustment"] = {"k_pp_per_year": args.age_k, "xg5v5_shift_pp": age_applied}
    meta_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    label = (" + offseason" if args.offseason else "") + (f" + age k={args.age_k}" if args.age_k else "")
    print(f"\nPlayoff odds 2026-27 (10k sims, 2025-26 ratings{label})")
    for team, odd, pts, _w_exp in rows:
        star = " *" if team in TOP6 else ""
        print(f"  {team:3} {100 * odd:5.1f}%  ~{pts:.1f} pts  {meta[team]['div']}{star}")
    print(f"\nWrote {team_path}")
    print(f"Wrote {games_path}")
    print(f"Wrote {meta_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
