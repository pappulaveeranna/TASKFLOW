const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
export const API_UNAUTHORIZED_EVENT = "taskflow:unauthorized";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export async function apiRequest(path, { method = "GET", token, body } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(
      `Could not connect to the TaskFlow API at ${API_BASE_URL}. Check that the backend is running.`,
    );
  }

  const result = response.status === 204 ? null : await response.json();
  if (!response.ok) {
    if (response.status === 401 && token && typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent(API_UNAUTHORIZED_EVENT, {
        detail: { token },
      }));
    }
    const detail = result?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).filter(Boolean).join(" ")
      : detail;
    throw new ApiError(
      message || `The request failed with status ${response.status}.`,
      response.status,
    );
  }

  return result;
}
