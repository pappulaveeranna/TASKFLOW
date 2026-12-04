import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { apiRequest } from "../api";
import NotificationBell from "./NotificationBell";

vi.mock("../api", () => ({ apiRequest: vi.fn() }));
vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ token: "test-token" }),
}));

const notification = {
  id: 14,
  kind: "task.assigned",
  title: "A task was assigned to you",
  message: "Prepare the release was assigned to you.",
  actor_name: "Alex Morgan",
  project_id: 3,
  task_id: 9,
  email_status: "not_configured",
  created_at: "2026-12-02T10:00:00",
  read_at: null,
};

function CurrentPath() {
  const location = useLocation();
  return <p>{location.pathname}{location.search}</p>;
}

function renderInbox() {
  return render(
    <MemoryRouter>
      <NotificationBell />
      <Routes>
        <Route path="/" element={<p>Home</p>} />
        <Route path="/projects/:projectId" element={<p>Project opened</p>} />
      </Routes>
      <CurrentPath />
    </MemoryRouter>,
  );
}

describe("NotificationBell", () => {
  it("opens a task from the inbox and marks it read", async () => {
    apiRequest.mockImplementation((path) => {
      if (path === "/api/notifications?page=1&page_size=30") {
        return Promise.resolve({
          items: [notification],
          total: 1,
          unread_count: 1,
          page: 1,
          page_size: 30,
        });
      }
      if (path === "/api/notifications/14/read") {
        return Promise.resolve({ ...notification, read_at: "2026-12-02T10:01:00" });
      }
      return Promise.resolve({});
    });
    renderInbox();

    fireEvent.click(screen.getByRole("button", { name: /notifications/i }));
    fireEvent.click(await screen.findByRole("button", { name: /a task was assigned to you/i }));

    expect(await screen.findByText("Project opened")).toBeInTheDocument();
    expect(screen.getByText("/projects/3?tab=Tasks&task=9")).toBeInTheDocument();
    expect(apiRequest).toHaveBeenCalledWith("/api/notifications/14/read", {
      method: "PATCH",
      token: "test-token",
    });
  });

  it("marks the recipient's unread notifications as read", async () => {
    apiRequest.mockImplementation((path) => {
      if (path === "/api/notifications?page=1&page_size=30") {
        return Promise.resolve({
          items: [notification],
          total: 1,
          unread_count: 1,
          page: 1,
          page_size: 30,
        });
      }
      return Promise.resolve({ updated_count: 1 });
    });
    renderInbox();

    fireEvent.click(screen.getByRole("button", { name: /notifications/i }));
    fireEvent.click(await screen.findByRole("button", { name: /mark all notifications read/i }));

    expect(await screen.findByText("0 unread")).toBeInTheDocument();
    expect(apiRequest).toHaveBeenCalledWith("/api/notifications/read-all", {
      method: "PATCH",
      token: "test-token",
    });
  });
});
