#!/usr/bin/env python
"""NHL game predictor v0.1 (NHL Analytics App).

Collects team stats strictly BEFORE the slate date (as-of snapshot) from:
  * NHL stats REST API  - season aggregates (GF/GA, PP%, PK%, shots, FOW%)
  * NHL api-web         - standings as-of date (record, last-10, playoff race), scores
  * MoneyPuck           - game-by-game team xG data + shot-level empty-net goals

v0.1 model changes vs v0:
  * empty-net goals excluded from scoring rates; expected EN goals added back
    to the total as a league as-of-date average
  * team ratings shrunk toward previous-season prior: w = GP / (GP + 20)
  * recency blend for totals: 70% season rates + 30% last-15 games
  * motivation flag from playoff race (eliminated / fading / clinched)

Usage:
  python scripts/nhl_predict.py --date 2026-03-31
  python scripts/nhl_predict.py --date 2026-03-31 --games BUF-NYI,WSH-PHI --compare
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import io
import json
import math
import sys
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0 (NHL Analytics App v0.1)"}
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
API_CACHE_DIR = DATA_DIR / "api_cache"

MP_GBG_URL = "https://moneypuck.com/moneypuck/playerData/careers/gameByGame/all_teams.csv"
MP_SHOTS_URL = "https://moneypuck.com/moneypuck/playerData/shots/shots_{season}.zip"
MP_USECOLS = [
    "season", "team", "opposingTeam", "home_or_away", "gameDate", "gameId", "situation",
    "playoffGame", "xGoalsFor", "xGoalsAgainst",
    "scoreVenueAdjustedxGoalsFor", "scoreVenueAdjustedxGoalsAgainst",
    "goalsFor", "goalsAgainst", "shotsOnGoalFor", "shotsOnGoalAgainst",
]
# Old-style MoneyPuck codes -> standard abbrevs
MP_CODE_FIX = {"T.B": "TBL", "N.J": "NJD", "S.J": "SJS", "L.A": "LAK"}
NAME_ALIASES = {"Utah Hockey Club": "UTA", "Utah Mammoth": "UTA"}

# --- Model weights (logit scale) - hand-tuned v0.1, see METRICS.md ---
W_XG5V5 = 6.0        # season 5v5 xG% (score/venue adjusted, shrunk)
W_GDIFF = 0.35       # EN-adjusted goal differential per game (shrunk)
W_SPECIAL = 1.5      # special teams index (PP% + PK% - 1, shrunk)
W_SAVE = 8.0         # team save% (shrunk)
W_L10PTS = 0.8       # last-10 point%
W_L10XG = 2.0        # last-10 5v5 xG%
HOME_ADV = 0.18      # ~54.5% baseline for home team
B2B_PEN = 0.15       # back-to-back penalty
LAYOFF_DAYS = 8      # rest of this many days or more = long layoff (rust risk)
RUST_PEN = 0.08      # penalty for the first game after a long layoff
DELTA_SCALE = 0.30   # global logit temperature, fitted on Oct-Dec 2025,
                     # validated on Jan-Apr 2026 (Brier 0.250 -> 0.243)
K_SHRINK = 20        # rating = GP/(GP+K) * current + prior otherwise
MOTIV_PEN = {"out": -0.20, "fading": -0.10, "safe": -0.05, None: 0.0}
EN_PRIOR_ADJ = 0.15  # flat EN goals/game subtracted from prior-season GF/GA rates
LEAGUE_EN_DEFAULT = 0.30  # expected EN goals per game before enough season data
TOTAL_W_SEASON = 0.7      # season vs last-15 blend for scoring rates
TOTAL_W_GOALS = 0.65      # goals-based vs xG-based blend for the total


def get_json(url: str, params: dict | None = None, use_cache: bool = True) -> dict:
    """GET with a local file cache (all our queries are historical snapshots)."""
    key = hashlib.md5(f"{url}|{json.dumps(params, sort_keys=True)}".encode()).hexdigest()
    cache = API_CACHE_DIR / f"{key}.json"
    if use_cache and cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    r = requests.get(url, params=params, headers=UA, timeout=60)
    r.raise_for_status()
    data = r.json()
    if use_cache:
        API_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data), encoding="utf-8")
    return data


# ---------------------------------------------------------------- NHL api-web

def get_slate(slate_date: date) -> list[dict]:
    """Regular-season games scheduled on the slate date (NHL/ET calendar date)."""
    d = get_json(f"https://api-web.nhle.com/v1/score/{slate_date.isoformat()}")
    games = []
    for g in d.get("games", []):
        if g.get("gameType", 2) != 2:
            continue
        games.append({
            "home": g["homeTeam"]["abbrev"],
            "away": g["awayTeam"]["abbrev"],
            "home_score": g["homeTeam"].get("score"),
            "away_score": g["awayTeam"].get("score"),
            "outcome": (g.get("gameOutcome") or {}).get("lastPeriodType"),
            "state": g.get("gameState"),
        })
    return games


def get_standings(asof: date) -> dict[str, dict]:
    """Standings snapshot after all games of `asof` date, with playoff-race motivation."""
    d = get_json(f"https://api-web.nhle.com/v1/standings/{asof.isoformat()}")
    out = {}
    for row in d.get("standings", []):
        abbrev = row["teamAbbrev"]["default"]
        l10_gp = row.get("l10Wins", 0) + row.get("l10Losses", 0) + row.get("l10OtLosses", 0)
        l10_pts = 2 * row.get("l10Wins", 0) + row.get("l10OtLosses", 0)
        out[abbrev] = {
            "name": row["teamName"]["default"],
            "gp": row.get("gamesPlayed", 0),
            "points": row.get("points", 0),
            "conference": row.get("conferenceAbbrev", "?"),
            "clinch": row.get("clinchIndicator", ""),
            "record": f"{row.get('wins', 0)}-{row.get('losses', 0)}-{row.get('otLosses', 0)}",
            "point_pct": row.get("pointPctg", 0.5),
            "l10_record": f"{row.get('l10Wins', 0)}-{row.get('l10Losses', 0)}-{row.get('l10OtLosses', 0)}",
            "l10_pts_pct": (l10_pts / (2 * l10_gp)) if l10_gp else 0.5,
        }
    add_motivation(out)
    return out


def add_motivation(standings: dict[str, dict]) -> None:
    """Playoff-race status per team: out / fading / safe / None (in the race)."""
    by_conf: dict[str, list[int]] = {}
    for st in standings.values():
        by_conf.setdefault(st["conference"], []).append(st["points"])
    for st in standings.values():
        pts_sorted = sorted(by_conf[st["conference"]], reverse=True)
        line = pts_sorted[7] if len(pts_sorted) >= 8 else 0    # 8th seed proxy
        ninth = pts_sorted[8] if len(pts_sorted) >= 9 else 0
        remaining = max(82 - st["gp"], 0)
        behind = line - st["points"]
        lead = st["points"] - ninth
        if st["clinch"] == "e" or behind > 2 * remaining:
            st["motiv"] = "out"
        elif behind > 1.2 * remaining:
            st["motiv"] = "fading"
        elif st["clinch"] in ("x", "y", "p", "z") or lead > 2 * remaining:
            st["motiv"] = "safe"
        else:
            st["motiv"] = None


def teams_played_on(d: date) -> set[str]:
    games = get_slate(d)
    return {g["home"] for g in games} | {g["away"] for g in games}


# ------------------------------------------------------------- NHL stats REST

def _map_franchise(fname: str, name_to_abbrev: dict[str, str]) -> str | None:
    if fname in name_to_abbrev:
        return name_to_abbrev[fname]
    if fname in NAME_ALIASES:
        return NAME_ALIASES[fname]
    match = difflib.get_close_matches(fname, list(name_to_abbrev), n=1, cutoff=0.4)
    return name_to_abbrev[match[0]] if match else None


def get_team_summary(date_from: str, date_to: str,
                     standings: dict[str, dict]) -> dict[str, dict]:
    """Team summary aggregated over regular-season games in [date_from, date_to]."""
    params = {
        "isAggregate": "true",
        "isGame": "true",
        "limit": "-1",
        "cayenneExp": (
            f"gameDate<='{date_to} 23:59:59' and gameDate>='{date_from}' and gameTypeId=2"
        ),
    }
    d = get_json("https://api.nhle.com/stats/rest/en/team/summary", params=params)
    name_to_abbrev = {v["name"]: k for k, v in standings.items()}
    out = {}
    for row in d.get("data", []):
        abbrev = _map_franchise(row.get("franchiseName", ""), name_to_abbrev)
        if abbrev is None:
            continue
        sa_pg = row.get("shotsAgainstPerGame") or 0.0
        ga_pg = row.get("goalsAgainstPerGame") or 0.0
        out[abbrev] = {
            "gp": row.get("gamesPlayed", 0),
            "gf_pg": row.get("goalsForPerGame", 0.0),
            "ga_pg": ga_pg,
            "sf_pg": row.get("shotsForPerGame", 0.0),
            "sa_pg": sa_pg,
            "pp": row.get("powerPlayPct", 0.0),
            "pk": row.get("penaltyKillPct", 0.0),
            "fow": row.get("faceoffWinPct", 0.0),
            "sv": (1.0 - ga_pg / sa_pg) if sa_pg else 0.9,
        }
    return out


def get_team_summary_asof(slate_date: date, standings: dict[str, dict]) -> dict[str, dict]:
    cutoff = (slate_date - timedelta(days=1)).isoformat()
    return get_team_summary(f"{slate_date.year - 1}-09-01", cutoff, standings)


# ------------------------------------------------------------------ MoneyPuck

def load_moneypuck_season(season: int, refresh: bool = False) -> pd.DataFrame:
    """Game-by-game team data for one season (cached locally after first download)."""
    DATA_DIR.mkdir(exist_ok=True)
    cache = DATA_DIR / f"mp_team_games_{season}.csv"
    if cache.exists() and not refresh:
        df = pd.read_csv(cache)
        if "gameId" in df.columns:
            return df
        print("[data] cache is from an older version, re-downloading", file=sys.stderr)
    print(f"[data] downloading MoneyPuck game-by-game data (season {season}) ...",
          file=sys.stderr)
    chunks = []
    with requests.get(MP_GBG_URL, headers=UA, timeout=600, stream=True) as r:
        r.raise_for_status()
        r.raw.decode_content = True  # server sends gzip
        for chunk in pd.read_csv(r.raw, usecols=MP_USECOLS, chunksize=200_000):
            part = chunk[(chunk["season"] == season)
                         & (chunk["situation"].isin(["all", "5on5"]))
                         & (chunk["playoffGame"] == 0)]
            if len(part):
                chunks.append(part)
    df = pd.concat(chunks, ignore_index=True)
    df["team"] = df["team"].replace(MP_CODE_FIX)
    df.to_csv(cache, index=False)
    print(f"[data] cached {len(df)} rows -> {cache}", file=sys.stderr)
    return df


def load_en_goals(season: int, mp: pd.DataFrame, refresh: bool = False) -> pd.DataFrame:
    """Empty-net goals per (gameId, team) with gameDate, from MoneyPuck shot data."""
    DATA_DIR.mkdir(exist_ok=True)
    cache = DATA_DIR / f"en_goals_{season}.csv"
    if cache.exists() and not refresh:
        return pd.read_csv(cache)
    print(f"[data] downloading MoneyPuck shot data (season {season}) ...", file=sys.stderr)
    r = requests.get(MP_SHOTS_URL.format(season=season), headers=UA, timeout=600)
    r.raise_for_status()
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    with zf.open(zf.namelist()[0]) as f:
        shots = pd.read_csv(f, usecols=["game_id", "homeTeamCode", "awayTeamCode",
                                        "team", "goal", "shotOnEmptyNet", "isPlayoffGame"])
    en = shots[(shots["goal"] == 1) & (shots["shotOnEmptyNet"] == 1)
               & (shots["isPlayoffGame"] == 0)].copy()
    en["gameId"] = season * 1_000_000 + en["game_id"]
    en["team"] = en["homeTeamCode"].where(en["team"] == "HOME", en["awayTeamCode"])
    en_counts = en.groupby(["gameId", "team"]).size().rename("en_for").reset_index()

    base = mp[mp["situation"] == "all"][["gameId", "team", "opposingTeam", "gameDate"]].copy()
    base["opposingTeam"] = base["opposingTeam"].replace(MP_CODE_FIX)
    base = base.merge(en_counts, on=["gameId", "team"], how="left")
    base = base.merge(
        en_counts.rename(columns={"team": "opposingTeam", "en_for": "en_against"}),
        on=["gameId", "opposingTeam"], how="left")
    base[["en_for", "en_against"]] = base[["en_for", "en_against"]].fillna(0).astype(int)
    base.to_csv(cache, index=False)
    print(f"[data] cached EN goals: {int(base['en_for'].sum())} goals "
          f"in {base['gameId'].nunique()} games -> {cache}", file=sys.stderr)
    return base


def league_en_asof(en: pd.DataFrame, slate_date: date) -> float:
    """League-average EN goals per game (both teams) over games before the slate date."""
    cutoff = int(slate_date.strftime("%Y%m%d"))
    past = en[en["gameDate"] < cutoff]
    n_games = past["gameId"].nunique()
    if n_games < 50:
        return LEAGUE_EN_DEFAULT
    return past["en_for"].sum() / n_games


def mp_features(df: pd.DataFrame, en: pd.DataFrame, team: str, slate_date: date) -> dict:
    cutoff = int(slate_date.strftime("%Y%m%d"))
    t = df[(df["team"] == team) & (df["gameDate"] < cutoff)]
    ev = t[t["situation"] == "5on5"].sort_values("gameDate")
    al = t[t["situation"] == "all"].sort_values("gameDate")
    e = en[(en["team"] == team) & (en["gameDate"] < cutoff)]
    if ev.empty or al.empty:
        return {"xg5v5": 0.5, "xg5v5_l10": 0.5, "xgf_pg": 3.0, "xga_pg": 3.0,
                "gf_l15": 3.0, "ga_l15": 3.0, "en_for_pg": 0.0, "en_against_pg": 0.0,
                "mp_gp": 0, "rest_days": None}
    last_game = datetime.strptime(str(int(al["gameDate"].max())), "%Y%m%d").date()

    def xg_share(rows: pd.DataFrame) -> float:
        xf = rows["scoreVenueAdjustedxGoalsFor"].sum()
        xa = rows["scoreVenueAdjustedxGoalsAgainst"].sum()
        return xf / (xf + xa) if (xf + xa) else 0.5

    al_en = al.merge(e[["gameId", "en_for", "en_against"]], on="gameId", how="left")
    al_en[["en_for", "en_against"]] = al_en[["en_for", "en_against"]].fillna(0)
    tail = al_en.tail(15)
    return {
        "xg5v5": xg_share(ev),
        "xg5v5_l10": xg_share(ev.tail(10)),
        "xgf_pg": al["xGoalsFor"].sum() / len(al),
        "xga_pg": al["xGoalsAgainst"].sum() / len(al),
        "gf_l15": (tail["goalsFor"] - tail["en_for"]).mean(),
        "ga_l15": (tail["goalsAgainst"] - tail["en_against"]).mean(),
        "en_for_pg": e["en_for"].sum() / len(al),
        "en_against_pg": e["en_against"].sum() / len(al),
        "mp_gp": len(al),
        "rest_days": (slate_date - last_game).days,
    }


# --------------------------------------------------------------------- Priors

PRIOR_KEYS = ("xg5v5", "gf_pg", "ga_pg", "pp", "pk", "sv", "xgf_pg", "xga_pg")


def get_priors(prev_season: int, refresh: bool = False) -> dict[str, dict]:
    """Previous-season full-year team metrics used as shrinkage priors."""
    end = date(prev_season + 1, 4, 30)
    # walk back to a date with a full standings table (end of prev regular season)
    prev_standings: dict[str, dict] = {}
    for back in range(0, 30, 5):
        prev_standings = get_standings(end - timedelta(days=back))
        if len(prev_standings) >= 30:
            break
    summary = get_team_summary(f"{prev_season}-09-01", f"{prev_season + 1}-07-01",
                               prev_standings)
    mp = load_moneypuck_season(prev_season, refresh=refresh)
    priors = {}
    for abbrev, sm in summary.items():
        ev = mp[(mp["team"] == abbrev) & (mp["situation"] == "5on5")]
        al = mp[(mp["team"] == abbrev) & (mp["situation"] == "all")]
        xf = ev["scoreVenueAdjustedxGoalsFor"].sum()
        xa = ev["scoreVenueAdjustedxGoalsAgainst"].sum()
        priors[abbrev] = {
            "xg5v5": xf / (xf + xa) if (xf + xa) else 0.5,
            "gf_pg": sm["gf_pg"] - EN_PRIOR_ADJ,
            "ga_pg": sm["ga_pg"] - EN_PRIOR_ADJ,
            "pp": sm["pp"], "pk": sm["pk"], "sv": sm["sv"],
            "xgf_pg": al["xGoalsFor"].sum() / len(al) if len(al) else 3.0,
            "xga_pg": al["xGoalsAgainst"].sum() / len(al) if len(al) else 3.0,
        }
    league = {k: sum(p[k] for p in priors.values()) / len(priors) for k in PRIOR_KEYS}
    priors["__league__"] = league
    return priors


# ---------------------------------------------------------------------- Model

@dataclass
class TeamState:
    abbrev: str
    record: str
    l10_record: str
    l10_pts_pct: float
    gf_adj: float        # season GF/game excl. EN goals, shrunk to prior
    ga_adj: float
    gf_l15: float        # last-15 GF/game excl. EN goals (raw)
    ga_l15: float
    pp: float
    pk: float
    sv: float
    xg5v5: float
    xg5v5_l10: float
    xgf_pg: float
    xga_pg: float
    b2b: bool
    motiv: str | None
    gp: int
    rest_days: int | None

    @property
    def long_layoff(self) -> bool:
        return self.rest_days is not None and self.rest_days >= LAYOFF_DAYS


def build_state(abbrev: str, standings: dict, summary: dict, mp: pd.DataFrame,
                en: pd.DataFrame, priors: dict, slate_date: date,
                played_yesterday: set[str]) -> TeamState:
    st = standings.get(abbrev) or {
        "record": "0-0-0", "l10_record": "0-0-0", "l10_pts_pct": 0.5, "motiv": None}
    prior = priors.get(abbrev, priors["__league__"])
    f = mp_features(mp, en, abbrev, slate_date)
    sm = summary.get(abbrev)
    gp = sm["gp"] if sm else 0
    w = gp / (gp + K_SHRINK)

    def shrink(current: float, key: str) -> float:
        return w * current + (1 - w) * prior[key]

    if sm:
        cur = {
            "gf_pg": sm["gf_pg"] - f["en_for_pg"],
            "ga_pg": sm["ga_pg"] - f["en_against_pg"],
            "pp": sm["pp"], "pk": sm["pk"], "sv": sm["sv"],
        }
    else:  # season not started for this team: pure prior
        cur = {k: prior[k] for k in ("gf_pg", "ga_pg", "pp", "pk", "sv")}

    return TeamState(
        abbrev=abbrev, record=st["record"], l10_record=st["l10_record"],
        l10_pts_pct=st["l10_pts_pct"],
        gf_adj=shrink(cur["gf_pg"], "gf_pg"), ga_adj=shrink(cur["ga_pg"], "ga_pg"),
        gf_l15=f["gf_l15"] if f["mp_gp"] else prior["gf_pg"],
        ga_l15=f["ga_l15"] if f["mp_gp"] else prior["ga_pg"],
        pp=shrink(cur["pp"], "pp"), pk=shrink(cur["pk"], "pk"),
        sv=shrink(cur["sv"], "sv"),
        xg5v5=shrink(f["xg5v5"] if f["mp_gp"] else prior["xg5v5"], "xg5v5"),
        xg5v5_l10=f["xg5v5_l10"] if f["mp_gp"] else prior["xg5v5"],
        xgf_pg=shrink(f["xgf_pg"] if f["mp_gp"] else prior["xgf_pg"], "xgf_pg"),
        xga_pg=shrink(f["xga_pg"] if f["mp_gp"] else prior["xga_pg"], "xga_pg"),
        b2b=abbrev in played_yesterday,
        motiv=st.get("motiv"),
        gp=gp,
        rest_days=f["rest_days"],
    )


def predict(h: TeamState, a: TeamState, league_en: float) -> dict:
    contribs = {
        "xg5v5": W_XG5V5 * (h.xg5v5 - a.xg5v5),
        "gdiff": W_GDIFF * ((h.gf_adj - h.ga_adj) - (a.gf_adj - a.ga_adj)),
        "special": W_SPECIAL * ((h.pp + h.pk - 1.0) - (a.pp + a.pk - 1.0)),
        "save": W_SAVE * (h.sv - a.sv),
        "l10pts": W_L10PTS * (h.l10_pts_pct - a.l10_pts_pct),
        "l10xg": W_L10XG * (h.xg5v5_l10 - a.xg5v5_l10),
        "home": HOME_ADV,
        "b2b": -B2B_PEN * h.b2b + B2B_PEN * a.b2b,
        "rust": -RUST_PEN * h.long_layoff + RUST_PEN * a.long_layoff,
        "motiv": MOTIV_PEN[h.motiv] - MOTIV_PEN[a.motiv],
    }
    delta = DELTA_SCALE * sum(contribs.values())
    p_home = 1.0 / (1.0 + math.exp(-delta))

    h_off = TOTAL_W_SEASON * h.gf_adj + (1 - TOTAL_W_SEASON) * h.gf_l15
    h_def = TOTAL_W_SEASON * h.ga_adj + (1 - TOTAL_W_SEASON) * h.ga_l15
    a_off = TOTAL_W_SEASON * a.gf_adj + (1 - TOTAL_W_SEASON) * a.gf_l15
    a_def = TOTAL_W_SEASON * a.ga_adj + (1 - TOTAL_W_SEASON) * a.ga_l15
    goals_based = 0.5 * (h_off + a_def) + 0.5 * (a_off + h_def)
    xg_based = 0.5 * (h.xgf_pg + a.xga_pg) + 0.5 * (a.xgf_pg + h.xga_pg)
    total = (TOTAL_W_GOALS * goals_based + (1 - TOTAL_W_GOALS) * xg_based
             + league_en - 0.15 * (h.b2b + a.b2b))

    margin = abs(p_home - 0.5)
    confidence = "high" if margin >= 0.08 else "medium" if margin >= 0.03 else "low"
    if min(h.gp, a.gp) < 10:  # early season: never claim high confidence
        confidence = "low" if confidence == "high" else confidence
    if (h.long_layoff or a.long_layoff) and confidence == "high":
        confidence = "medium"  # first game after a long break is a risk game
    return {"p_home": p_home, "total": total, "confidence": confidence,
            "contribs": contribs}


MOTIV_TEXT = {"out": "out of playoff race", "fading": "fading from playoff race",
              "safe": "playoff spot locked"}


def why_factors(h: TeamState, a: TeamState, contribs: dict) -> list[str]:
    """Human-readable top factors, ordered by absolute contribution."""
    def side(c: float) -> TeamState:
        return h if c > 0 else a

    texts = {}
    c = contribs["xg5v5"]
    t, o = (h, a) if c > 0 else (a, h)
    texts["xg5v5"] = (f"{t.abbrev} stronger 5v5 xG "
                      f"({t.xg5v5:.1%} vs {o.xg5v5:.1%} season)")
    c = contribs["l10xg"]
    t, o = (h, a) if c > 0 else (a, h)
    texts["l10xg"] = (f"{t.abbrev} better 5v5 xG trend last 10 "
                      f"({t.xg5v5_l10:.1%} vs {o.xg5v5_l10:.1%})")
    c = contribs["special"]
    t = side(c)
    texts["special"] = (f"{t.abbrev} better special teams "
                        f"(PP {t.pp:.1%} / PK {t.pk:.1%})")
    c = contribs["save"]
    t, o = (h, a) if c > 0 else (a, h)
    texts["save"] = (f"{t.abbrev} goaltending edge "
                     f"(team Sv% {t.sv:.3f} vs {o.sv:.3f})")
    c = contribs["l10pts"]
    t, o = (h, a) if c > 0 else (a, h)
    texts["l10pts"] = f"{t.abbrev} hotter form ({t.l10_record} vs {o.l10_record} last 10)"
    c = contribs["gdiff"]
    t = side(c)
    texts["gdiff"] = (f"{t.abbrev} better EN-adjusted goal differential "
                      f"({t.gf_adj:.2f} GF / {t.ga_adj:.2f} GA per game)")

    ranked = sorted(
        (k for k in texts if abs(contribs[k]) > 0.02),
        key=lambda k: abs(contribs[k]), reverse=True)
    out = [texts[k] for k in ranked[:4]]
    for t in (h, a):
        if t.motiv:
            out.append(f"{t.abbrev} {MOTIV_TEXT[t.motiv]}")
        if t.b2b:
            out.append(f"{t.abbrev} on back-to-back")
        if t.long_layoff:
            out.append(f"{t.abbrev} first game after a {t.rest_days}-day break")
    out.append(f"home ice {h.abbrev}")
    return out


# ----------------------------------------------------------------- Slate glue

def season_for(slate_date: date) -> int:
    return slate_date.year - 1 if slate_date.month < 9 else slate_date.year


def load_context(slate_date: date, refresh: bool = False) -> dict:
    """Everything needed to predict a slate on the given date."""
    season = season_for(slate_date)
    asof = slate_date - timedelta(days=1)
    standings = get_standings(asof)
    summary = get_team_summary_asof(slate_date, standings) if standings else {}
    mp = load_moneypuck_season(season, refresh=refresh)
    en = load_en_goals(season, mp, refresh=refresh)
    priors = get_priors(season - 1, refresh=False)
    return {
        "slate_date": slate_date,
        "standings": standings,
        "summary": summary,
        "mp": mp,
        "en": en,
        "priors": priors,
        "league_en": league_en_asof(en, slate_date),
        "played_yesterday": teams_played_on(asof),
    }


def predict_game(ctx: dict, home: str, away: str) -> dict:
    h = build_state(home, ctx["standings"], ctx["summary"], ctx["mp"], ctx["en"],
                    ctx["priors"], ctx["slate_date"], ctx["played_yesterday"])
    a = build_state(away, ctx["standings"], ctx["summary"], ctx["mp"], ctx["en"],
                    ctx["priors"], ctx["slate_date"], ctx["played_yesterday"])
    pred = predict(h, a, ctx["league_en"])
    lean = h.abbrev if pred["p_home"] >= 0.5 else a.abbrev
    return {"h": h, "a": a, "pred": pred, "lean": lean}


# ----------------------------------------------------------------------- Main

def parse_games_arg(arg: str) -> list[tuple[str, str]]:
    """'BUF-NYI,WSH-PHI' -> [(home, away), ...]"""
    pairs = []
    for item in arg.split(","):
        home, away = item.strip().upper().split("-")
        pairs.append((home, away))
    return pairs


def main() -> None:
    ap = argparse.ArgumentParser(description="NHL game predictor v0.1")
    ap.add_argument("--date", required=True, help="slate date YYYY-MM-DD (NHL/ET calendar)")
    ap.add_argument("--games", help="HOME-AWAY pairs, e.g. BUF-NYI,WSH-PHI (default: full slate)")
    ap.add_argument("--compare", action="store_true", help="compare with actual results")
    ap.add_argument("--refresh-cache", action="store_true", help="re-download MoneyPuck data")
    args = ap.parse_args()

    slate_date = date.fromisoformat(args.date)
    print(f"[data] snapshot of team stats as of end of {slate_date - timedelta(days=1)} "
          f"(games strictly before {slate_date})", file=sys.stderr)
    slate = get_slate(slate_date)
    ctx = load_context(slate_date, refresh=args.refresh_cache)

    if args.games:
        wanted = parse_games_arg(args.games)
        by_pair = {(g["home"], g["away"]): g for g in slate}
        games = []
        for home, away in wanted:
            g = by_pair.get((home, away)) or by_pair.get((away, home))
            if g is None:
                print(f"[warn] {home}-{away}: game not found on {slate_date}, skipping",
                      file=sys.stderr)
                continue
            games.append(g)
    else:
        games = slate

    results = []
    for g in games:
        r = predict_game(ctx, g["home"], g["away"])
        r["g"] = g
        results.append(r)
        h, a, pred = r["h"], r["a"], r["pred"]
        print(f"\n> {h.abbrev} vs {a.abbrev}")
        print(f"> Win probability: {h.abbrev} {pred['p_home']:.0%} / "
              f"{a.abbrev} {1 - pred['p_home']:.0%}")
        print(f"> Model lean: {r['lean']}")
        print(f"> Total goals: {pred['total']:.1f}")
        print(f"> Why: {', '.join(why_factors(h, a, pred['contribs']))}.")
        print(f"> Confidence: {pred['confidence']}.")

    if args.compare:
        print("\n" + "=" * 78)
        print("COMPARISON: prediction vs actual result")
        print("=" * 78)
        correct = 0
        graded = 0
        brier = 0.0
        mae_total = 0.0
        for r in results:
            g, pred = r["g"], r["pred"]
            if g["home_score"] is None or g["state"] not in ("OFF", "FINAL"):
                print(f"{g['home']} vs {g['away']}: game not finished yet")
                continue
            graded += 1
            actual_total = g["home_score"] + g["away_score"]
            winner = g["home"] if g["home_score"] > g["away_score"] else g["away"]
            hit = winner == r["lean"]
            correct += hit
            p_win = pred["p_home"] if winner == g["home"] else 1 - pred["p_home"]
            brier += (1 - p_win) ** 2
            mae_total += abs(pred["total"] - actual_total)
            print(f"{g['home']} {g['home_score']} : {g['away_score']} {g['away']} "
                  f"({g['outcome']}) | lean {r['lean']} "
                  f"({max(pred['p_home'], 1 - pred['p_home']):.0%}) -> "
                  f"{'HIT' if hit else 'MISS'} | total pred {pred['total']:.1f} "
                  f"vs fact {actual_total} | confidence {pred['confidence']}")
        if graded:
            print("-" * 78)
            print(f"Moneyline accuracy: {correct}/{graded} ({correct / graded:.0%}) | "
                  f"Brier: {brier / graded:.3f} | "
                  f"Total goals MAE: {mae_total / graded:.2f}")


if __name__ == "__main__":
    main()
