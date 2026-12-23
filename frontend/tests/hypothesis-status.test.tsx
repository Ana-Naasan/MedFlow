import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { HypothesisActions } from "@/components/packet/HypothesisActions";
import { HypothesisCard } from "@/components/packet/HypothesisCard";
import type { Hypothesis } from "@/lib/api/types";

function makeHypothesis(status?: Hypothesis["status"]): Hypothesis {
  return {
    id: "hyp-1",
    title: "Warfarin + Aspirin interaction",
    why: "May be associated with increased bleeding risk.",
    severity: "high",
    confidence: "medium",
    status,
    citations: [{ kind: "resource", ref: "Patient/DEMO-001", label: "Patient" }],
  };
}

function renderCard(status?: Hypothesis["status"]) {
  const client = new QueryClient();
  const hyp = makeHypothesis(status);
  return render(
    <QueryClientProvider client={client}>
      <HypothesisCard
        hypothesis={hyp}
        actions={<HypothesisActions hypothesis={hyp} patientId="DEMO-001" />}
      />
    </QueryClientProvider>,
  );
}

describe("Hypothesis status rendering", () => {
  it("defaults missing status to pending with both buttons enabled", () => {
    renderCard(undefined);
    const ack = screen.getByRole("button", { name: /Acknowledge for review/i });
    const dismiss = screen.getByRole("button", { name: /Dismiss/i });
    expect(ack).not.toBeDisabled();
    expect(dismiss).not.toBeDisabled();
  });

  it("renders acknowledged badge and disables Acknowledge when confirmed", () => {
    renderCard("confirmed");
    expect(screen.getAllByText("Acknowledged").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByRole("button", { name: /Acknowledge for review/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Dismiss/i })).not.toBeDisabled();
  });

  it("keeps dismissed hypothesis visible with Dismissed badge and disabled Dismiss button", () => {
    renderCard("dismissed");
    expect(screen.getAllByText("Dismissed").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByRole("button", { name: /Dismiss/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Acknowledge for review/i })).not.toBeDisabled();
  });
});
