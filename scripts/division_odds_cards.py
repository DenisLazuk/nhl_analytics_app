#!/usr/bin/env python
"""CH-15: шансы на плей-офф 2026-27 по дивизионам — четыре карточки для канала.

Данные (ничего не пересчитываем, только читаем):
  data/sims/playoff_odds_2026_27_offseason_age.csv — sim_playoff_odds.py --offseason --age-k 1.0 (в постах)
  data/sims/playoff_odds_2026_27_offseason.csv     — межсезонье без возраста (для сверки)
  data/sims/playoff_odds_2026_27.csv               — базовый прогон 12.09.2026 (для сверки)
  NHL standings 2026-04-17 (кэш api_cache)          — очки и место клуба в 2025-26
  data/mp_team_games_2025.csv                       — 5v5 xG% 2025-26 (MoneyPuck.com)
  data/sims/playoff_odds_2026_27_games.csv         — календарь 2026-27 → игры «два дня подряд»

    python scripts/division_odds_cards.py                   # таблица + 4 карточки (сценарий offseason_age)
    python scripts/division_odds_cards.py --table           # только таблица, все сценарии
    python scripts/division_odds_cards.py --scenario base   # карточки по базовому прогону

Тёмно-синие бары — восьмёрка плей-офф по модели (три лучших дивизиона + два wildcard конференции); подписи «Синим — …» на карточке нет.
Вывод: content/channel/visual-style/14_ch15_div_*.jpeg (1280×1280, стиль wp_style).
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from channel_format import TEAM_RU, TOP6  # noqa: E402
from nhl_api.client import API_WEB, DATA_DIR, get_json  # noqa: E402
from wp_style import (  # noqa: E402
    WP_BLUE,
    WP_BLUE_SOFT,
    WP_BODY,
    WP_INK,
    WP_MUTED,
    WP_PAPER,
    WP_RULE,
    _sans_prop,
    _serif_prop,
    apply_rc,
    draw_hairline,
    draw_watermark,
)

ROOT = _SCRIPTS.parent
OUT_DIR = ROOT / "content" / "channel" / "visual-style"
SIMS_BASE = DATA_DIR / "sims" / "playoff_odds_2026_27.csv"
SIMS_OFFSEASON = DATA_DIR / "sims" / "playoff_odds_2026_27_offseason.csv"
SIMS_OFFSEASON_AGE = DATA_DIR / "sims" / "playoff_odds_2026_27_offseason_age.csv"
GAMES = DATA_DIR / "sims" / "playoff_odds_2026_27_games.csv"
MP_2025 = DATA_DIR / "mp_team_games_2025.csv"
PRIOR_ASOF = date(2026, 4, 17)
SCENARIOS = {
    "base": (SIMS_BASE, "12.09.2026", "Летние переходы не учтены."),
    "offseason": (
        SIMS_OFFSEASON,
        "19.09.2026",
        "Поправка на межсезонье: вратарские тандемы по статистике 2025-26, "
        "полевые — по роли и результативности ушедших и пришедших.",
    ),
    "offseason_age": (
        SIMS_OFFSEASON_AGE,
        "19.09.2026",
        "Поправка на межсезонье (вратари по статистике 2025-26, полевые по роли и результативности) "
        "и на возраст состава: 1 п.п. xG% за год от среднего по лиге, коэффициент из бэктеста 2016–2025.",
    ),
}
DEFAULT_SCENARIO = "offseason_age"
DPI = 150

# div → (название, slug, слот, заголовок карточки в две строки)
DIVISIONS: dict[str, tuple[str, str, str, str]] = {
    "A": ("Атлантический", "atlantic", "1/4", "Тампа, Баффало, Оттава вровень,\nМонреаль — через wildcard"),
    "M": ("Столичный", "metropolitan", "2/4", "Каролина в отрыве,\nдальше плотная середина"),
    "C": ("Центральный", "central", "3/4", "Колорадо почти без вопросов,\nв сумме 4,4 путёвки из восьми"),
    "P": ("Тихоокеанский", "pacific", "4/4", "Вегас и Эдмонтон впереди,\nВанкувер почти без шансов"),
}

# Подписи на карточке — по городу, как в тексте постов (TEAM_RU даёт названия клубов)
CITY_RU: dict[str, str] = {
    "ANA": "Анахайм", "BOS": "Бостон", "BUF": "Баффало", "CAR": "Каролина", "CBJ": "Коламбус",
    "CGY": "Калгари", "CHI": "Чикаго", "COL": "Колорадо", "DAL": "Даллас", "DET": "Детройт",
    "EDM": "Эдмонтон", "FLA": "Флорида", "LAK": "Лос-Анджелес", "MIN": "Миннесота", "MTL": "Монреаль",
    "NJD": "Нью-Джерси", "NSH": "Нэшвилл", "NYI": "Айлендерс", "NYR": "Рейнджерс", "OTT": "Оттава",
    "PHI": "Филадельфия", "PIT": "Питтсбург", "SEA": "Сиэтл", "SJS": "Сан-Хосе", "STL": "Сент-Луис",
    "TBL": "Тампа", "TOR": "Торонто", "UTA": "Юта", "VAN": "Ванкувер", "VGK": "Вегас",
    "WPG": "Виннипег", "WSH": "Вашингтон",
}


def load_standings() -> dict[str, dict]:
    payload = get_json(f"{API_WEB}/standings/{PRIOR_ASOF.isoformat()}")
    out: dict[str, dict] = {}
    for row in payload["standings"]:
        abbrev = row["teamAbbrev"]["default"]
        wc = row.get("wildcardSequence") or 0
        div_seq = row["divisionSequence"]
        out[abbrev] = {
            "pts": row["points"],
            "record": f"{row['wins']}-{row['losses']}-{row['otLosses']}",
            "gf": row["goalFor"],
            "ga": row["goalAgainst"],
            "div_seq": div_seq,
            "wc_seq": wc,
            "playoff": div_seq <= 3 or 0 < wc <= 2,
        }
    return out


def load_xg() -> pd.DataFrame:
    mp = pd.read_csv(MP_2025)
    mp = mp[(mp.situation == "5on5") & (mp.playoffGame == 0)]
    xg = mp.groupby("team").agg(
        xf=("scoreVenueAdjustedxGoalsFor", "sum"),
        xa=("scoreVenueAdjustedxGoalsAgainst", "sum"),
        games=("gameId", "count"),
    )
    xg["xg_pct"] = 100 * xg.xf / (xg.xf + xg.xa)
    xg["xg_rank"] = xg.xg_pct.rank(ascending=False).astype(int)
    return xg


def load_calendar() -> tuple[dict[str, int], dict[str, int], dict[str, str]]:
    """Матчи, игры «два дня подряд» и первый матч каждой команды в календаре 2026-27."""
    games = pd.read_csv(GAMES, parse_dates=["date"]).sort_values(["date", "game_id"])
    gp: dict[str, int] = defaultdict(int)
    b2b: dict[str, int] = defaultdict(int)
    last: dict[str, date] = {}
    opener: dict[str, str] = {}
    for row in games.itertuples(index=False):
        day = row.date.date()
        for side, opp in (("home", row.away), ("away", row.home)):
            team = getattr(row, side)
            gp[team] += 1
            prev = last.get(team)
            if prev is not None and (day - prev).days == 1:
                b2b[team] += 1
            if team not in opener:
                where = "дома с" if side == "home" else "в гостях у"
                opener[team] = f"{day:%d.%m} {where} {TEAM_RU.get(opp, opp)}"
            last[team] = day
    return dict(gp), dict(b2b), opener


def model_playoff_teams(sims: pd.DataFrame) -> dict[str, str]:
    """Восьмёрка конференции по модели: team → 'div' (три лучших дивизиона) или 'wc' (два wildcard)."""
    field: dict[str, str] = {}
    for _conf, group in sims.groupby("conference"):
        top3 = group.sort_values("playoff_pct", ascending=False).groupby("division").head(3)
        field.update({team: "div" for team in top3.team})
        rest = group[~group.team.isin(field)].sort_values("playoff_pct", ascending=False)
        field.update({team: "wc" for team in rest.team.head(2)})
    return field


def build_table(scenario: str) -> pd.DataFrame:
    """playoff_pct — выбранный сценарий; base_pct / off_pct — база 12.09 и межсезонье без возраста."""
    sims = pd.read_csv(SCENARIOS[scenario][0])
    base = pd.read_csv(SIMS_BASE).set_index("team").playoff_pct
    off = pd.read_csv(SIMS_OFFSEASON).set_index("team").playoff_pct if SIMS_OFFSEASON.exists() else base
    field = model_playoff_teams(sims)
    standings = load_standings()
    xg = load_xg()
    gp, b2b, opener = load_calendar()
    rows = []
    for row in sims.itertuples(index=False):
        st = standings[row.team]
        rows.append(
            {
                "team": row.team,
                "name_ru": CITY_RU.get(row.team, TEAM_RU.get(row.team, row.team)),
                "division": row.division,
                "playoff_pct": 100 * row.playoff_pct,
                "base_pct": 100 * float(base[row.team]),
                "off_pct": 100 * float(off[row.team]),
                "model_playoff": row.team in field,
                "model_wc": field.get(row.team) == "wc",
                "pts_2025": st["pts"],
                "record_2025": st["record"],
                "gf_ga_2025": f"{st['gf']}–{st['ga']}",
                "div_seq_2025": st["div_seq"],
                "wc_2025": st["wc_seq"],
                "playoff_2025": st["playoff"],
                "xg_pct_2025": round(float(xg.loc[row.team, "xg_pct"]), 1),
                "xg_rank_2025": int(xg.loc[row.team, "xg_rank"]),
                "gp_2026_27": gp.get(row.team, 0),
                "b2b_2026_27": b2b.get(row.team, 0),
                "opener_2026_27": opener.get(row.team, ""),
                "top6": row.team in TOP6,
            }
        )
    table = pd.DataFrame(rows)
    return table.sort_values(["division", "playoff_pct"], ascending=[True, False])


def print_table(table: pd.DataFrame, scenario: str) -> None:
    for div, (name, _slug, _slot, _title) in DIVISIONS.items():
        sub = table[table.division == div]
        print(
            f"\n{name} дивизион — сумма шансов {sub.playoff_pct.sum():.1f}% ({scenario}),"
            f" межсезонье {sub.off_pct.sum():.1f}%, база {sub.base_pct.sum():.1f}%"
        )
        for r in sub.itertuples(index=False):
            po = "плей-офф" if r.playoff_2025 else "мимо"
            wc = f" WC{r.wc_2025}" if r.wc_2025 else ""
            star = " *" if r.top6 else ""
            mark = (" [WC]" if r.model_wc else " [PO]") if r.model_playoff else ""
            print(
                f"  {r.team:3} {r.playoff_pct:5.1f}%{mark:5} (межсез. {r.off_pct:5.1f}, база {r.base_pct:5.1f}, "
                f"{r.playoff_pct - r.base_pct:+5.1f})  2025-26: {r.pts_2025:3} оч. {r.record_2025:9}"
                f" {r.gf_ga_2025:8} #{r.div_seq_2025}{wc} {po:9}"
                f" xG% {r.xg_pct_2025:4.1f} (#{r.xg_rank_2025:2})"
                f"  2026-27: {r.gp_2026_27} игр, b2b {r.b2b_2026_27:2}, старт {r.opener_2026_27}{star}"
            )


def _save_px(fig, name: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    fig.set_size_inches(1280 / DPI, 1280 / DPI)
    fig.savefig(
        path,
        dpi=DPI,
        facecolor=WP_PAPER,
        edgecolor=WP_PAPER,
        bbox_inches=None,
        pad_inches=0,
        format="jpeg",
        pil_kwargs={"quality": 90, "optimize": True},
    )
    plt.close(fig)
    return path


def draw_card(div: str, sub: pd.DataFrame, index: int, scenario: str) -> Path:
    name, slug, slot, headline = DIVISIONS[div]
    _path, _sim_date, _method_tail = SCENARIOS[scenario]  # методика и источники — в тексте поста, не на карточке
    apply_rc()
    fig = plt.figure(figsize=(1280 / DPI, 1280 / DPI))
    fig.patch.set_facecolor(WP_PAPER)
    draw_hairline(fig, y=0.965, color=WP_RULE, height=0.002)

    fig.text(0.07, 0.93, "ТАБЛИЦА СЕЗОНА 2026-27", fontproperties=_sans_prop(10, "bold"),
             color=WP_MUTED, ha="left", va="top")
    fig.text(0.93, 0.93, slot, fontproperties=_sans_prop(10, "bold"),
             color=WP_MUTED, ha="right", va="top")
    fig.text(0.07, 0.875, headline, fontproperties=_serif_prop(27, "bold"),
             color=WP_INK, ha="left", va="top", linespacing=1.08)
    fig.text(0.07, 0.755, f"{name} дивизион · шанс выйти в плей-офф по модели канала",
             fontproperties=_sans_prop(12.5), color=WP_BODY, ha="left", va="top")
    draw_hairline(fig, y=0.715, color=WP_RULE, height=0.002)

    ax = fig.add_axes([0.32, 0.08, 0.59, 0.605])
    ax.set_facecolor(WP_PAPER)
    ax.set_xlim(0, 100)
    n = len(sub)
    ax.set_ylim(-0.55, n - 0.45)
    ax.invert_yaxis()
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_xticks([])
    ax.set_yticks([])

    ax.axvline(50, color=WP_RULE, linewidth=0.9, zorder=1)
    ax.text(50, -0.62, "50%", fontproperties=_sans_prop(9), color=WP_MUTED,
            ha="center", va="bottom")

    label_tf = ax.get_yaxis_transform()
    for y, r in enumerate(sub.itertuples(index=False)):
        color = WP_BLUE if r.model_playoff else WP_BLUE_SOFT
        ax.barh(y, r.playoff_pct, height=0.72, color=color, zorder=2)
        pct = f"{round(r.playoff_pct):.0f}%"
        pct_text = ax.text(r.playoff_pct + 1.5, y, pct, fontproperties=_sans_prop(16, "bold"),
                           color=WP_INK, ha="left", va="center", zorder=3)
        if r.model_wc:
            fig.canvas.draw()
            bbox = pct_text.get_window_extent().transformed(ax.transData.inverted())
            ax.text(bbox.x1 + 1.5, y, "WILDCARD", fontproperties=_sans_prop(11.5, "bold"),
                    color=WP_BLUE, ha="left", va="center", zorder=3)
        ax.text(-0.03, y, r.name_ru, transform=label_tf,
                fontproperties=_sans_prop(16, "bold"), color=WP_INK, ha="right", va="center")

    draw_watermark(fig)
    return _save_px(fig, f"{14 + index:02d}_ch15_div_{slug}.jpeg")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--table", action="store_true", help="только таблица, без картинок")
    parser.add_argument("--scenario", choices=sorted(SCENARIOS), default=DEFAULT_SCENARIO,
                        help=f"какой прогон рисовать (по умолчанию {DEFAULT_SCENARIO})")
    args = parser.parse_args()

    table = build_table(args.scenario)
    print_table(table, args.scenario)
    if args.table:
        return 0
    print(f"\nКарточки ({args.scenario}):")
    for index, div in enumerate(DIVISIONS):
        path = draw_card(div, table[table.division == div], index, args.scenario)
        print(f"  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
