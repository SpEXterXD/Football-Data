import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PredictionBanner, PredictionCard } from "@/components/prediction-card";
import type { FixturePrediction } from "@/lib/types";

const BASE_FIXTURE_PREDICTION: FixturePrediction = {
  fixture_id: 900029,
  model: {
    model_version: "poisson-v1",
    fixture_id: 900029,
    home_team: { id: 9109, name: "Westcliff Albion" },
    away_team: { id: 9103, name: "Riverside Athletic" },
    probabilities: { home: 0.2769, draw: 0.2747, away: 0.4484 },
    expected_goals: { home: 1.0, away: 1.35 },
    predicted_score: "0-1",
    over_under_2_5: 0.31,
    btts: 0.42,
    confidence: "low",
    actual_result: null,
    inputs: {},
  },
  external: {
    provider: "API-Football",
    label: "External signal — API-Football",
    advice: "Win or draw: Westcliff Albion",
    probabilities: { home: 0.84, draw: 0.11, away: 0.05 },
    expected_goals: null,
    most_likely_score: null,
    fetched_at: null,
  },
  banner:
    "Predictions are probabilistic estimates based on historical and current data. They are not guaranteed outcomes.",
};

describe("PredictionCard", () => {
  it("renders the responsible-prediction banner (golden rule 6)", () => {
    render(<PredictionCard prediction={BASE_FIXTURE_PREDICTION} />);
    expect(screen.getByText(/Predictions are probabilistic estimates/)).toBeInTheDocument();
  });

  it("renders probabilities, most likely score and the markets row", () => {
    render(<PredictionCard prediction={BASE_FIXTURE_PREDICTION} />);
    expect(screen.getByText("0-1")).toBeInTheDocument();
    expect(screen.getByText("28%")).toBeInTheDocument(); // home
    expect(screen.getByText("45%")).toBeInTheDocument(); // away
    expect(screen.getByText(/Over 2\.5:/)).toHaveTextContent("31%");
    expect(screen.getByText(/BTTS:/)).toHaveTextContent("42%");
    expect(screen.getByText("low confidence")).toBeInTheDocument();
  });

  it("renders N/A for missing market values", () => {
    const payload = {
      ...BASE_FIXTURE_PREDICTION,
      model: { ...BASE_FIXTURE_PREDICTION.model, over_under_2_5: null, btts: null, confidence: null },
    };
    render(<PredictionCard prediction={payload} />);
    const over = screen.getByText(/Over 2\.5:/);
    expect(over).toHaveTextContent("N/A");
    expect(screen.getByText(/BTTS:/)).toHaveTextContent("N/A");
    expect(screen.queryByText(/confidence/)).not.toBeInTheDocument();
  });

  it("shows the labelled external signal separately when present", () => {
    render(<PredictionCard prediction={BASE_FIXTURE_PREDICTION} />);
    expect(screen.getByText("External signal — API-Football")).toBeInTheDocument();
    expect(screen.getByText(/never merged with our model output/i)).toBeInTheDocument();
  });

  it("omits the external card when there is no external signal", () => {
    const payload = { ...BASE_FIXTURE_PREDICTION, external: null };
    render(<PredictionCard prediction={payload} />);
    expect(screen.queryByText(/External signal/)).not.toBeInTheDocument();
  });

  it("PredictionBanner renders the fixed text by default", () => {
    render(<PredictionBanner />);
    expect(screen.getByRole("note")).toHaveTextContent(
      "Predictions are probabilistic estimates based on historical and current data."
    );
  });
});
