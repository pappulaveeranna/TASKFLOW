import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { apiRequest } from "../api";
import TaskDiscussion from "./TaskDiscussion";

vi.mock("../api", () => ({ apiRequest: vi.fn() }));
vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ token: "test-token" }),
}));

const question = {
  id: 21,
  task_id: 9,
  author_id: 6,
  author_name: "Casey Member",
  parent_comment_id: null,
  body: "Which release notes should I use?",
  created_at: "2026-12-02T10:00:00",
};

describe("TaskDiscussion", () => {
  it("loads task discussion and submits a question", async () => {
    const reply = {
      ...question,
      id: 22,
      author_name: "Morgan Lead",
      parent_comment_id: question.id,
      body: "Use the shared draft.",
    };
    apiRequest.mockImplementation((path, options = {}) => {
      if (options.method === "POST") return Promise.resolve(reply);
      return Promise.resolve({ items: [question] });
    });
    render(<TaskDiscussion taskId="9" taskTitle="Prepare the release" />);

    expect(await screen.findByText(question.body)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Reply to Casey Member" }));
    fireEvent.change(screen.getByRole("textbox", { name: "Write a reply" }), {
      target: { value: reply.body },
    });
    fireEvent.click(screen.getByRole("button", { name: "Reply" }));

    expect(await screen.findByText(reply.body)).toBeInTheDocument();
    expect(apiRequest).toHaveBeenCalledWith("/api/tasks/9/comments", {
      method: "POST",
      token: "test-token",
      body: {
        body: reply.body,
        parent_comment_id: question.id,
      },
    });
  });

  it("opens a full message thread and starts a reply conversation", async () => {
    const longMessage = [
      "The first part of the task update.",
      "This is the next line with the full requirements.",
      "Please confirm once the review is complete.",
    ].join("\n");
    const longQuestion = { ...question, body: longMessage };
    const reply = {
      ...question,
      id: 22,
      author_name: "Morgan Lead",
      parent_comment_id: question.id,
      body: "I will confirm after the review.",
    };
    apiRequest.mockImplementation((path, options = {}) => (
      options.method === "POST"
        ? Promise.resolve(reply)
        : Promise.resolve({ items: [longQuestion] })
    ));
    render(<TaskDiscussion taskId="9" taskTitle="Prepare the release" />);

    fireEvent.click(await screen.findByRole("button", {
      name: "Open conversation with Casey Member",
    }));

    const conversation = screen.getByRole("region", { name: "Message conversation" });
    expect(conversation).toHaveTextContent(
      /The first part of the task update\.\s+This is the next line with the full requirements\.\s+Please confirm once the review is complete\./,
    );
    const replyInput = screen.getByRole("textbox", { name: "Write a reply" });
    fireEvent.change(replyInput, { target: { value: reply.body } });
    fireEvent.click(screen.getByRole("button", { name: "Reply" }));

    expect(await screen.findByText(reply.body)).toBeInTheDocument();
    expect(apiRequest).toHaveBeenCalledWith("/api/tasks/9/comments", {
      method: "POST",
      token: "test-token",
      body: {
        body: reply.body,
        parent_comment_id: question.id,
      },
    });
  });

  it("shows discussion loading failures", async () => {
    apiRequest.mockRejectedValue(new Error("Task discussion could not be loaded"));
    render(<TaskDiscussion taskId="9" taskTitle="Prepare the release" />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Task discussion could not be loaded",
    );
  });
});
