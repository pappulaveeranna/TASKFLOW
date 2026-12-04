import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { apiRequest } from "./api";

vi.mock("./api", () => ({
  API_UNAUTHORIZED_EVENT: "taskflow:unauthorized",
  apiRequest: vi.fn(),
}));

describe("application routes", () => {
  it("redirects an unauthenticated visitor from a protected page to login", async () => {
    localStorage.clear();
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByRole("heading", { name: "Sign in to TaskFlow" })).toBeInTheDocument();
    expect(apiRequest).not.toHaveBeenCalled();
  });
});
