"""Central analytics thresholds & weights (spec §6: versioned, never inline magic numbers).

Bump the version string whenever a threshold changes so historical outputs stay
reproducible and can be attributed to the rule set that produced them.
"""

from __future__ import annotations

# ── Form computation ──────────────────────────────────────────────────────────
FORM_WINDOWS_VERSION = "form-windows-v1"
FORM_WINDOWS: tuple[int, ...] = (3, 5, 10)
TREND_SURGE_DELTA = 0.2  # avg rating (last 5) minus season avg above which form is "rising"
TREND_FALL_DELTA = -0.2
TREND_MIN_MATCHES = 3

# ── Dashboard trending (simple recent-form deltas, spec §2.2) ────────────────
TRENDING_VERSION = "trending-v1"
TRENDING_WINDOW = 5  # PPG over last N finished matches vs the matches before that

# ── Rule-based system insights (spec §9, V1 fixed rule set) ──────────────────
INSIGHT_RULES_VERSION = "insight-rules-v1"
INSIGHT_THRESHOLDS: dict[str, dict[str, float]] = {
    "team_win_streak": {"window": 5, "min_wins": 3},
    "team_unbeaten_run": {"window": 5, "min_unbeaten": 4},
    "team_conceded_streak": {"min_consecutive": 4},
    "team_home_away_gap": {"min_ppg_gap": 0.6, "min_matches": 3},
    "player_rating_surge": {"window": 5, "min_matches": 3, "surge_ratio": 0.08},
    "player_goal_streak": {"window": 3, "min_goals": 3},
}
INSIGHT_MAX_PER_LEAGUE = 8

# ── Player rating (explainable composite, spec §6) ───────────────────────────
PLAYER_SCORE_VERSION = "player-score-v1"
# The seven canonical component keys (docs/ANALYTICS.md §1). Weights are the
# baseline profile; POSITION_PROFILES re-weights them per position group.
PLAYER_COMPONENT_WEIGHTS: dict[str, float] = {
    "attack": 0.20,
    "chance_creation": 0.15,
    "finishing": 0.10,
    "progression": 0.10,
    "defense": 0.15,
    "consistency": 0.15,
    "recent_form": 0.15,
}
# Position group → component weight overrides (unlisted keys keep the baseline).
POSITION_PROFILES: dict[str, dict[str, float]] = {
    "GK": {
        "attack": 0.0, "chance_creation": 0.0, "finishing": 0.0, "progression": 0.0,
        "defense": 0.40, "consistency": 0.35, "recent_form": 0.25,
    },
    "CB": {
        "attack": 0.05, "chance_creation": 0.05, "finishing": 0.0, "progression": 0.10,
        "defense": 0.40, "consistency": 0.25, "recent_form": 0.15,
    },
    "FB": {
        "attack": 0.10, "chance_creation": 0.10, "finishing": 0.0, "progression": 0.20,
        "defense": 0.30, "consistency": 0.15, "recent_form": 0.15,
    },
    "DM": {
        "attack": 0.05, "chance_creation": 0.10, "finishing": 0.0, "progression": 0.15,
        "defense": 0.40, "consistency": 0.15, "recent_form": 0.15,
    },
    "CM": {
        "attack": 0.15, "chance_creation": 0.20, "finishing": 0.05, "progression": 0.20,
        "defense": 0.15, "consistency": 0.15, "recent_form": 0.10,
    },
    "AM": {
        "attack": 0.25, "chance_creation": 0.25, "finishing": 0.10, "progression": 0.15,
        "defense": 0.05, "consistency": 0.10, "recent_form": 0.10,
    },
    "WG": {
        "attack": 0.25, "chance_creation": 0.20, "finishing": 0.15, "progression": 0.20,
        "defense": 0.0, "consistency": 0.10, "recent_form": 0.10,
    },
    "ST": {
        "attack": 0.25, "chance_creation": 0.10, "finishing": 0.25, "progression": 0.10,
        "defense": 0.0, "consistency": 0.15, "recent_form": 0.15,
    },
}
# Per-90 reference values that map to a component score of 70 (a "very good"
# starter). A rate at the reference scores 70; ~1.43× the reference hits 100.
PLAYER_BENCHMARKS_PER_90: dict[str, float] = {
    "goal_contributions": 0.85,
    "key_passes": 2.2,
    "shots_on_target": 1.1,
    "progression_actions": 3.0,  # successful dribbles + fouls drawn
    "defensive_actions": 4.5,  # tackles + interceptions
    "saves": 2.5,
}
RATING_BENCHMARK = 7.0  # provider rating that maps to a 70 consistency/form score
MIN_RATED_MATCHES = 3  # below this the recent-form component is not computed
SMALL_SAMPLE_MINUTES = 450  # below this overall is shrunk toward neutral (50)
NEUTRAL_SCORE = 50.0
MATCHES_FOR_FULL_CONFIDENCE = 10  # appearances for "high" sample confidence

# ── Team strength (spec §6) ──────────────────────────────────────────────────
# v2: the consistency component only counts finished fixtures of the same
# league-season (previously cup/other-competition matches leaked in).
TEAM_SCORE_VERSION = "team-score-v2"
TEAM_COMPONENT_WEIGHTS: dict[str, float] = {
    "attack": 0.35,
    "defense": 0.35,
    "consistency": 0.30,
}
# A team at exactly the league average scores ~50; ~2× the league average hits
# ~100 (defense inverted). Below, the multipliers of that normalization.
TEAM_ATTACK_SPAN = 2.0
TEAM_DEFENSE_SPAN = 2.0
TEAM_CONSISTENCY_MAX_STD = 1.25  # per-match points std that maps to score 0
MIN_TEAM_MATCHES = 2  # fewer finished matches → strength not computed

# ── Comparison verdicts (V1 deterministic rule table, docs/ANALYTICS.md §2) ──
COMPARISON_THRESHOLDS_VERSION = "comparison-thresholds-v1"
DEFAULT_CLAIM_THRESHOLD = 0.08  # relative delta below which no claim is made
PLAYER_COMPARISON_RULES: tuple[dict, ...] = (
    {"metric": "rating", "label": "overall rating", "higher_is_better": True, "threshold": 0.03,
     "template": "{winner} holds the higher average rating ({a} vs {b})."},
    {"metric": "goals_per_90", "label": "scoring output", "higher_is_better": True, "threshold": 0.10,
     "template": "{winner} has superior scoring output ({a} vs {b} goals per 90)."},
    {"metric": "assists_per_90", "label": "chance creation", "higher_is_better": True, "threshold": 0.10,
     "template": "{winner} creates more ({a} vs {b} assists per 90)."},
    {"metric": "shots_on_target_pct", "label": "shot accuracy", "higher_is_better": True, "threshold": 0.08,
     "template": "{winner} is more accurate in front of goal ({a}% vs {b}% on target)."},
    {"metric": "key_passes_per_90", "label": "key passing", "higher_is_better": True, "threshold": 0.10,
     "template": "{winner} plays more key passes ({a} vs {b} per 90)."},
    {"metric": "dribbles_success_pct", "label": "dribbling", "higher_is_better": True, "threshold": 0.08,
     "template": "{winner} completes more dribbles ({a}% vs {b}% success)."},
    {"metric": "tackles_interceptions_per_90", "label": "defensive work", "higher_is_better": True, "threshold": 0.10,
     "template": "{winner} does more defensive work ({a} vs {b} tackles+interceptions per 90)."},
    {"metric": "duels_won_pct", "label": "duel success", "higher_is_better": True, "threshold": 0.06,
     "template": "{winner} wins more duels ({a}% vs {b}%)."},
)
TEAM_COMPARISON_RULES: tuple[dict, ...] = (
    {"metric": "ppg", "label": "points per game", "higher_is_better": True, "threshold": 0.08,
     "template": "{winner} picks up more points ({a} vs {b} per game)."},
    {"metric": "goals_for_per_game", "label": "attacking output", "higher_is_better": True, "threshold": 0.10,
     "template": "{winner} scores more ({a} vs {b} goals per game)."},
    {"metric": "goals_against_per_game", "label": "defensive record", "higher_is_better": False, "threshold": 0.10,
     "template": "{winner} concedes less ({a} vs {b} goals per game)."},
    {"metric": "goals_diff_per_game", "label": "goal difference", "higher_is_better": True, "threshold": 0.15,
     "template": "{winner} has the better goal difference ({a} vs {b} per game)."},
    {"metric": "home_ppg", "label": "home form", "higher_is_better": True, "threshold": 0.10,
     "template": "{winner} is stronger at home ({a} vs {b} points per home game)."},
    {"metric": "away_ppg", "label": "away form", "higher_is_better": True, "threshold": 0.10,
     "template": "{winner} travels better ({a} vs {b} points per away game)."},
    {"metric": "form_ppg", "label": "recent form", "higher_is_better": True, "threshold": 0.10,
     "template": "{winner} is in better recent form ({a} vs {b} points per game, last 5)."},
)
H2H_MAX_MATCHES = 10

# ── Model track record (Phase: quality loop) ─────────────────────────────────
MODEL_METRICS_VERSION = "model-metrics-v1"
# Naive reference model: outcome frequencies of the league's finished fixtures
# strictly before each predicted kickoff, Laplace-smoothed so a class with zero
# history doesn't produce degenerate log-losses.
BASELINE_MODEL_VERSION = "baseline-frequency-v1"
BASELINE_SMOOTHING_ALPHA = 1.0
# Multiclass log-loss clipping: predictions can store rounded values that hit 0.
LOG_LOSS_CLIP = 1e-7
# Below this sample size the track record is flagged as indicative only.
METRICS_LOW_SAMPLE_THRESHOLD = 30
METRICS_LOW_SAMPLE_NOTE = "Sample is small — treat these numbers as indicative, not conclusive."

# ── Prediction presentation (spec: responsible language, always shown) ───────
PREDICTION_BANNER = (
    "Predictions are probabilistic estimates based on historical and current data. "
    "They are not guaranteed outcomes."
)
PREDICTION_MODEL_VERSION = "poisson-v1"
# The served default is a config choice; poisson-v1.1 (home/away splits +
# Dixon-Coles) must prove itself on the track record before becoming default.
DEFAULT_PREDICTION_MODEL_VERSION = "poisson-v1"
# Feature-snapshot version stored on prediction_runs (v2 = inputs include
# home/away split rates alongside overall rates).
PREDICTION_FEATURES_VERSION = "prediction-features-v2"
POISSON_MAX_GOALS = 10  # score matrix size (0..10 goals per side)
POISSON_SHRINKAGE_MATCHES = 5.0  # pseudo-matches pulling team rates toward league mean
CONFIDENCE_HIGH_MATCHES = 12  # min matches per team for "high" confidence
CONFIDENCE_MEDIUM_MATCHES = 6
# poisson-v1.1: use a team's home/away split rate only when the split has at
# least this many matches; below it falls back to the overall rate.
POISSON_SPLIT_MIN_MATCHES = 2
# Dixon-Coles low-score correction rho (poisson-v1.1). 0 disables the correction.
# Classic parameterization: tau(0,0)=1-λμρ, tau(0,1)=1+λρ, tau(1,0)=1+μρ, tau(1,1)=1-ρ.
DC_RHO = -0.05
PROVIDER_PREDICTION_LABEL = "External signal — API-Football"
