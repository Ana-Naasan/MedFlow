import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const useHealthMock = vi.fn();

vi.mock("@/lib/api/hooks", () => ({
  useHealth: () => useHealthMock(),
}));

import { HealthCard } from "@/components/clinic/HealthCard";

describe("HealthCard", () => {
  it("renders Healthy when /health returns status ok alongside metadata fields", () => {
    useHealthMock.mockReturnValue({
      data: {
        status: "ok",
        service: "medflow-backend",
        timestamp: "2026-12-23T20:00:00+00:00",
      },
      isPending: false,
      isError: false,
      error: null,
    });

    render(<HealthCard />);

    expect(screen.getByText("Healthy")).toBeTruthy();
    expect(screen.queryByText("Degraded")).toBeNull();
    expect(screen.getByText("medflow-backend")).toBeTruthy();
  });

  it("renders Degraded when status is non-affirmative", () => {
    useHealthMock.mockReturnValue({
      data: {
        status: "error",
        service: "medflow-backend",
      },
      isPending: false,
      isError: false,
      error: null,
    });

    render(<HealthCard />);

    expect(screen.getByText("Degraded")).toBeTruthy();
  });
});
