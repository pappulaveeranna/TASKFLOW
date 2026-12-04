import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiRequest } from "../api";
import { AuthProvider, useAuth } from "./AuthContext";
import { LoginPage } from "../pages/AuthPages";

vi.mock("../api", () => ({
  API_UNAUTHORIZED_EVENT: "taskflow:unauthorized",
  apiRequest: vi.fn(),
}));

function AuthStatus() {
  const { authenticated, signOut, user } = useAuth();
  return (
    <div>
      <p>{authenticated ? `Signed in as ${user.name}` : "Signed out"}</p>
      <button onClick={signOut}>Sign out</button>
    </div>
  );
}

function renderLogin() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <LoginPage />
        <AuthStatus />
      </AuthProvider>
    </MemoryRouter>,
  );
}

function RejectCurrentSession() {
  const { token } = useAuth();
  return (
    <button
      onClick={() => window.dispatchEvent(new CustomEvent("taskflow:unauthorized", {
        detail: { token },
      }))}
    >
      Simulate expired session
    </button>
  );
}

describe("authentication UI", () => {
  beforeEach(() => {
    localStorage.clear();
    apiRequest.mockReset();
  });

  it("signs in, validates the user, and clears local session on sign-out", async () => {
    const user = { id: 5, name: "Alex Morgan", email: "alex@example.com" };
    apiRequest.mockImplementation((path) => {
      if (path === "/api/auth/login") {
        return Promise.resolve({ access_token: "jwt-test", user });
      }
      if (path === "/api/auth/me") return Promise.resolve(user);
      return Promise.resolve({});
    });
    renderLogin();

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "alex@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "ExamplePassword123" },
    });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByText("Signed in as Alex Morgan")).toBeInTheDocument();
    expect(localStorage.getItem("taskflow-access-token")).toBe("jwt-test");
    expect(apiRequest).toHaveBeenCalledWith("/api/auth/me", { token: "jwt-test" });

    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(screen.getByText("Signed out")).toBeInTheDocument());
    expect(localStorage.getItem("taskflow-access-token")).toBeNull();
  });

  it("shows failed login feedback without persisting a token", async () => {
    apiRequest.mockRejectedValue(new Error("Invalid email or password"));
    renderLogin();

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "alex@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "WrongPassword123" },
    });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
    expect(localStorage.getItem("taskflow-access-token")).toBeNull();
  });

  it("clears the active session after any authenticated request returns 401", async () => {
    localStorage.setItem("taskflow-access-token", "jwt-test");
    const user = { id: 5, name: "Alex Morgan", email: "alex@example.com" };
    apiRequest.mockResolvedValue(user);
    render(
      <AuthProvider>
        <AuthStatus />
        <RejectCurrentSession />
      </AuthProvider>,
    );

    expect(await screen.findByText("Signed in as Alex Morgan")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Simulate expired session" }));

    expect(await screen.findByText("Signed out")).toBeInTheDocument();
    expect(localStorage.getItem("taskflow-access-token")).toBeNull();
  });
});
