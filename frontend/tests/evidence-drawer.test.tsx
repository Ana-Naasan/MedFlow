import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SpanHighlight } from "@/components/packet/EvidenceDrawer";

describe("SpanHighlight", () => {
  it("highlights the entire verbatim snippet and shows page-level char offsets", () => {
    const snippet = "Warfarin 5 mg oral Anticoagulant Daily";
    const { container } = render(
      <SpanHighlight
        span={{ page: 2, start: 143, end: 183, snippet }}
      />,
    );

    expect(screen.getByText(/PDF · Page 2/)).toBeInTheDocument();
    expect(screen.getByText(/chars 143\.\.183/)).toBeInTheDocument();
    const mark = container.querySelector("mark");
    expect(mark?.textContent).toBe(snippet);
  });

  it("does not slice into snippet when page offsets happen to fall within snippet.length", () => {
    // Regression: previously end <= snippet.length sliced snippet.slice(start, end)
    // as if page-level offsets were snippet-relative.
    const snippet = "1. Atrial fibrillation (I48.0)";
    const { container } = render(
      <SpanHighlight
        span={{ page: 1, start: 4, end: 18, snippet }}
      />,
    );

    expect(screen.getByText(/PDF · Page 1/)).toBeInTheDocument();
    expect(screen.getByText(/chars 4\.\.18/)).toBeInTheDocument();
    const mark = container.querySelector("mark");
    expect(mark?.textContent).toBe(snippet);
  });
});
