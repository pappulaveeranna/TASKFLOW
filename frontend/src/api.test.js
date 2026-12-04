import { afterEach, describe, expect, it, vi } from "vitest";
import { API_UNAUTHORIZED_EVENT, ApiError, apiRequest } from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("apiRequest", () => {
  it("sends a bearer token and JSON body", async () => {
    const fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 201,
      json: async () => ({ id: 8 }),
    });
    vi.stubGlobal("fetch", fetch);

    await expect(apiRequest("/api/tasks", {
      method: "POST",
      token: "test-token",
      body: { title: "Write tests" },
    })).resolves.toEqual({ id: 8 });

    expect(fetch).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/tasks$/),
      expect.objectContaining({
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          Authorization: "Bearer test-token",
        },
        body: JSON.stringify({ title: "Write tests" }),
      }),
    );
  });

  it("normalizes validation errors from FastAPI", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      json: async () => ({
        detail: [{ msg: "Title cannot be blank" }, { msg: "Project is required" }],
      }),
    }));

    await expect(apiRequest("/api/tasks")).rejects.toMatchObject({
      name: "ApiError",
      message: "Title cannot be blank Project is required",
      status: 422,
    });
  });

  it("surfaces API connection errors", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));

    await expect(apiRequest("/api/projects")).rejects.toBeInstanceOf(ApiError);
  });

  it("notifies auth state when a token-authenticated request is unauthorized", async () => {
    const onUnauthorized = vi.fn();
    window.addEventListener(API_UNAUTHORIZED_EVENT, onUnauthorized);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ detail: "Could not validate credentials" }),
    }));

    await expect(apiRequest("/api/notifications", { token: "expired-token" }))
      .rejects.toMatchObject({ status: 401 });

    expect(onUnauthorized).toHaveBeenCalledWith(
      expect.objectContaining({ detail: { token: "expired-token" } }),
    );
    window.removeEventListener(API_UNAUTHORIZED_EVENT, onUnauthorized);
  });
});
