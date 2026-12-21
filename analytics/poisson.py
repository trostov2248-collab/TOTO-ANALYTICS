"""Transparent Poisson baseline; refuses forecasts with inadequate history."""
from collections import defaultdict
from math import exp, factorial

COMPLETED = {"FINISHED", "AWARDED"}

class InsufficientHistoryError(ValueError):
    pass

def _score(match):
    score = (match.get("score") or {}).get("fullTime") or {}
    home, away = score.get("home"), score.get("away")
    if (not isinstance(home, int) or isinstance(home, bool) or home < 0
            or not isinstance(away, int) or isinstance(away, bool) or away < 0):
        return None
    return home, away

def _factor(goals_for, games, league_average, prior_weight):
    return ((goals_for + prior_weight * league_average) /
            (games + prior_weight)) / league_average

def _poisson(lam, goals):
    return exp(-lam) * (lam ** goals) / factorial(goals)

def probabilities_from_lambdas(home_lambda, away_lambda, max_goals=10):
    """Return normalized 1X2, BTTS and over-2.5 probabilities."""
    if not (0 < home_lambda <= 8 and 0 < away_lambda <= 8):
        raise ValueError("expected-goals lambdas must be in (0, 8]")
    home = [_poisson(home_lambda, n) for n in range(max_goals + 1)]
    away = [_poisson(away_lambda, n) for n in range(max_goals + 1)]
    matrix = [[h * a for a in away] for h in home]
    total = sum(map(sum, matrix))
    matrix = [[v / total for v in row] for row in matrix]
    home_win = sum(matrix[h][a] for h in range(len(matrix)) for a in range(len(matrix)) if h > a)
    draw = sum(matrix[h][a] for h in range(len(matrix)) for a in range(len(matrix)) if h == a)
    away_win = max(0.0, 1.0 - home_win - draw)
    btts = sum(matrix[h][a] for h in range(1, len(matrix)) for a in range(1, len(matrix)))
    over_25 = sum(matrix[h][a] for h in range(len(matrix)) for a in range(len(matrix)) if h + a >= 3)
    total_1x2 = home_win + draw + away_win
    return {"home": home_win / total_1x2, "draw": draw / total_1x2,
            "away": away_win / total_1x2, "btts": btts, "over_2_5": over_25}

def predict_match(matches, fixture, min_league_matches=20,
                  min_team_split_matches=3, prior_weight=5.0):
    """Estimate a fixture using completed same-competition matches only."""
    code = (fixture.get("competition") or {}).get("code")
    if not code:
        raise ValueError("fixture competition code is required")
    history = [(m, _score(m)) for m in matches
               if m.get("status") in COMPLETED
               and (m.get("competition") or {}).get("code") == code
               and _score(m) is not None]
    if len(history) < min_league_matches:
        raise InsufficientHistoryError(
            f"{code}: need {min_league_matches} completed matches, have {len(history)}")
    home_id = (fixture.get("homeTeam") or {}).get("id")
    away_id = (fixture.get("awayTeam") or {}).get("id")
    if home_id is None or away_id is None or home_id == away_id:
        raise ValueError("fixture must contain two different team IDs")
    stats = defaultdict(lambda: {"hf": 0, "ha": 0, "hn": 0, "af": 0, "aa": 0, "an": 0})
    league_home = league_away = 0
    for match, (hg, ag) in history:
        hid = (match.get("homeTeam") or {}).get("id")
        aid = (match.get("awayTeam") or {}).get("id")
        if hid is None or aid is None:
            continue
        league_home += hg
        league_away += ag
        stats[hid]["hf"] += hg; stats[hid]["ha"] += ag; stats[hid]["hn"] += 1
        stats[aid]["af"] += ag; stats[aid]["aa"] += hg; stats[aid]["an"] += 1
    home_avg, away_avg = league_home / len(history), league_away / len(history)
    if home_avg <= 0 or away_avg <= 0:
        raise InsufficientHistoryError("competition goal averages are not usable")
    hs, aws = stats[home_id], stats[away_id]
    if hs["hn"] < min_team_split_matches:
        raise InsufficientHistoryError(f"home team needs {min_team_split_matches} home matches; has {hs['hn']}")
    if aws["an"] < min_team_split_matches:
        raise InsufficientHistoryError(f"away team needs {min_team_split_matches} away matches; has {aws['an']}")
    home_attack = _factor(hs["hf"], hs["hn"], home_avg, prior_weight)
    home_defence = _factor(hs["ha"], hs["hn"], away_avg, prior_weight)
    away_attack = _factor(aws["af"], aws["an"], away_avg, prior_weight)
    away_defence = _factor(aws["aa"], aws["an"], home_avg, prior_weight)
    home_lambda = max(0.05, min(5.0, home_avg * home_attack * away_defence))
    away_lambda = max(0.05, min(5.0, away_avg * away_attack * home_defence))
    return {
        "model": "poisson-home-away-v1", "competition": code,
        "history_matches": len(history), "home_team_id": home_id, "away_team_id": away_id,
        "expected_goals": {"home": round(home_lambda, 4), "away": round(away_lambda, 4)},
        "probabilities": {k: round(v, 6) for k, v in
                          probabilities_from_lambdas(home_lambda, away_lambda).items()},
        "limitations": [
            "Only completed same-competition matches in the supplied history window.",
            "No player availability, xG, lineups, injuries, odds, or schedule-strength adjustment.",
            "Not calibrated; do not publish until walk-forward backtesting is complete."
        ]
    }
