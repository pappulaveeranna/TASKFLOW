import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Dashboard from "./Dashboard";

const { mockSaveTask, mockRefresh, mockApiRequest, mockNotify } = vi.hoisted(() => ({
  mockSaveTask: vi.fn(),
  mockRefresh: vi.fn(),
  mockApiRequest: vi.fn(),
  mockNotify: vi.fn(),
}));

vi.mock("../context/WorkspaceContext", () => ({
  useWorkspace: () => ({
    projects: [{
      id: "7",
      name: "Online Shopping Management System",
      role: "OWNER",
      members: [
        { id: 21, name: "Morgan Lead", role: "TEAM_LEAD" },
        { id: 17, name: "Taylor Employee", role: "MEMBER" },
      ],
      color: "#5b6df8",
      icon: "✳",
      progress: 0,
    }, {
      id: "8",
      name: "Documentation Portal",
      role: "TEAM_LEAD",
      members: [{ id: 24, name: "Jordan Member", role: "MEMBER" }],
      color: "#f49b4b",
      icon: "◈",
      progress: 0,
    }],
    tasks: [],
    dashboard: {
      total_accessible_projects: 2,
      owned_projects: 1,
      member_projects: 1,
      my_assigned_tasks: 3,
      completed_tasks: 4,
      completion_percentage: 50,
      overdue_tasks: 1,
      total_accessible_tasks: 8,
      tasks_by_status: { TODO: 2, IN_PROGRESS: 2, COMPLETED: 4 },
      project_progress: [],
    },
    refresh: mockRefresh,
    saveTask: mockSaveTask,
    loading: false,
    error: "",
  }),
}));
vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ user: { name: "Alex Morgan" }, token: "test-token" }),
}));
vi.mock("../context/ToastContext", () => ({
  useToast: () => mockNotify,
}));
vi.mock("../api", () => ({ apiRequest: mockApiRequest }));
vi.mock("../components/TaskTable", () => ({ default: () => null }));
vi.mock("recharts", () => ({
  Cell: () => null,
  Pie: () => null,
  PieChart: ({ children }) => <div>{children}</div>,
  ResponsiveContainer: ({ children }) => <div>{children}</div>,
  Tooltip: () => null,
}));

describe("Dashboard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockApiRequest.mockResolvedValue({ items: [] });
  });

  it("offers project members as assignees and submits the selected member", async () => {
    mockSaveTask.mockResolvedValueOnce({});
    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: "New task" }));
    expect(screen.getByRole("link", { name: "Manage team members" })).toHaveAttribute("href", "/projects/7?tab=Team%20Members");
    fireEvent.change(screen.getByLabelText("Task name"), { target: { value: "Prepare product catalog" } });
    fireEvent.change(screen.getByLabelText("Task description"), { target: { value: "Collect product details and images." } });
    expect(screen.getByRole("option", { name: "Taylor Employee (TEAM MEMBER)" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Assignee"), { target: { value: "17" } });
    fireEvent.click(screen.getByRole("button", { name: "Create task" }));

    await waitFor(() => expect(mockSaveTask).toHaveBeenCalledWith(expect.objectContaining({
      title: "Prepare product catalog",
      description: "Collect product details and images.",
      projectId: "7",
      assignedTo: 17,
    })));
  });

  it("clears the assignee when the selected project changes", () => {
    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: "New task" }));
    fireEvent.change(screen.getByLabelText("Assignee"), { target: { value: "17" } });
    fireEvent.change(screen.getByLabelText("Project"), { target: { value: "8" } });

    expect(screen.getByLabelText("Assignee")).toHaveValue("");
    expect(screen.queryByRole("option", { name: "Taylor Employee (TEAM MEMBER)" })).not.toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Jordan Member (TEAM MEMBER)" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Add a registered teammate")).not.toBeInTheDocument();
  });

  it("lets an owner add a registered teammate and assigns the task to them", async () => {
    mockApiRequest.mockImplementation((path, options = {}) => (
      options.method === "POST"
        ? Promise.resolve({})
        : Promise.resolve({ items: [{ id: 22, name: "Riley Employee", email: "riley@example.com" }] })
    ));
    mockSaveTask.mockResolvedValueOnce({});
    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: "New task" }));
    await waitFor(() => expect(screen.getByRole("option", { name: "Riley Employee · riley@example.com" })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Add member" }));

    await waitFor(() => expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/projects/7/members",
      expect.objectContaining({
        method: "POST",
        token: "test-token",
        body: { email: "riley@example.com" },
      }),
    ));
    expect(mockRefresh).toHaveBeenCalledOnce();
    expect(mockNotify).toHaveBeenCalledWith("Riley Employee added to the project and selected as assignee.");
    expect(screen.getByLabelText("Assignee")).toHaveValue("22");
    expect(screen.getByRole("option", { name: "Riley Employee (TEAM MEMBER)" })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Task name"), { target: { value: "Prepare product catalog" } });
    fireEvent.click(screen.getByRole("button", { name: "Create task" }));
    await waitFor(() => expect(mockSaveTask).toHaveBeenCalledWith(expect.objectContaining({
      projectId: "7",
      assignedTo: 22,
    })));
  });

  it("renders live workspace metrics and the empty progress state", () => {
    render(
      <MemoryRouter>
        <Dashboard />
      </MemoryRouter>,
    );

    expect(screen.getByRole("heading", { name: /good morning, alex/i })).toBeInTheDocument();
    expect(screen.getByText("Total projects")).toBeInTheDocument();
    expect(screen.getByText("My assigned tasks")).toBeInTheDocument();
    expect(screen.getByText("No project progress to show yet.")).toBeInTheDocument();
  });
});
