"""Reproducible Sports.ru schedule study; separate from the prediction model."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "schedule_fatigue"
SEASONS = range(2021, 2026)

HOME_CITIES = {
    "ANA": ("Anaheim", "US"), "ARI": ("Glendale", "US"),
    "BOS": ("Boston", "US"), "BUF": ("Buffalo", "US"),
    "CAR": ("Raleigh", "US"), "CBJ": ("Columbus", "US"),
    "CGY": ("Calgary", "CA"), "CHI": ("Chicago", "US"),
    "COL": ("Denver", "US"), "DAL": ("Dallas", "US"),
    "DET": ("Detroit", "US"), "EDM": ("Edmonton", "CA"),
    "FLA": ("Sunrise", "US"), "LAK": ("Los Angeles", "US"),
    "MIN": ("Saint Paul", "US"), "MTL": ("Montreal", "CA"),
    "NJD": ("Newark", "US"), "NSH": ("Nashville", "US"),
    "NYI": ("Elmont", "US"), "NYR": ("New York City", "US"),
    "OTT": ("Kanata", "CA"), "PHI": ("Philadelphia", "US"),
    "PIT": ("Pittsburgh", "US"), "SEA": ("Seattle", "US"),
    "SJS": ("San Jose", "US"), "STL": ("St. Louis", "US"),
    "TBL": ("Tampa", "US"), "TOR": ("Toronto", "CA"),
    "UTA": ("Salt Lake City", "US"), "VAN": ("Vancouver", "CA"),
    "VGK": ("Las Vegas", "US"), "WPG": ("Winnipeg", "CA"),
    "WSH": ("Washington", "US"),
}
VENUE_CITIES = {
    "Mullett Arena": ("Tempe", "US"),
    "Avicii Arena": ("Stockholm", "SE"),
    "Nokia Arena": ("Tampere", "FI"),
    "O2 Czech Republic": ("Prague", "CZ"),
    "Tim Hortons Field": ("Hamilton", "CA"),
    "MetLife Stadium": ("East Rutherford", "US"),
    "Target Field": ("Minneapolis", "US"),
    "loanDepot park": ("Miami", "US"),
}


def geography() -> dict:
    path = OUT / "cities.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    url = "https://download.geonames.org/export/dump/cities5000.zip"
    response = requests.get(url, timeout=90)
    response.raise_for_status()
    with ZipFile(io.BytesIO(response.content)) as archive:
        cities = pd.read_csv(archive.open("cities5000.txt"), sep="\t", header=None,
                             dtype={8: str}, low_memory=False)
    locations = {}
    for city, country in sorted(set(HOME_CITIES.values()) | set(VENUE_CITIES.values())):
        matches = cities[(cities[2] == city) & (cities[8] == country)]
        if matches.empty:
            raise ValueError(f"GeoNames city not found: {city}, {country}")
        row = matches.sort_values(14, ascending=False).iloc[0]
        locations[f"{city}|{country}"] = {
            "latitude": float(row[4]), "longitude": float(row[5]),
            "geoname_id": int(row[0]), "source": url,
        }
    path.write_text(json.dumps(locations, indent=2), encoding="utf-8")
    return locations


def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = np.radians([lat1, lon1, lat2, lon2])
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def timezone_change(previous: str, current: str, instant: pd.Timestamp) -> float:
    # Compare both zones at the same instant: DST itself is not travel.
    old = instant.tz_convert(ZoneInfo(previous)).utcoffset()
    new = instant.tz_convert(ZoneInfo(current)).utcoffset()
    return (new - old).total_seconds() / 3600


def collect() -> pd.DataFrame:
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "nhl_games.json"
    if target.exists():
        return pd.DataFrame(json.loads(target.read_text(encoding="utf-8")))
    mp = pd.concat(pd.read_csv(ROOT / "data" / f"mp_team_games_{s}.csv")
                   for s in SEASONS)
    expected = set(mp.gameId.astype(int))
    games = {}
    source_urls = []
    dates = pd.to_datetime(mp.gameDate.astype(str)).dt.strftime("%Y-%m-%d").unique()
    with requests.Session() as session:
        for i, date in enumerate(sorted(dates)):
            url = f"https://api-web.nhle.com/v1/score/{date}"
            key = hashlib.md5(f"{url}|null".encode()).hexdigest()
            cache = ROOT / "data" / "api_cache" / f"{key}.json"
            if cache.exists():
                payload = json.loads(cache.read_text(encoding="utf-8"))
            else:
                response = session.get(url, timeout=60)
                response.raise_for_status()
                payload = response.json()
            source_urls.append({"url": url, "cached": cache.exists()})
            for game in payload.get("games", []):
                if game["id"] not in expected:
                    continue
                home, away = game["homeTeam"], game["awayTeam"]
                if game.get("gameState") not in ("OFF", "FINAL"):
                    continue
                games[game["id"]] = {
                    "game_id": game["id"], "season": game["season"] // 10000,
                    "date": date, "home": home["abbrev"], "away": away["abbrev"],
                    "home_score": home["score"], "away_score": away["score"],
                    "outcome": game.get("gameOutcome", {}).get("lastPeriodType"),
                    "start": game.get("startTimeUTC"),
                    "venue": game.get("venue", {}).get("default"),
                    "timezone": game.get("venueTimezone"),
                    "neutral": game.get("neutralSite", False),
                }
            if i % 100 == 0:
                print(f"schedule dates {i + 1}/{len(dates)}, games {len(games)}", flush=True)
    missing = sorted(expected - games.keys())
    if missing:
        raise ValueError(f"Missing completed games: {missing}")
    target.write_text(json.dumps(list(games.values()), ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "schedule_sources.json").write_text(json.dumps(source_urls, indent=2), encoding="utf-8")
    return pd.DataFrame(games.values())


def schedule_features(games: pd.DataFrame) -> pd.DataFrame:
    locations = geography()
    games = games.copy()
    games["city"] = ["|".join(VENUE_CITIES.get(r.venue, HOME_CITIES[r.home]))
                     for r in games.itertuples()]
    games["latitude"] = games.city.map(lambda c: locations[c]["latitude"])
    games["longitude"] = games.city.map(lambda c: locations[c]["longitude"])
    records = []
    for side, other in [("home", "away"), ("away", "home")]:
        frame = games.copy()
        frame["team"], frame["opponent"] = frame[side], frame[other]
        frame["is_home"] = int(side == "home")
        frame["gf"], frame["ga"] = frame[f"{side}_score"], frame[f"{other}_score"]
        frame["win"] = (frame.gf > frame.ga).astype(int)
        frame["points"] = np.where(frame.win == 1, 2, frame.outcome.isin(["OT", "SO"]).astype(int))
        records.append(frame)
    frame = pd.concat(records, ignore_index=True).sort_values(["season", "team", "date"])
    frame["date"] = pd.to_datetime(frame.date)
    frame["start"] = pd.to_datetime(frame.start, utc=True)
    grouped = frame.groupby(["season", "team"])
    for col in ["date", "start", "city", "latitude", "longitude", "timezone", "neutral"]:
        frame[f"previous_{col}"] = grouped[col].shift()
    frame["gap"] = (frame.date - frame.previous_date).dt.days
    frame["b2b"] = (frame.gap == 1).astype(int)
    frame["distance_km"] = haversine(frame.previous_latitude, frame.previous_longitude,
                                      frame.latitude, frame.longitude)
    frame["km1000"] = frame.distance_km / 1000
    frame["zone_shift"] = [timezone_change(r.previous_timezone, r.timezone, r.start)
                           if pd.notna(r.previous_timezone) else np.nan for r in frame.itertuples()]
    frame["tz_travel"] = (frame.zone_shift.abs() >= 1).astype(int)
    frame["travel"] = (frame.distance_km >= 300).astype(int)
    frame["hours_since_start"] = (frame.start - frame.previous_start).dt.total_seconds() / 3600
    frame["mid_rest"] = frame.gap.isin([3, 4]).astype(int)
    frame["long_rest"] = (frame.gap >= 5).astype(int)
    frame["eligible"] = frame.gap.between(1, 7) & ~frame.neutral & ~frame.previous_neutral.eq(True)
    return frame


def features(games: pd.DataFrame) -> pd.DataFrame:
    frame = schedule_features(games)
    mp = pd.concat(pd.read_csv(ROOT / "data" / f"mp_team_games_{s}.csv") for s in SEASONS)
    mp = mp[mp.situation == "5on5"].rename(columns={"gameId": "game_id"})
    assert not mp.duplicated(["game_id", "team"]).any()
    frame = frame.merge(mp[["game_id", "team", "gameDate", "opposingTeam", "home_or_away", "xGoalsFor", "xGoalsAgainst"]],
                        on=["game_id", "team"], validate="one_to_one")
    assert frame.date.eq(pd.to_datetime(frame.gameDate.astype(str))).all()
    assert frame.opponent.eq(frame.opposingTeam).all()
    assert frame.is_home.eq(frame.home_or_away.eq("HOME").astype(int)).all()
    assert frame.outcome.isin(["REG", "OT", "SO"]).all()
    frame["xg_share"] = frame.xGoalsFor / (frame.xGoalsFor + frame.xGoalsAgainst)
    assert len(frame) == 13120
    assert (frame.groupby("game_id").win.sum() == 1).all()
    assert (frame.groupby(["season", "team"]).size() == 82).all()
    assert (frame.groupby("season").b2b.sum() > 300).all()
    assert np.allclose(frame.groupby("game_id").xg_share.sum(), 1)
    return frame


def figures(results: dict) -> None:
    import sys

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from wp_style import (
        WP_BLUE,
        WP_BLUE_SOFT,
        WP_BODY,
        WP_INK,
        WP_MUTED,
        WP_PAPER,
        WP_RULE,
        apply_rc,
        finish_figure,
        restyle_axes,
    )

    folder = ROOT / "content" / "articles" / "schedule-fatigue" / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    apply_rc()
    table = pd.read_csv(OUT / "four_groups.csv")
    labels = ["Есть отдых,\nпереезд <300 км", "Есть отдых,\nпереезд от 300 км",
              "Бэк-ту-бэк,\nпереезд <300 км", "Бэк-ту-бэк,\nпереезд от 300 км"]
    fig, ax = plt.subplots(figsize=(11, 6.8))
    ax.barh(range(4), table.win_rate * 100, color=[WP_MUTED, WP_MUTED, WP_BLUE, WP_BLUE], height=.86)
    ax.set_yticks(range(4), labels, fontsize=11)
    ax.invert_yaxis()
    ax.set_ylim(3.52, -.52)
    ax.set_xlim(0, 64)
    ax.set_xlabel("Доля побед, %")
    for i, row in table.iterrows():
        ax.text(row.win_rate * 100 + 1, i, f"{row.win_rate * 100:.1f}%".replace(".", ",") + f"\nN = {int(row.games):,}".replace(",", " "), va="center", fontsize=10)
    restyle_axes(ax, value_axis="x")
    finish_figure(fig, title="После вчерашнего матча\nпобеждают реже",
        subtitle="Регулярки 2021/22–2025/26. Четыре группы до поправок на состав календаря.",
        subtitle_y=.78, top=.72, bottom=.10,
        source="Источники: NHL API, GeoNames. N = матчи команд. Расстояние между городами, не фактический путь до арены.")
    fig.savefig(folder / "01_four_groups.png", dpi=160, facecolor=WP_PAPER)
    plt.close(fig)

    estimates = results["models"][0]["estimates"]
    keys = ["b2b", "travel", "combined"]
    labels = ["Бэк-ту-бэк\nпри переезде <300 км", "Переезд от 300 км\nпри наличии отдыха",
              "Бэк-ту-бэк +\nпереезд от 300 км"]
    verdicts = ["Заметно хуже", "Нет эффекта", "Хуже"]
    fig, ax = plt.subplots(figsize=(11, 7.2))
    for i, key in enumerate(keys):
        item = estimates[key]
        ax.errorbar(item["estimate"] * 100, i, xerr=1.96 * item["se"] * 100,
                    fmt="o", capsize=6, color=WP_BLUE if i in [0, 2] else WP_INK,
                    markersize=8, elinewidth=1.8)
        ax.text(5, i, verdicts[i], va="center", ha="center", fontsize=11, color=WP_INK, clip_on=False)
    ax.text(5, -.58, "Влияние на результат", va="center", ha="center",
            fontsize=12, fontweight="bold", color=WP_INK, clip_on=False)
    ax.axvline(0, color=WP_MUTED, linewidth=.8)
    ax.set_yticks(range(3), labels, fontsize=12)
    ax.invert_yaxis()
    ax.set_ylim(2.42, -.88)
    ax.set_xlim(-13.5, 8.5)
    ax.set_xticks([-10, -5, 0, 5])
    ax.set_xlabel("Разница в вероятности победы, проценты")
    restyle_axes(ax, value_axis="x")
    finish_figure(fig, title="Бэк-ту-бэк влияет, время в дороге вряд ли",
        subtitle="6 272 матча. Поправки на силу команд в каждом сезоне, домашний лёд и календарь соперника.",
        subtitle_y=.86, top=.80, bottom=.14,
        source="Источники: NHL API, GeoNames.",
        note="Отрезки: приближённые 95%-е доверительные интервалы. Пересечение нуля не доказывает отсутствие эффекта.")
    fig.savefig(folder / "02_adjusted.png", dpi=160, facecolor=WP_PAPER)
    plt.close(fig)

    header_cols = [
        (0.11, "Команда"),
        (0.35, "Итог"),
        (0.53, "Очки"),
        (0.65, "Финиш"),
        (0.79, "Бэк-ту-бэки"),
        (0.93, "Из них\nот 300 км"),
    ]

    def cutoff_table(filename: str, title: str, rows: list) -> None:
        fig, ax = plt.subplots(figsize=(11, 7.0))
        ax.set_xlim(0, 1)
        ax.set_ylim(-0.15, 6.55)
        ax.set_axis_off()
        ax.set_facecolor(WP_PAPER)
        ax.add_patch(plt.Rectangle((0, 3.42), 1, 2.28, facecolor=WP_BLUE_SOFT,
                                   edgecolor="none", alpha=0.45, zorder=0))
        row_ys, cut_y = [5.18, 4.18, 2.42, 1.32, 0.22], 3.22
        for x, text in header_cols:
            ax.text(x, 5.88, text, ha="center", va="bottom", fontsize=13,
                    color=WP_INK, fontweight="bold", linespacing=1.2)
        ax.plot([0, 1], [5.78, 5.78], color=WP_INK, linewidth=1.0, clip_on=False)
        ax.plot([0, 1], [cut_y, cut_y], color=WP_INK, linewidth=1.15, clip_on=False)
        ax.text(0.99, cut_y - 0.08, "черта плей-офф", ha="right", va="top",
                fontsize=9.5, color=WP_MUTED)
        for y, (team, result, pts, last10, b2b, travel, in_playoff) in zip(row_ys, rows):
            color = WP_INK if in_playoff else WP_BODY
            weight = "bold" if in_playoff else "normal"
            ax.plot([0, 1], [y - 0.42, y - 0.42], color=WP_RULE, linewidth=0.6, clip_on=False)
            ax.text(0.00, y, team, ha="left", va="center", fontsize=15, color=color, fontweight=weight)
            ax.text(0.22, y, result, ha="left", va="center", fontsize=14, color=color)
            ax.text(0.53, y, pts, ha="center", va="center", fontsize=15, color=color, fontweight=weight)
            ax.text(0.65, y, last10, ha="center", va="center", fontsize=15, color=color)
            ax.text(0.79, y, b2b, ha="center", va="center", fontsize=15, color=color)
            ax.text(0.93, y, travel, ha="center", va="center", fontsize=15, color=color)
            ax.add_patch(plt.Rectangle((-0.018, y - 0.36), 0.01, 0.72,
                                       facecolor=WP_BLUE if in_playoff else WP_RULE,
                                       edgecolor="none", clip_on=False, zorder=2))
        finish_figure(fig, title=title,
            subtitle="Таблица на 17 апреля 2026 года. Бэк-ту-бэки и переезды — за всю регулярку, не за последние 10 матчей.",
            subtitle_y=.86, top=.80, bottom=.10,
            source="Источники: NHL API, GeoNames.")
        ax.set_position([0.07, 0.11, 0.86, 0.64])
        fig.savefig(folder / filename, dpi=160, facecolor=WP_PAPER)
        plt.close(fig)

    cutoff_table("03_east_cutoff.png", "Восток: кто вышел и кто выпал", [
        ("Филадельфия", "3-е в Столичном", "98", "7–3–0", "14", "8", True),
        ("Оттава", "wildcard 2", "99", "6–3–1", "14", "10", True),
        ("Вашингтон", "4-е в Столичном", "95", "8–2–0", "14", "11", False),
        ("Коламбус", "мимо плей-офф", "92", "2–7–1", "16", "13", False),
        ("Айлендерс", "мимо плей-офф", "91", "3–7–0", "16", "10", False),
    ])
    cutoff_table("04_west_cutoff.png", "Запад: кто вышел и кто выпал", [
        ("Лос-Анджелес", "wildcard 2", "90", "6–2–2", "16", "9", True),
        ("Анахайм", "3-е в Тихоокеанском", "92", "2–6–2", "11", "3", True),
        ("Сан-Хосе", "мимо плей-офф", "86", "5–4–1", "16", "7", False),
        ("Сент-Луис", "мимо плей-офф", "86", "6–3–1", "13", "7", False),
        ("Нэшвилл", "мимо плей-офф", "86", "4–5–1", "13", "9", False),
    ])



def summarize(frame: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    return frame.groupby(keys, observed=True).agg(
        games=("game_id", "size"), wins=("win", "sum"), win_rate=("win", "mean"),
        points_pct=("points", lambda x: x.mean() / 2), home_share=("is_home", "mean"),
        xg_share=("xg_share", "mean"), distance_km=("distance_km", "mean"),
    ).reset_index()


def fit_model(frame: pd.DataFrame, travel_kind: str = "travel", *, outcome="win",
              logistic=False) -> dict:
    def expit(value):
        return (np.tanh(value / 2) + 1) / 2

    home = frame[frame.is_home == 1].set_index("game_id")
    away = frame[frame.is_home == 0].set_index("game_id").reindex(home.index)
    valid = home.eligible & away.eligible
    home, away = home[valid], away[valid]
    columns = {}
    for season in sorted(home.season.unique()):
        columns[f"home_{season}"] = (home.season == season).astype(float).to_numpy()
        teams = sorted(set(home.loc[home.season == season, "team"]) |
                       set(away.loc[away.season == season, "team"]))
        for team in teams[1:]:
            columns[f"strength_{season}_{team}"] = (
                ((home.season == season) & (home.team == team)).astype(float).to_numpy()
                - ((away.season == season) & (away.team == team)).astype(float).to_numpy())
    for name in ["b2b", travel_kind, "mid_rest", "long_rest"]:
        columns[name] = home[name].to_numpy(float) - away[name].to_numpy(float)
    columns["interaction"] = (home.b2b * home[travel_kind]).to_numpy(float) - (away.b2b * away[travel_kind]).to_numpy(float)
    columns = {name: values for name, values in columns.items() if np.any(values)}
    names = list(columns)
    x = np.column_stack(list(columns.values()))
    y = home[outcome].to_numpy(float)
    assert np.linalg.matrix_rank(x) == x.shape[1]
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    if logistic:
        beta = np.zeros(x.shape[1])
        for _ in range(50):
            p = expit(x @ beta)
            hessian = x.T @ (x * (p * (1 - p))[:, None])
            step = np.linalg.solve(hessian, x.T @ (y - p))
            beta += step
            if np.max(np.abs(step)) < 1e-9:
                break
        else:
            raise RuntimeError("Logistic fit did not converge")
        p = expit(x @ beta)
        bread = np.linalg.inv(x.T @ (x * (p * (1 - p))[:, None]))
    else:
        p = x @ beta
        bread = np.linalg.inv(x.T @ x)
    # Whole NHL weeks are clusters, not the two dependent team rows of a game.
    clusters = home.date.dt.to_period("W-SUN").astype(str)
    score = pd.DataFrame(x * (y - p)[:, None]).groupby(clusters.to_numpy()).sum().to_numpy()
    n, k, g = len(y), x.shape[1], len(score)
    covariance = bread @ (score.T @ score) @ bread * g / (g - 1) * (n - 1) / (n - k)
    estimates = {}
    vectors = {name: {name: 1} for name in ["b2b", travel_kind, "interaction"]}
    vectors["combined"] = {"b2b": 1, travel_kind: 1, "interaction": 1}
    vectors["travel_with_b2b"] = {travel_kind: 1, "interaction": 1}
    for label, weights in vectors.items():
        contrast = np.array([weights.get(name, 0) for name in names], dtype=float)
        value = float(contrast @ beta)
        se = float(np.sqrt(contrast @ covariance @ contrast))
        estimates[label] = {"estimate": value, "se": se,
                            "ci_low": value - 1.96 * se, "ci_high": value + 1.96 * se}
    return {"games": n, "parameters": k, "week_clusters": g,
            "model": "logit" if logistic else "linear_probability" if outcome == "win" else "linear_xg_share",
            "travel_kind": travel_kind, "estimates": estimates}


def analyze(games: pd.DataFrame) -> None:
    frame = features(games)
    frame.to_csv(OUT / "team_games.csv", index=False)
    sample = frame[frame.eligible].copy()
    for name, keys in [("b2b", ["b2b"]), ("four_groups", ["b2b", "travel"]),
                       ("four_groups_home", ["is_home", "b2b", "travel"]),
                       ("timezones", ["b2b", "tz_travel"]),
                       ("by_season", ["season", "b2b"]),
                       ("direction", ["b2b", "zone_shift"])]:
        table = summarize(sample, keys)
        table.to_csv(OUT / f"{name}.csv", index=False)
        print(name, table.to_string(index=False), sep="\n")
    recent = frame[frame.season == 2025]
    team_table = recent.groupby("team").agg(games=("game_id", "size"),
        b2b=("b2b", "sum"), city_changes=("distance_km", lambda x: int((x > 0).sum())),
        direct_km=("distance_km", "sum"), zone_crossings=("tz_travel", "sum"),
        wins=("win", "sum"))
    team_table["b2b_travel"] = recent.assign(both=recent.b2b * recent.travel).groupby("team").both.sum()
    team_table["b2b_tz"] = recent.assign(both=recent.b2b * recent.tz_travel).groupby("team").both.sum()
    team_table.sort_values("b2b", ascending=False).to_csv(OUT / "teams_2025.csv")
    print("team_calendar", team_table.sort_values("b2b", ascending=False).to_string(), sep="\n")
    results = {"full_games": len(games), "full_team_games": len(frame),
               "eligible_team_games": len(sample), "excluded_team_games": len(frame) - len(sample),
               "first_team_games": int(frame.gap.isna().sum()),
               "models": [fit_model(frame), fit_model(frame, "tz_travel"),
                          fit_model(frame, outcome="xg_share"), fit_model(frame, logistic=True),
                          fit_model(frame, "km1000")]}
    for threshold in [100, 500, 1000]:
        alternative = frame.assign(travel=(frame.distance_km >= threshold).astype(int))
        result = fit_model(alternative)
        result["threshold_km"] = threshold
        results["models"].append(result)
    for season in SEASONS:
        result = fit_model(frame[frame.season == season])
        result["season"] = season
        results["models"].append(result)
    restricted = frame.copy()
    restricted["eligible"] &= restricted.gap.between(1, 3)
    result = fit_model(restricted)
    result["max_gap_days"] = 3
    results["models"].append(result)
    (OUT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    figures(results)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect-only", action="store_true")
    parser.add_argument("--figures-only", action="store_true")
    args = parser.parse_args()
    if args.figures_only:
        results = json.loads((OUT / "results.json").read_text(encoding="utf-8"))
        figures(results)
        return
    games = collect()
    print(games.groupby("season").size().to_string())
    if args.collect_only:
        print(games.groupby(["home", "venue", "timezone"], dropna=False).size().to_string())
    else:
        analyze(games)


if __name__ == "__main__":
    main()
