import { render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProjectDetails from "./ProjectDetails";

const { mockApiRequest, mockProject, mockTasks } = vi.hoisted(() => ({
  mockApiRequest: vi.fn(),
  mockTasks: [],
  mockProject: {
    id: "7",
    name: "Online Shopping Management System",
    description: "",
    role: "OWNER",
    members: [
      {
        id: 1,
        name: "Pappula Veeranna",
        email: "pappulaveeranna@gmail.com",
        role: "OWNER",
        joinedAt: "2026-12-02T00:00:00",
        initials: "PV",
      },
      {
        id: 2,
        name: "Ram Kumar With A Long Display Name",
        email: "ram.kumar.with.a.long.email@example.com",
        role: "MEMBER",
        joinedAt: "2026-12-02T00:00:00",
        initials: "RK",
      },
    ],
    color: "#5b6df8",
    icon: "✳",
    progress: 0,
    dueDate: "",
    status: "Active",
    priority: "Medium",
    projectKey: "",
    category: "",
    startDate: "2026-12-02",
    ownerName: "Pappula Veeranna",
  },
}));

vi.mock("../context/WorkspaceContext", () => ({
  useWorkspace: () => ({
    projects: [mockProject],
    tasks: mockTasks,
    saveTask: vi.fn(),
    deleteTask: vi.fn(),
    refresh: vi.fn(),
    loading: false,
  }),
}));
vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ token: "test-token" }),
}));
vi.mock("../context/ToastContext", () => ({
  useToast: () => vi.fn(),
}));
vi.mock("../api", () => ({ apiRequest: mockApiRequest }));
vi.mock("../components/TaskTable", () => ({ default: () => null }));
vi.mock("../components/TaskDiscussion", () => ({ default: () => null }));

describe("ProjectDetails team members", () => {
  beforeEach(() => {
    mockTasks.length = 0;
    mockApiRequest.mockImplementation((path) => {
      if (path.endsWith("/workload")) {
        return Promise.resolve({
          members: [
            { user_id: 1, total_assigned_tasks: 2, completed_tasks: 1, todo_tasks: 0, in_progress_tasks: 1 },
            { user_id: 2, total_assigned_tasks: 4, completed_tasks: 1, todo_tasks: 1, in_progress_tasks: 2 },
          ],
        });
      }
      return Promise.resolve({ items: [] });
    });
  });

  it("keeps member details separate and counts pending tasks from both unfinished statuses", async () => {
    render(
      <MemoryRouter initialEntries={["/projects/7?tab=Team%20Members"]}>
        <Routes>
          <Route path="/projects/:projectId" element={<ProjectDetails />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByRole("group", { name: "Task statistics for Ram Kumar With A Long Display Name" })).toBeInTheDocument();
    expect(screen.getByText("ram.kumar.with.a.long.email@example.com")).toBeInTheDocument();
    const ownerRow = screen.getByText("Pappula Veeranna").closest(".team-member-row");
    expect(within(ownerRow).getByText("TEAM LEAD")).toBeInTheDocument();
    const memberRow = screen.getByText("Ram Kumar With A Long Display Name").closest(".team-member-row");
    expect(within(memberRow).getByText("TEAM MEMBER")).toBeInTheDocument();
    expect(within(memberRow).getByText("Joined")).toBeInTheDocument();
    expect(memberRow.querySelector("time")).toHaveAttribute("datetime", "2026-12-02T00:00:00");

    const stats = screen.getByRole("group", { name: "Task statistics for Ram Kumar With A Long Display Name" });
    expect(within(stats).getByText("Assigned")).toBeInTheDocument();
    expect(within(stats).getByText("4")).toBeInTheDocument();
    expect(within(stats).getByText("Completed")).toBeInTheDocument();
    expect(within(stats).getByText("1")).toBeInTheDocument();
    expect(within(stats).getByText("Pending")).toBeInTheDocument();
    expect(within(stats).getByText("3")).toBeInTheDocument();
  });

  it("opens a notification-linked task in read-only details instead of the edit form", async () => {
    mockTasks.push({
      id: "9",
      projectId: "7",
      title: "Prepare release notes",
      description: "Summarize the completed work.",
      status: "In Progress",
      priority: "High",
      progress: 45,
      assignedTo: 2,
      assignee: { name: "Ram Kumar" },
      dueDate: "2026-12-10",
      createdByName: "Pappula Veeranna",
    });

    render(
      <MemoryRouter initialEntries={["/projects/7?tab=Tasks&task=9"]}>
        <Routes>
          <Route path="/projects/:projectId" element={<ProjectDetails />} />
        </Routes>
      </MemoryRouter>,
    );

    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("Prepare release notes");
    expect(dialog).toHaveTextContent("Summarize the completed work.");
    expect(dialog).toHaveTextContent("Progress: 45%");
    expect(dialog).toHaveTextContent("Assigned to: Ram Kumar");
    expect(within(dialog).queryByRole("textbox", { name: "Task name" })).not.toBeInTheDocument();
    expect(within(dialog).queryByRole("button", { name: "Save changes" })).not.toBeInTheDocument();
  });
});
