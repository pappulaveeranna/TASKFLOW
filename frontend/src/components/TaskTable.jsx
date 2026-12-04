import { CalendarDays, MoreHorizontal } from "lucide-react";

export function StatusBadge({ status }) {
  const styles = { Todo: "status-todo", "In Progress": "status-progress", Completed: "status-complete" };
  return <span className={`status-badge ${styles[status] || "status-todo"}`}><i />{status}</span>;
}

export function PriorityBadge({ priority }) {
  return <span className={`priority-badge priority-${priority.toLowerCase()}`}><i />{priority}</span>;
}

export default function TaskTable({ tasks, onEdit, showProject = true, compact = false }) {
  if (!tasks.length) {
    return (
      <div className="empty-state">
        <div className="empty-icon"><CalendarDays size={22} /></div>
        <h3>No tasks found</h3>
        <p>Try adjusting your filters or add a new task to get started.</p>
      </div>
    );
  }
  return (
    <div className={`table-wrap ${compact ? "table-compact" : ""}`}>
      <table className="task-table">
        <thead><tr><th>Task name</th>{showProject && <th>Project</th>}<th>Assignee</th><th>Due date</th><th>Priority</th><th>Status</th><th aria-label="Actions" /></tr></thead>
        <tbody>
          {tasks.map((task) => (
            <tr key={task.id}>
              <td>{onEdit ? <button className="task-title-button" onClick={() => onEdit(task)}>{task.title}</button> : <span className="task-title-button task-title-static">{task.title}</span>}</td>
              {showProject && <td><span className="project-cell"><i style={{ background: task.projectColor || "#dce2ff" }} />{task.projectName}</span></td>}
              <td><span className="assignee-cell"><span className="avatar avatar-xs" style={{ background: task.assignee.color }}>{task.assignee.initials}</span>{task.assignee.name}</span></td>
              <td className="date-cell">{task.dueDate ? new Date(`${task.dueDate}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" }) : "No date"}</td>
              <td><PriorityBadge priority={task.priority} /></td>
              <td><StatusBadge status={task.status} /></td>
              <td>{onEdit && <button className="icon-button table-more" aria-label={`Edit ${task.title}`} onClick={() => onEdit(task)}><MoreHorizontal size={18} /></button>}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="mobile-task-list">
        {tasks.map((task) => (
          <div className={`mobile-task-card ${onEdit ? "mobile-task-card-action" : ""}`} key={task.id} role={onEdit ? "button" : undefined} tabIndex={onEdit ? 0 : undefined} onClick={onEdit ? () => onEdit(task) : undefined} onKeyDown={onEdit ? (event) => event.key === "Enter" && onEdit(task) : undefined}>
            <span className="mobile-task-top"><strong>{task.title}</strong><PriorityBadge priority={task.priority} /></span>
            <span className="mobile-task-bottom"><StatusBadge status={task.status} /><span className="assignee-cell"><span className="avatar avatar-xs" style={{ background: task.assignee.color }}>{task.assignee.initials}</span>{task.assignee.name}</span></span>
          </div>
        ))}
      </div>
    </div>
  );
}
