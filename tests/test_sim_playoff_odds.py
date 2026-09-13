"""Playoff-cut helper for the preseason season sim (no live NHL API)."""

from __future__ import annotations

import numpy as np

from sim_playoff_odds import playoff_mask


def test_playoff_mask_eight_per_conference() -> None:
    # 2 conferences × 2 divisions × 6 teams: 3 division winners/slots + 2 WC = 8 of 12.
    east_a = [f"A{i}" for i in range(1, 7)]
    east_b = [f"B{i}" for i in range(1, 7)]
    west_c = [f"C{i}" for i in range(1, 7)]
    west_d = [f"D{i}" for i in range(1, 7)]
    teams = east_a + east_b + west_c + west_d
    meta = {}
    for team in east_a:
        meta[team] = {"conf": "E", "div": "A"}
    for team in east_b:
        meta[team] = {"conf": "E", "div": "B"}
    for team in west_c:
        meta[team] = {"conf": "W", "div": "C"}
    for team in west_d:
        meta[team] = {"conf": "W", "div": "D"}

    # Descending points inside each division: *1 best, *6 worst.
    pts_one = []
    for group in (east_a, east_b, west_c, west_d):
        pts_one.extend([100, 90, 80, 40, 30, 10])
    points = np.array([pts_one], dtype=float)
    wins = (points / 2).astype(int)
    made = playoff_mask(points, wins, teams, meta)
    assert made.shape == (1, 24)
    assert int(made.sum()) == 16
    assert int(made[0, :12].sum()) == 8
    assert int(made[0, 12:].sum()) == 8
    assert made[0, teams.index("A3")]
    assert made[0, teams.index("A4")]  # first wild card (40 pts)
    assert not made[0, teams.index("A5")]
    assert not made[0, teams.index("A6")]
    assert made[0, teams.index("B3")]
    assert made[0, teams.index("B4")]
    assert not made[0, teams.index("B5")]
