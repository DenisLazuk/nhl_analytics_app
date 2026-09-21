#!/usr/bin/env python
"""Бэктест возрастной компоненты для предсезонного прайора (вопрос из серии «Таблица сезона»).

Гипотеза: молодые команды растут, возрастные сдают, поэтому к прайору прошлого сезона
стоит добавить поправку на средний возраст состава.

Проверяем на переходах сезон S → S+1 (S = 2016…2024, девять переходов, ~11 000 матчей):

1. Уровень сезона (OLS, пул по переходам):
   Δочки% = a + b·(очки%_S − 0,5) + c·(возраст_S − средний по лиге).
   То же для Δ 5v5 xG%. Интересует c: п.п. за год возраста, с t-статистикой.
2. Уровень матча: та же модель, что в sim_playoff_odds (только прайоры S, без обновления
   по ходу сезона), предсказывает все матчи S+1. Сравниваем log-loss / Brier без поправки
   и с поправкой xg5v5 += k·(средний возраст − возраст команды), k из сетки, п.п. за год.
   k выбираем leave-one-season-out, чтобы не подгонять под выборку.

Возраст команды: средний возраст полевых на 1 января сезона, взвешенный по времени на льду
(матчи × среднее время; NHL API club-stats + skater/bios). Вратари не входят.

    python scripts/backtest_age.py            # печатает сводку, пишет data/sims/age_backtest_*.{csv,json}
                                              # + data/sims/team_ages_2025.csv для sim_playoff_odds --age-k

Источники: NHL API (кэш api_cache), MoneyPuck.com (mp_team_games_{season}.csv; недостающие сезоны
докачиваются одним проходом по all_teams.csv).
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from nhl_api.client import API_WEB, DATA_DIR, STATS_REST, get_json  # noqa: E402
from nhl_api.standings import get_standings  # noqa: E402
from nhl_api.team_stats import get_team_summary  # noqa: E402
from nhl_predict import (  # noqa: E402
    EN_PRIOR_ADJ,
    MP_CODE_FIX,
    MP_GBG_URL,
    MP_USECOLS,
    PRIOR_KEYS,
    UA,
    load_moneypuck_season,
)
from sim_playoff_odds import attach_p_home  # noqa: E402

OUT_DIR = DATA_DIR / "sims"
PRIOR_SEASONS = list(range(2016, 2025))  # S → outcome S+1 (2017…2025)
# Ориентир конца регулярки; standings/{date} пуст в плей-офф, поэтому идём назад по дням
SEASON_END_HINT = {
    2016: "2017-04-12", 2017: "2018-04-10", 2018: "2019-04-08", 2019: "2020-03-14",
    2020: "2021-05-21", 2021: "2022-05-03", 2022: "2023-04-16", 2023: "2024-04-20",
    2024: "2025-04-19", 2025: "2026-04-17",
}
ALIAS = {"UTA": "ARI"}  # прайор/возраст 2023-24 Аризоны → Юта 2024-25
K_GRID = [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0]  # п.п. xG% за год возраста
YOUNG, OLD = 25.0, 31.0


# ------------------------------------------------------------------ data

def ensure_mp_seasons(seasons: list[int]) -> None:
    """Один проход по MoneyPuck all_teams.csv для всех недостающих сезонов (формат как в nhl_predict)."""
    missing = [s for s in seasons if not (DATA_DIR / f"mp_team_games_{s}.csv").exists()]
    if not missing:
        return
    print(f"[data] downloading MoneyPuck seasons {missing} ...", file=sys.stderr, flush=True)
    parts: dict[int, list[pd.DataFrame]] = {s: [] for s in missing}
    with requests.get(MP_GBG_URL, headers=UA, timeout=900, stream=True) as r:
        r.raise_for_status()
        r.raw.decode_content = True
        for chunk in pd.read_csv(r.raw, usecols=MP_USECOLS, chunksize=200_000):
            sub = chunk[chunk["season"].isin(missing)
                        & chunk["situation"].isin(["all", "5on5"])
                        & (chunk["playoffGame"] == 0)]
            for s, part in sub.groupby("season"):
                parts[int(s)].append(part)
    for s, chunks in parts.items():
        df = pd.concat(chunks, ignore_index=True)
        df["team"] = df["team"].replace(MP_CODE_FIX)
        df.to_csv(DATA_DIR / f"mp_team_games_{s}.csv", index=False)
        print(f"[data] cached {len(df)} rows -> mp_team_games_{s}.csv", file=sys.stderr, flush=True)


def season_id(season: int) -> str:
    return f"{season}{season + 1}"


def final_standings(season: int) -> dict[str, dict]:
    """Итоговая таблица регулярки: первая непустая дата назад от ориентира."""
    asof = date.fromisoformat(SEASON_END_HINT[season])
    for _ in range(45):
        standings = get_standings(asof)
        if len(standings) >= 30:
            return standings
        asof -= timedelta(days=1)
    raise RuntimeError(f"no final standings for {season}")


def build_priors_for(season: int, standings: dict[str, dict]) -> dict[str, dict]:
    """То же, что nhl_predict.get_priors, но с явной итоговой таблицей (работает и для 2019-20)."""
    summary = get_team_summary(f"{season}-09-01", f"{season + 1}-07-31", standings)
    mp = load_moneypuck_season(season)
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
            "pp": sm["pp"], "pk": sm["pk"], "sv": sm["sv"],
            "xgf_pg": al["xGoalsFor"].sum() / len(al) if len(al) else 3.0,
            "xga_pg": al["xGoalsAgainst"].sum() / len(al) if len(al) else 3.0,
        }
    priors["__league__"] = {k: sum(p[k] for p in priors.values()) / len(priors) for k in PRIOR_KEYS}
    return priors


def team_ages(season: int) -> dict[str, dict]:
    """Средний возраст полевых на 1 января, взвешенный по времени на льду; доли <25 и ≥31."""
    bios = get_json(f"{STATS_REST}/skater/bios",
                    params={"limit": "-1", "cayenneExp": f"seasonId={season_id(season)} and gameTypeId=2"})
    birth = {row["playerId"]: row["birthDate"] for row in bios.get("data", []) if row.get("birthDate")}
    asof = date(season + 1, 1, 1)
    out: dict[str, dict] = {}
    for team in final_standings(season):
        try:
            skaters = get_json(f"{API_WEB}/club-stats/{team}/{season_id(season)}/2")["skaters"]
        except Exception as exc:  # noqa: BLE001 — старый код клуба без данных
            print(f"[age] {team} {season}: {exc}", file=sys.stderr)
            continue
        wsum = asum = young = old = 0.0
        for s in skaters:
            bd = birth.get(s["playerId"])
            if not bd:
                continue
            w = s["gamesPlayed"] * s["avgTimeOnIcePerGame"]
            age = (asof - date.fromisoformat(bd)).days / 365.25
            wsum += w
            asum += w * age
            young += w * (age < YOUNG)
            old += w * (age >= OLD)
        if wsum:
            out[team] = {"age": asum / wsum, "young_share": young / wsum, "old_share": old / wsum}
    return out


def schedule_results(season: int, teams: list[str]) -> list[dict]:
    by_id: dict[int, dict] = {}
    for team in teams:
        payload = get_json(f"{API_WEB}/club-schedule-season/{team}/{season_id(season)}")
        for g in payload.get("games") or []:
            if g.get("gameType") != 2 or g.get("gameState") not in ("OFF", "FINAL"):
                continue
            hs, as_ = g["homeTeam"].get("score"), g["awayTeam"].get("score")
            if hs is None or as_ is None or hs == as_:
                continue
            by_id[g["id"]] = {
                "id": g["id"],
                "date": datetime.strptime(g["gameDate"], "%Y-%m-%d").date(),
                "home": g["homeTeam"]["abbrev"],
                "away": g["awayTeam"]["abbrev"],
                "home_win": int(hs > as_),
            }
    return sorted(by_id.values(), key=lambda row: (row["date"], row["id"]))


def xg5v5_from_mp(season: int) -> dict[str, float]:
    mp = load_moneypuck_season(season)
    ev = mp[mp["situation"] == "5on5"].groupby("team")[
        ["scoreVenueAdjustedxGoalsFor", "scoreVenueAdjustedxGoalsAgainst"]].sum()
    return (ev.iloc[:, 0] / ev.sum(axis=1)).to_dict()


# ------------------------------------------------------------------ evaluation

def with_alias(mapping: dict, team: str):
    return mapping.get(team, mapping.get(ALIAS.get(team, ""), None))


def adjusted_priors(priors: dict, ages: dict[str, float], k: float) -> dict:
    mean_age = float(np.mean(list(ages.values())))
    out = {t: dict(p) for t, p in priors.items()}
    for team, age in ages.items():
        if team in out:
            out[team]["xg5v5"] += k / 100 * (mean_age - age)
    return out


def game_metrics(games: list[dict]) -> dict:
    p = np.clip(np.array([g["p_home"] for g in games]), 1e-6, 1 - 1e-6)
    y = np.array([g["home_win"] for g in games])
    return {
        "n": int(len(y)),
        "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
        "brier": float(np.mean((p - y) ** 2)),
        "accuracy": float(np.mean((p >= 0.5) == (y == 1))),
    }


def ols(y: np.ndarray, x: np.ndarray, names: list[str]) -> dict:
    """OLS с обычными SE; x без столбца константы."""
    X = np.column_stack([np.ones(len(y)), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    sigma2 = float(resid @ resid) / (n - k)
    cov = sigma2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return {
        "n": int(n),
        "r2": 1 - float(resid @ resid) / ss_tot if ss_tot else 0.0,
        "coef": {name: {"b": float(b), "se": float(s), "t": float(b / s) if s else 0.0}
                 for name, b, s in zip(["const", *names], beta, se, strict=True)},
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ensure_mp_seasons(list(range(PRIOR_SEASONS[0], PRIOR_SEASONS[-1] + 2)))

    rows: list[dict] = []
    per_season: dict[int, dict] = {}
    games_by_season: dict[int, list[dict]] = {}
    priors_by_season: dict[int, dict] = {}
    ages_by_season: dict[int, dict[str, float]] = {}

    for s in PRIOR_SEASONS:
        nxt = s + 1
        st_s, st_n = final_standings(s), final_standings(nxt)
        ages = team_ages(s)
        xg_s, xg_n = xg5v5_from_mp(s), xg5v5_from_mp(nxt)
        priors = build_priors_for(s, st_s)
        teams_next = sorted(st_n)
        # прайоры/возраст под новые коды (ARI → UTA)
        for team in teams_next:
            if team not in priors and ALIAS.get(team) in priors:
                priors[team] = priors[ALIAS[team]]
            if team not in ages and ALIAS.get(team) in ages:
                ages[team] = ages[ALIAS[team]]
        ages_num = {t: a["age"] for t, a in ages.items()}
        mean_age = float(np.mean(list(ages_num.values())))

        for team in teams_next:
            a = ages.get(team)
            if a is None or team not in xg_n or with_alias(xg_s, team) is None or with_alias(st_s, team) is None:
                continue  # новичок лиги (VGK 2017, SEA 2021) — нет прошлого сезона
            rows.append({
                "season": s, "team": team,
                "age": a["age"], "age_rel": a["age"] - mean_age,
                "young_share": a["young_share"], "old_share": a["old_share"],
                "pts_pct": with_alias(st_s, team)["point_pct"], "pts_pct_next": st_n[team]["point_pct"],
                "xg5v5": with_alias(xg_s, team), "xg5v5_next": xg_n[team],
            })

        games = schedule_results(nxt, teams_next)
        games_by_season[nxt] = games
        priors_by_season[nxt] = priors
        ages_by_season[nxt] = ages_num
        per_season[nxt] = {}
        for k in K_GRID:
            attach_p_home(games, adjusted_priors(priors, ages_num, k))
            per_season[nxt][k] = game_metrics(games)
        base, best_k = per_season[nxt][0.0], min(per_season[nxt], key=lambda kk: per_season[nxt][kk]["logloss"])
        print(
            f"{s}->{nxt}: teams {len(teams_next)}, games {base['n']}, mean age {mean_age:.1f}, "
            f"logloss k=0 {base['logloss']:.4f}, best k={best_k} {per_season[nxt][best_k]['logloss']:.4f}",
            flush=True,
        )

    table = pd.DataFrame(rows)
    table.to_csv(OUT_DIR / "age_backtest_teams.csv", index=False)

    # возраст составов 2025-26 — вход для sim_playoff_odds.py --age-k (что-если, не сценарий постов)
    current = team_ages(2025)
    cur_mean = float(np.mean([a["age"] for a in current.values()]))
    pd.DataFrame([
        {"team": t, "age": round(a["age"], 2), "age_rel": round(a["age"] - cur_mean, 2),
         "young_share": round(a["young_share"], 3), "old_share": round(a["old_share"], 3)}
        for t, a in sorted(current.items())
    ]).to_csv(OUT_DIR / "team_ages_2025.csv", index=False)

    # --- уровень сезона
    table["d_pts"] = table.pts_pct_next - table.pts_pct
    table["d_xg"] = 100 * (table.xg5v5_next - table.xg5v5)
    table["pts_c"] = table.pts_pct - 0.5
    table["xg_c"] = 100 * (table.xg5v5 - 0.5)
    reg = {
        "d_pts_on_age": ols(table.d_pts.to_numpy(), table[["pts_c", "age_rel"]].to_numpy(), ["pts_c", "age_rel"]),
        "d_xg_on_age": ols(table.d_xg.to_numpy(), table[["xg_c", "age_rel"]].to_numpy(), ["xg_c", "age_rel"]),
        "d_pts_on_shares": ols(table.d_pts.to_numpy(),
                               table[["pts_c", "young_share", "old_share"]].to_numpy(),
                               ["pts_c", "young_share", "old_share"]),
        "d_xg_on_shares": ols(table.d_xg.to_numpy(),
                              table[["xg_c", "young_share", "old_share"]].to_numpy(),
                              ["xg_c", "young_share", "old_share"]),
    }
    corr_age_next = float(np.corrcoef(table.age_rel, table.d_pts)[0, 1])

    # --- уровень матча: пул и leave-one-season-out
    pooled = {}
    for k in K_GRID:
        n = sum(per_season[t][k]["n"] for t in per_season)
        pooled[k] = {
            "n": n,
            "logloss": sum(per_season[t][k]["logloss"] * per_season[t][k]["n"] for t in per_season) / n,
            "brier": sum(per_season[t][k]["brier"] * per_season[t][k]["n"] for t in per_season) / n,
            "accuracy": sum(per_season[t][k]["accuracy"] * per_season[t][k]["n"] for t in per_season) / n,
        }
    loso_ll = loso_n = 0.0
    loso_choice = {}
    for held in per_season:
        others = [t for t in per_season if t != held]
        k_star = min(K_GRID, key=lambda kk: sum(per_season[t][kk]["logloss"] * per_season[t][kk]["n"]
                                                 for t in others))
        loso_choice[held] = k_star
        loso_ll += per_season[held][k_star]["logloss"] * per_season[held][k_star]["n"]
        loso_n += per_season[held][k_star]["n"]
    loso = {"logloss": loso_ll / loso_n, "n": int(loso_n), "k_by_season": loso_choice}

    summary = {
        "prior_seasons": PRIOR_SEASONS,
        "team_seasons": int(len(table)),
        "games": int(pooled[0.0]["n"]),
        "corr_age_rel_vs_d_pts": corr_age_next,
        "season_level": reg,
        "game_level_pooled": {str(k): v for k, v in pooled.items()},
        "game_level_by_season": {str(t): {str(k): v for k, v in d.items()} for t, d in per_season.items()},
        "loso": loso,
    }
    (OUT_DIR / "age_backtest_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # --- печать
    print(f"\nТеам-сезонов {len(table)}, матчей {pooled[0.0]['n']}, переходов {len(per_season)}")
    print(f"corr(возраст − лига, Δочки%) = {corr_age_next:+.3f}")
    for name, r in reg.items():
        c = r["coef"]
        print(f"\n{name}: n={r['n']} R²={r['r2']:.3f}")
        for var, v in c.items():
            print(f"  {var:12} b={v['b']:+.4f} se={v['se']:.4f} t={v['t']:+.2f}")
    print("\nМатчи S+1 по прайорам S, поправка xg5v5 += k·(ср. возраст − возраст):")
    print("  k     logloss   brier    acc")
    for k, m in pooled.items():
        print(f"  {k:<5} {m['logloss']:.5f}  {m['brier']:.5f}  {m['accuracy']:.4f}")
    print(f"LOSO: logloss {loso['logloss']:.5f} (k по сезонам {loso['k_by_season']}) "
          f"против k=0 {pooled[0.0]['logloss']:.5f}")
    print(f"\nВозраст 2025-26: лига {cur_mean:.1f}; "
          + " · ".join(f"{t} {a['age']:.1f}" for t, a in sorted(current.items(), key=lambda kv: kv[1]['age'])))
    print(f"\nWrote {OUT_DIR / 'age_backtest_teams.csv'}, age_backtest_summary.json, team_ages_2025.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
