import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Profile from "./Profile";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

vi.mock("../context/AuthContext", () => ({ useAuth: vi.fn() }));
vi.mock("../context/ToastContext", () => ({ useToast: vi.fn() }));

describe("Profile", () => {
  const updateProfile = vi.fn();
  const updateProfilePhoto = vi.fn();
  const changePassword = vi.fn();
  const notify = vi.fn();
  const nativeScrollIntoView = HTMLElement.prototype.scrollIntoView;

  beforeEach(() => {
    vi.clearAllMocks();
    window.history.replaceState(null, "", "/");
    Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
      configurable: true,
      value: vi.fn(),
    });
    useAuth.mockReturnValue({
      user: { name: "Alex Morgan", email: "alex@example.com" },
      updateProfile,
      updateProfilePhoto,
      changePassword,
    });
    useToast.mockReturnValue(notify);
  });

  afterEach(() => {
    if (nativeScrollIntoView) {
      Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
        configurable: true,
        value: nativeScrollIntoView,
      });
    } else {
      delete HTMLElement.prototype.scrollIntoView;
    }
    window.history.replaceState(null, "", "/");
  });

  it("navigates to each settings section and marks it active", () => {
    render(<Profile />);
    const securityLink = screen.getByRole("link", { name: /password & security/i });
    fireEvent.click(securityLink);

    expect(window.location.hash).toBe("#security");
    expect(securityLink).toHaveAttribute("aria-current", "location");
    expect(HTMLElement.prototype.scrollIntoView).toHaveBeenCalledWith({
      behavior: "smooth",
      block: "start",
    });

    const notificationsLink = screen.getByRole("link", { name: "Notifications" });
    fireEvent.click(notificationsLink);
    expect(window.location.hash).toBe("#notifications");
    expect(notificationsLink).toHaveAttribute("aria-current", "location");
  });

  it("uploads a selected profile photo", async () => {
    render(<Profile />);
    const photo = new File(
      [new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10])],
      "avatar.png",
      { type: "image/png" },
    );

    fireEvent.change(screen.getByLabelText("Choose profile photo"), {
      target: { files: [photo] },
    });

    await waitFor(() => expect(updateProfilePhoto).toHaveBeenCalledOnce());
    expect(updateProfilePhoto.mock.calls[0][0]).toMatch(/^data:image\/png;base64,/);
    expect(notify).toHaveBeenCalledWith("Profile photo updated.");
  });

  it("submits a confirmed password change", async () => {
    render(<Profile />);
    fireEvent.click(screen.getByRole("button", { name: /change password/i }));

    fireEvent.change(screen.getByLabelText("Current password"), {
      target: { value: "OldPassword123" },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "NewPassword123" },
    });
    fireEvent.change(screen.getByLabelText("Confirm new password"), {
      target: { value: "NewPassword123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update password" }));

    await waitFor(() => expect(changePassword).toHaveBeenCalledWith(
      "OldPassword123",
      "NewPassword123",
    ));
    expect(notify).toHaveBeenCalledWith("Password changed successfully.");
  });
});
