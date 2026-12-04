import { useCallback, useEffect, useRef, useState } from "react";
import { Bell, CheckCheck } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { apiRequest } from "../api";
import { useAuth } from "../context/AuthContext";

export default function NotificationBell() {
  const { token } = useAuth();
  const navigate = useNavigate();
  const rootRef = useRef(null);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadInbox = useCallback(async (showLoading = false) => {
    if (!token) return;
    if (showLoading) setLoading(true);
    setError("");
    try {
      const response = await apiRequest("/api/notifications?page=1&page_size=30", { token });
      setItems(response.items);
      setUnreadCount(response.unread_count);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      if (showLoading) setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    if (!token) return undefined;
    loadInbox(true);
    const intervalId = window.setInterval(() => loadInbox(), 30000);
    return () => window.clearInterval(intervalId);
  }, [loadInbox, token]);

  useEffect(() => {
    const closeOnOutsideClick = (event) => {
      if (rootRef.current && !rootRef.current.contains(event.target)) setOpen(false);
    };
    const closeOnEscape = (event) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsideClick);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, []);

  const openNotification = async (item) => {
    if (!item.read_at) {
      try {
        const updated = await apiRequest(`/api/notifications/${item.id}/read`, {
          method: "PATCH",
          token,
        });
        setItems((current) => current.map((notification) => (
          notification.id === item.id ? updated : notification
        )));
        setUnreadCount((current) => Math.max(0, current - 1));
      } catch (requestError) {
        setError(requestError.message);
        return;
      }
    }

    setOpen(false);
    if (item.project_id) {
      const taskQuery = item.task_id ? `&task=${item.task_id}` : "";
      navigate(`/projects/${item.project_id}?tab=Tasks${taskQuery}`);
    } else {
      navigate("/tasks");
    }
  };

  const markAllRead = async () => {
    try {
      await apiRequest("/api/notifications/read-all", { method: "PATCH", token });
      const readAt = new Date().toISOString();
      setItems((current) => current.map((item) => ({ ...item, read_at: item.read_at || readAt })));
      setUnreadCount(0);
    } catch (requestError) {
      setError(requestError.message);
    }
  };

  return (
    <div className="notification-menu" ref={rootRef}>
      <button
        className="icon-button notification-button"
        aria-label={`Notifications${unreadCount ? `, ${unreadCount} unread` : ""}`}
        aria-expanded={open}
        aria-controls="notification-inbox"
        onClick={() => {
          setOpen((current) => !current);
          if (!open) loadInbox(true);
        }}
      >
        <Bell size={18} />
        {unreadCount > 0 && <span className="notification-count">{unreadCount > 99 ? "99+" : unreadCount}</span>}
      </button>
      {open && (
        <section className="notification-inbox" id="notification-inbox" aria-label="Notifications">
          <div className="notification-inbox-heading">
            <div><strong>Notifications</strong><small>{unreadCount} unread</small></div>
            <button type="button" onClick={markAllRead} disabled={!unreadCount} aria-label="Mark all notifications read">
              <CheckCheck size={15} />Mark all read
            </button>
          </div>
          {error && <p className="notification-error" role="alert">{error}</p>}
          {loading && !items.length ? (
            <div className="notification-empty" role="status">Loading notifications…</div>
          ) : items.length ? (
            <ul className="notification-list">
              {items.map((item) => (
                <li key={item.id}>
                  <button
                    className={`notification-item ${item.read_at ? "" : "notification-unread"}`}
                    onClick={() => openNotification(item)}
                  >
                    <span className="notification-unread-dot" />
                    <span className="notification-item-content">
                      <strong>{item.title}</strong>
                      <span>{item.message}</span>
                      <time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <div className="notification-empty">You're all caught up.</div>
          )}
        </section>
      )}
    </div>
  );
}
