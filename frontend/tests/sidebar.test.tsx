import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const useSessionMock = vi.fn();

vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
}));

vi.mock("next-auth/react", () => ({
  useSession: () => useSessionMock(),
  signOut: vi.fn(),
}));

import { Sidebar } from "@/components/layout/Sidebar";

describe("Sidebar session identity", () => {
  it("renders the active signed-in clinician name, role, and initials", () => {
    useSessionMock.mockReturnValue({
      data: {
        user: {
          name: "Dr. James Chen",
          role: "Internist",
          email: "dr.chen@medflow.ca",
        },
      },
      status: "authenticated",
    });

    render(<Sidebar />);

    expect(screen.getByText("Dr. James Chen")).toBeInTheDocument();
    expect(screen.getByText("Internist")).toBeInTheDocument();
    expect(screen.getByText("JC")).toBeInTheDocument();
    expect(screen.queryByText("Dr. Bella Wu")).toBeNull();
  });

  it("falls back cleanly when session is absent", () => {
    useSessionMock.mockReturnValue({ data: null, status: "unauthenticated" });

    render(<Sidebar />);

    expect(screen.getAllByText("Clinician").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("CL")).toBeInTheDocument();
  });
});
