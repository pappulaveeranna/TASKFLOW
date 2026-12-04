import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import Tasks from "./Tasks";

vi.mock("../context/WorkspaceContext", () => ({
  useWorkspace: () => ({
    myTasks: [{
      id: "1",
      title: "Prepare release checklist",
      projectName: "Team Flow Acceptance Project",
      description: "Complete the release checklist.",
      priority: "High",
      status: "Todo",
      dueDate: "2026-12-10",
      assignedAt: "2026-12-02T10:00:00",
      createdByName: "Flow Lead",
    }],
    projects: [],
    loading: false,
    error: "",
    refresh: vi.fn(),
    updateTaskStatus: vi.fn(),
  }),
}));

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ user: { name: "Flow Member" } }),
}));

vi.mock("../context/ToastContext", () => ({
  useToast: () => vi.fn(),
}));

vi.mock("../components/TaskDiscussion", () => ({
  default: () => null,
}));

describe("My Tasks", () => {
  it("shows assigned task details in the mobile card and opens its status view", () => {
    render(
      <MemoryRouter>
        <Tasks />
      </MemoryRouter>,
    );

    const taskCard = screen.getByRole("button", { name: "View details for Prepare release checklist" });
    expect(taskCard).toHaveTextContent("Team Flow Acceptance Project");
    expect(taskCard).toHaveTextContent("High");
    expect(taskCard).toHaveTextContent("Todo");
    expect(taskCard).toHaveTextContent("Due 2026-12-10");

    fireEvent.click(taskCard);

    expect(screen.getByRole("dialog")).toHaveTextContent("Complete the release checklist.");
    expect(screen.getByRole("dialog")).toHaveTextContent("Created by Flow Lead");
  });
});
