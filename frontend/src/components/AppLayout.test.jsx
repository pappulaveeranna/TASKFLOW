import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AppLayout from "./AppLayout";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useWorkspace } from "../context/WorkspaceContext";

vi.mock("../context/AuthContext", () => ({ useAuth: vi.fn() }));
vi.mock("../context/ToastContext", () => ({ useToast: vi.fn() }));
vi.mock("../context/WorkspaceContext", () => ({ useWorkspace: vi.fn() }));
vi.mock("./NotificationBell", () => ({ default: () => null }));

function renderLayout() {
  return render(
    <MemoryRouter initialEntries={["/dashboard"]}>
      <Routes>
        <Route element={<AppLayout onSignOut={vi.fn()} />}>
          <Route path="/dashboard" element={<p>Dashboard page</p>} />
          <Route path="/projects" element={<p>Projects page</p>} />
          <Route path="/tasks" element={<p>Tasks page</p>} />
          <Route path="/profile" element={<p>Profile settings page</p>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe("AppLayout sidebar actions", () => {
  beforeEach(() => {
    useAuth.mockReturnValue({
      user: { name: "Alex Morgan", email: "alex@example.com" },
    });
    useToast.mockReturnValue(vi.fn());
    useWorkspace.mockReturnValue({ projects: [], myTasks: [] });
  });

  it("opens the help guide and its task link navigates to Tasks", () => {
    renderLayout();
    fireEvent.click(screen.getByRole("button", { name: "Help & support" }));

    expect(screen.getByRole("dialog")).toHaveTextContent("Projects and team members");
    fireEvent.click(screen.getByRole("link", { name: "Go to my tasks" }));

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByText("Tasks page")).toBeInTheDocument();
  });

  it("opens the existing profile settings from Settings", () => {
    renderLayout();
    fireEvent.click(screen.getByRole("button", { name: "Settings" }));

    expect(screen.getByText("Profile settings page")).toBeInTheDocument();
  });
});
