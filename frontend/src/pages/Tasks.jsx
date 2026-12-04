import { useMemo, useState } from "react";
import { CalendarDays, CheckSquare, Search, X } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import Modal from "../components/Modal";
import TaskDiscussion from "../components/TaskDiscussion";
import { PriorityBadge, StatusBadge } from "../components/TaskTable";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useWorkspace } from "../context/WorkspaceContext";

const statuses = ["Todo", "In Progress", "Completed"];
const priorities = ["Low", "Medium", "High"];

function isOverdue(task) {
  return task.dueDate && task.status !== "Completed"
    && new Date(`${task.dueDate}T23:59:59`) < new Date();
}

export default function Tasks() {
  const { myTasks, projects, loading, error, refresh, updateTaskStatus } = useWorkspace();
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [status, setStatus] = useState("All statuses");
  const [priority, setPriority] = useState("All priorities");
  const [projectId, setProjectId] = useState("All projects");
  const [overdueFilter, setOverdueFilter] = useState("All tasks");
  const [selectedTask, setSelectedTask] = useState(null);
  const [saveError, setSaveError] = useState("");
  const [saving, setSaving] = useState(false);
  const notify = useToast();

  const filteredTasks = useMemo(() => myTasks.filter((task) => {
    const text = `${task.title} ${task.projectName} ${task.description}`.toLowerCase();
    return text.includes(search.toLowerCase())
      && (status === "All statuses" || task.status === status)
      && (priority === "All priorities" || task.priority === priority)
      && (projectId === "All projects" || task.projectId === projectId)
      && (overdueFilter === "All tasks" || (overdueFilter === "Overdue" ? isOverdue(task) : !isOverdue(task)));
  }), [myTasks, search, status, priority, projectId, overdueFilter]);

  const saveStatus = async (event) => {
    event.preventDefault();
    if (!selectedTask) return;
    setSaving(true);
    setSaveError("");
    try {
      await updateTaskStatus(
        selectedTask.id,
        String(new FormData(event.currentTarget).get("status")),
      );
      setSelectedTask(null);
      notify("Task status updated.");
    } catch (requestError) {
      setSaveError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <div className="eyebrow-label">YOUR ASSIGNED WORK</div>
          <h1>My tasks <span className="heading-count">{filteredTasks.length}</span></h1>
          <p>Tasks assigned to {user?.name || "you"} across your projects.</p>
        </div>
      </div>

      <section className="task-overview-strip">
        {statuses.map((label) => (
          <div className="task-overview-item" key={label}>
            <i className={`overview-${label === "Todo" ? "todo" : label === "Completed" ? "completed" : "progress"}`} />
            <span>{label}</span>
            <strong>{myTasks.filter((task) => task.status === label).length}</strong>
          </div>
        ))}
        <div className="task-overview-item">
          <i className="overview-overdue" />
          <span>Overdue</span>
          <strong>{myTasks.filter(isOverdue).length}</strong>
        </div>
      </section>

      <section className="panel all-tasks-panel">
        <div className="projects-toolbar all-tasks-toolbar">
          <label className="toolbar-search">
            <Search size={17} />
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search my tasks..." aria-label="Search tasks" />
            {search && <button className="search-clear" onClick={() => setSearch("")} aria-label="Clear search"><X size={15} /></button>}
          </label>
          <div className="toolbar-right">
            <select className="filter-select" value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Filter by status">
              <option>All statuses</option>
              {statuses.map((value) => <option key={value}>{value}</option>)}
            </select>
            <select className="filter-select" value={priority} onChange={(event) => setPriority(event.target.value)} aria-label="Filter by priority">
              <option>All priorities</option>
              {priorities.map((value) => <option key={value}>{value}</option>)}
            </select>
            <select className="filter-select" value={projectId} onChange={(event) => setProjectId(event.target.value)} aria-label="Filter by project">
              <option>All projects</option>
              {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
            </select>
            <select className="filter-select" value={overdueFilter} onChange={(event) => setOverdueFilter(event.target.value)} aria-label="Filter by overdue status">
              <option>All tasks</option>
              <option>Overdue</option>
              <option>Not overdue</option>
            </select>
          </div>
        </div>
        {(error || saveError) && <div className="inline-error" role="alert">{saveError || error}</div>}
        {loading ? <div className="empty-state" role="status">Loading your tasks…</div> : error ? (
          <div className="empty-state" role="alert">
            <h3>Tasks could not be loaded</h3>
            <p>Check the API connection and try again. Your task list has not been treated as empty.</p>
            <button className="button button-outline" onClick={refresh}>Retry</button>
          </div>
        ) : filteredTasks.length ? (
          <>
          <div className="table-wrap">
            <table className="task-table my-task-table">
              <thead><tr><th>Task</th><th>Project</th><th>Priority</th><th>Status</th><th>Due date</th><th>Assigned</th><th>Created by</th><th /></tr></thead>
              <tbody>
                {filteredTasks.map((task) => (
                  <tr key={task.id}>
                    <td><button className="task-title-button" onClick={() => { setSelectedTask(task); setSaveError(""); }}>{task.title}</button></td>
                    <td>{task.projectName}</td>
                    <td><span className={`priority-badge priority-${task.priority.toLowerCase()}`}><i />{task.priority}</span></td>
                    <td><span className={`status-badge ${task.status === "Completed" ? "status-complete" : task.status === "In Progress" ? "status-progress" : "status-todo"}`}><i />{task.status}</span></td>
                    <td>{isOverdue(task) ? <span className="overdue-label">Overdue · </span> : null}{task.dueDate || "No date"}</td>
                    <td>{task.assignedAt ? new Date(task.assignedAt).toLocaleDateString() : "—"}</td>
                    <td>{task.createdByName}</td>
                    <td><button className="button button-outline button-small" onClick={() => { setSelectedTask(task); setSaveError(""); }}>Details</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
            <div className="mobile-task-list my-task-mobile-list">
              {filteredTasks.map((task) => (
                <button
                  type="button"
                  className="mobile-task-card mobile-task-card-action"
                  key={task.id}
                  aria-label={`View details for ${task.title}`}
                  onClick={() => { setSelectedTask(task); setSaveError(""); }}
                >
                  <span className="mobile-task-top"><strong>{task.title}</strong><PriorityBadge priority={task.priority} /></span>
                  <span className="my-task-mobile-project">{task.projectName}</span>
                  <span className="mobile-task-bottom"><StatusBadge status={task.status} /><span>Due {task.dueDate || "No date"}</span></span>
                  <span className="my-task-mobile-meta">Assigned {task.assignedAt ? new Date(task.assignedAt).toLocaleDateString() : "—"} · Created by {task.createdByName}</span>
                </button>
              ))}
            </div>
            </>
        ) : (
          <div className="empty-state">
            <div className="empty-icon"><CheckSquare size={22} /></div>
            <h3>{myTasks.length ? "No matching tasks" : "Nothing assigned yet"}</h3>
            <p>{myTasks.length ? "Adjust search or filters to find your tasks." : "Tasks assigned to you will appear here."}</p>
          </div>
        )}
      </section>

      <Modal open={Boolean(selectedTask)} onClose={() => setSelectedTask(null)} title={selectedTask?.title || "Task details"} description={selectedTask?.projectName || ""}>
        {selectedTask && (
          <>
          <form className="modal-form" onSubmit={saveStatus}>
            <p>{selectedTask.description || "No task description provided."}</p>
            <p className="task-detail-meta"><CalendarDays size={15} /> Due {selectedTask.dueDate || "date not set"}</p>
            <p className="task-detail-meta">Created by {selectedTask.createdByName}</p>
            <label>Status
              <select name="status" defaultValue={selectedTask.status}>
                {statuses.map((value) => <option key={value}>{value}</option>)}
              </select>
            </label>
            {saveError && <p className="form-error" role="alert">{saveError}</p>}
            <div className="modal-actions">
              <button type="button" className="button button-outline" onClick={() => setSelectedTask(null)}>Close</button>
              <button type="submit" className="button button-primary" disabled={saving}>{saving ? "Saving…" : "Update status"}</button>
            </div>
          </form>
          <TaskDiscussion taskId={selectedTask.id} taskTitle={selectedTask.title} />
          </>
        )}
      </Modal>
    </>
  );
}
