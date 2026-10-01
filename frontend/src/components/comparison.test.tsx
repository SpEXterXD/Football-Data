import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ScoreMeter } from "@/components/score-meter";
import { VerdictCard } from "@/components/comparison";
import type { ComparisonClaim, ComparisonVerdict } from "@/lib/types";

describe("ScoreMeter", () => {
  it("renders the label, the rounded score and the weight", () => {
    render(<ScoreMeter label="attack" component={{ score: 82.4, weight: 0.2 }} />);
    expect(screen.getByText("Attack")).toBeInTheDocument();
    expect(screen.getByText("(20%)")).toBeInTheDocument();
    expect(screen.getByText("82")).toBeInTheDocument();
  });

  it("renders N/A for a missing score and never invents a number", () => {
    render(<ScoreMeter label="finishing" component={{ score: null, weight: 0.1 }} />);
    expect(screen.getByText("Finishing")).toBeInTheDocument();
    expect(screen.getByText("N/A")).toBeInTheDocument();
  });
});

const VERDICT: ComparisonVerdict = {
  winner_id: 101,
  winner_name: "Alpha FC",
  text: "Alpha FC leads the comparison (3 of 4 claims).",
  claims_a: 3,
  claims_b: 1,
};

const CLAIMS: ComparisonClaim[] = [
  { metric: "ppg", label: "points per game", winner_id: 101, winner_name: "Alpha FC", delta: 0.4, text: "Alpha FC picks up more points (2.1 vs 1.7 per game)." },
  { metric: "home_ppg", label: "home form", winner_id: 102, winner_name: "Beta United", delta: 0.2, text: "Beta United is stronger at home (1.5 vs 1.3 points per home game)." },
];

describe("VerdictCard (compare pages)", () => {
  it("renders the verdict headline and every claim", () => {
    render(<VerdictCard verdict={VERDICT} claims={CLAIMS} />);
    expect(screen.getByText("Alpha FC leads the comparison (3 of 4 claims).")).toBeInTheDocument();
    expect(screen.getByText("Alpha FC picks up more points (2.1 vs 1.7 per game).")).toBeInTheDocument();
    expect(screen.getByText("Beta United is stronger at home (1.5 vs 1.3 points per home game).")).toBeInTheDocument();
  });

  it("renders the too-close-to-call fallback without claims", () => {
    render(<VerdictCard verdict={{ ...VERDICT, winner_id: null, winner_name: null, text: "Evenly matched on the measured metrics." }} claims={[]} />);
    expect(screen.getByText("Evenly matched on the measured metrics.")).toBeInTheDocument();
    expect(screen.getByText(/too close to call/i)).toBeInTheDocument();
  });
});
