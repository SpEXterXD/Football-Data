export type FixtureTeam = {
  id: number | null;
  name: string | null;
  logo: string | null;
  winner: boolean | null;
};

export type FixtureStatus = {
  short: string | null;
  long: string | null;
  elapsed: number | null;
};

export type Fixture = {
  id: number;
  league_id: number | null;
  season: number | null;
  round: string | null;
  date_utc: string | null;
  status: FixtureStatus;
  is_live: boolean;
  venue_name: string | null;
  venue_city: string | null;
  referee: string | null;
  home_team: FixtureTeam;
  away_team: FixtureTeam;
  home_goals: number | null;
  away_goals: number | null;
  ht_home_goals: number | null;
  ht_away_goals: number | null;
  ft_home_goals: number | null;
  ft_away_goals: number | null;
};

export type Paged<T> = {
  results: T[];
  page: number;
  per_page: number;
  total: number;
};

export type LeagueSeason = {
  id: number;
  year: number;
  start_date: string | null;
  end_date: string | null;
  is_current: boolean;
};

export type League = {
  id: number;
  name: string;
  league_type: string | null;
  country_name: string | null;
  country_code: string | null;
  logo: string | null;
  coverage: Record<string, unknown> | null;
  seasons: LeagueSeason[];
};

export type SearchHit = {
  entity_type: "team" | "player" | "league" | "fixture";
  id: number;
  label: string;
  detail: string | null;
};

// ── Match center ──────────────────────────────────────────────────────────────

export type FixtureEvent = {
  index: number;
  minute: number | null;
  extra: number | null;
  type: string | null; // Goal | Card | subst | Var
  detail: string | null;
  team_id: number | null;
  player_id: number | null;
  player_name: string | null;
  assist_id: number | null;
  assist_name: string | null;
  comments: string | null;
};

export type LineupPlayer = {
  player_id: number;
  player_name: string | null;
  shirt_number: number | null;
  position: string | null;
  grid: string | null;
};

export type Lineup = {
  team_id: number;
  team_name: string | null;
  team_logo: string | null;
  formation: string | null;
  starters: LineupPlayer[];
  substitutes: LineupPlayer[];
};

export type TeamMatchStats = {
  team_id: number;
  team_name: string | null;
  stats: { type: string; value: string | null }[];
};

// ── Form & insights ──────────────────────────────────────────────────────────

export type TeamFormSummary = {
  version: string;
  last5: {
    form: string;
    played: number;
    ppg: number | null;
    goals_for: number | null;
    goals_against: number | null;
    fixtures: number[];
  };
  season: {
    played: number | null;
    wins: number | null;
    draws: number | null;
    losses: number | null;
    goals_for: number | null;
    goals_against: number | null;
    ppg: number | null;
    home_ppg: number | null;
    away_ppg: number | null;
  } | null;
};

export type PlayerMatchLogRow = {
  fixture_id: number;
  date_utc: string | null;
  home_team_id: number | null;
  away_team_id: number | null;
  home_team_name: string | null;
  away_team_name: string | null;
  home_goals: number | null;
  away_goals: number | null;
  minutes: number | null;
  rating: number | null;
  goals: number | null;
  assists: number | null;
  is_substitute: boolean;
};

export type PlayerFormSummary = {
  version: string;
  windows: Record<string, number | null>;
  season_avg_rating: number | null;
  trend: "rising" | "falling" | "stable" | null;
  matches_available: number;
  goals_in_log: number | null;
  recent_matches: PlayerMatchLogRow[];
};

export type Insight = {
  code: string;
  severity: "positive" | "negative" | "warning" | "info";
  entity_type: "team" | "player";
  entity_id: number;
  entity_name: string;
  title: string;
  body: string;
  evidence: Record<string, number>;
};

export type TrendingRow = {
  team_id: number;
  team_name: string;
  recent_ppg: number;
  previous_ppg: number;
  delta: number;
};

// ── Overviews ────────────────────────────────────────────────────────────────

export type Venue = {
  id: number;
  name: string | null;
  city: string | null;
  country: string | null;
  capacity: number | null;
  surface: string | null;
};

export type Team = {
  id: number;
  name: string;
  code: string | null;
  country: string | null;
  founded: number | null;
  national: boolean;
  logo: string | null;
  venue: Venue | null;
};

export type StandingsRow = {
  rank: number;
  team_id: number;
  team_name: string;
  team_logo: string | null;
  points: number | null;
  played: number | null;
  wins: number | null;
  draws: number | null;
  losses: number | null;
  goals_for: number | null;
  goals_against: number | null;
  goals_diff: number | null;
  form: string | null;
  description: string | null;
};

export type SeasonStats = {
  played: number | null;
  wins: number | null;
  draws: number | null;
  losses: number | null;
  goals_for: number | null;
  goals_against: number | null;
  home_played: number | null;
  home_wins: number | null;
  home_draws: number | null;
  home_losses: number | null;
  home_goals_for: number | null;
  home_goals_against: number | null;
  away_played: number | null;
  away_wins: number | null;
  away_draws: number | null;
  away_losses: number | null;
  away_goals_for: number | null;
  away_goals_against: number | null;
  form: string | null;
};

export type SquadPlayer = {
  id: number;
  name: string | null;
  photo: string | null;
  position: string | null;
  appearances: number | null;
  goals: number | null;
  assists: number | null;
  rating: number | null;
};

export type TeamOverview = {
  team: Team;
  standings: {
    league_id: number;
    season: number;
    rank: number;
    points: number | null;
    goals_diff: number | null;
    form: string | null;
    description: string | null;
  } | null;
  season_statistics: SeasonStats | null;
  form: TeamFormSummary;
  recent_fixtures: Fixture[];
  upcoming_fixtures: Fixture[];
  squad: SquadPlayer[];
};

export type Player = {
  id: number;
  name: string;
  firstname: string | null;
  lastname: string | null;
  age: number | null;
  birth_date: string | null;
  nationality: string | null;
  height: string | null;
  weight: string | null;
  photo: string | null;
};

export type PlayerSeasonStats = {
  season: number;
  team_id: number | null;
  league_id: number | null;
  appearances: number | null;
  lineups: number | null;
  minutes: number | null;
  position: string | null;
  rating: number | null;
  goals: number | null;
  assists: number | null;
  shots_total: number | null;
  shots_on: number | null;
  passes_total: number | null;
  passes_key: number | null;
  tackles_total: number | null;
  duels_total: number | null;
  duels_won: number | null;
  cards_yellow: number | null;
  cards_red: number | null;
};

export type PlayerOverview = {
  player: Player;
  season_statistics: PlayerSeasonStats | null;
  form: PlayerFormSummary;
};

export type TopPlayer = {
  player_id: number;
  player_name: string;
  photo: string | null;
  team_id: number | null;
  team_name: string | null;
  position: string | null;
  appearances: number | null;
  rating: number | null;
  goals: number | null;
  assists: number | null;
};

export type ModelPick = {
  fixture: Fixture;
  model_version: string;
  probabilities: { home: number | null; draw: number | null; away: number | null };
  predicted_score: string | null;
  confidence: "low" | "medium" | "high";
  banner: string;
};

export type DashboardPayload = {
  league_id: number | null;
  season: number | null;
  live: { results: Fixture[]; total: number };
  upcoming: { results: Fixture[]; total: number };
  recent: { results: Fixture[]; total: number };
  trending: { version: string; window: number; rising: TrendingRow[]; falling: TrendingRow[] } | null;
  insights: { version: string; results: Insight[]; total: number } | null;
  trending_form: Record<string, TeamFormSummary>;
  model_pick: ModelPick | null;
};

// ── Analytics: scores, comparisons, predictions ──────────────────────────────

export type ScoreComponent = {
  score: number | null;
  weight: number;
  inputs: Record<string, number | string | null>;
};

export type PlayerRating = {
  version: string;
  overall: number | null;
  components: Record<string, ScoreComponent>;
  weights_version: string;
  position_profile: string | null;
  confidence: "low" | "medium" | "high" | null;
  sample: { minutes: number | null; appearances: number | null; rated_matches: number } | null;
  note?: string;
};

export type TeamStrength = {
  version: string;
  overall: number | null;
  components: Record<string, ScoreComponent>;
  weights_version: string;
  sample: { played: number | null; league_teams_sampled: number } | null;
  league_context: {
    avg_goals_for_per_game: number | null;
    avg_goals_against_per_game: number | null;
  } | null;
  note?: string;
};

export type ComparisonClaim = {
  metric: string;
  label: string;
  winner_id: number;
  winner_name: string;
  delta: number;
  text: string;
};

export type ComparisonVerdict = {
  winner_id: number | null;
  winner_name: string | null;
  text: string;
  claims_a: number;
  claims_b: number;
};

export type ComparisonSubject = {
  id: number;
  name: string;
  metrics: Record<string, number | null>;
};

export type PlayerComparison = {
  version: string;
  subject_a: ComparisonSubject;
  subject_b: ComparisonSubject;
  claims: ComparisonClaim[];
  verdict: ComparisonVerdict;
};

export type H2HMeeting = {
  fixture_id: number;
  date_utc: string | null;
  home_team_id: number | null;
  away_team_id: number | null;
  home_goals: number | null;
  away_goals: number | null;
};

export type TeamH2H = {
  played: number;
  a_wins?: number;
  b_wins?: number;
  draws?: number;
  goals_a?: number;
  goals_b?: number;
  last_meeting?: H2HMeeting | null;
  biggest?: (H2HMeeting & { margin: number }) | null;
  note?: string;
};

export type TeamComparison = PlayerComparison & { h2h: TeamH2H };

export type ExternalSignal = {
  provider: string;
  label: string;
  advice: string | null;
  probabilities: Record<string, number | null> | null;
  expected_goals: Record<string, number | null> | null;
  most_likely_score: Record<string, number | null> | null;
  fetched_at: string | null;
};

export type ModelPredictionPayload = {
  model_version: string;
  fixture_id: number;
  home_team: { id: number; name: string } | null;
  away_team: { id: number; name: string } | null;
  probabilities: { home: number | null; draw: number | null; away: number | null };
  expected_goals: { home: number | null; away: number | null };
  predicted_score: string | null;
  over_under_2_5: number | null;
  btts: number | null;
  confidence: "low" | "medium" | "high" | null;
  actual_result: string | null;
  inputs: Record<string, unknown>;
};

export type FixturePrediction = {
  fixture_id: number;
  model: ModelPredictionPayload;
  external: ExternalSignal | null;
  banner: string;
};

export type LeaguePredictionRow = {
  fixture: Fixture;
  prediction: {
    model_version: string;
    probabilities: { home: number | null; draw: number | null; away: number | null };
    expected_goals: { home: number | null; away: number | null };
    predicted_score: string | null;
  };
};

export type ModelMetricSummary = {
  metric: string;
  value: number;
  sample_size: number | null;
  window: { start: string | null; end: string | null };
  computed_at: string | null;
};

export type LeagueModelMetrics = {
  version: string;
  league_id: number;
  season: number;
  models: Record<string, Record<string, ModelMetricSummary>>;
  total: number;
  low_sample: boolean;
  note: string | null;
  banner: string;
};
