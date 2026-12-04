import { useEffect, useMemo, useState } from "react";
import { Activity as ActivityIcon, ArrowLeft, CalendarDays, Check, Plus, Search, Users } from "lucide-react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import Modal from "../components/Modal";
import TaskDiscussion from "../components/TaskDiscussion";
import TaskTable from "../components/TaskTable";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useWorkspace } from "../context/WorkspaceContext";
import { apiRequest } from "../api";
import { formatProjectRole } from "../projectRoles";

const statuses = ["Todo", "In Progress", "Completed"];
const priorities = ["Low", "Medium", "High"];

function RoleBadge({ role }) {
  return <span className={`role-badge role-${(role || "member").toLowerCase()}`}>{formatProjectRole(role)}</span>;
}

export default function ProjectDetails() {
  const { projectId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const { projects, tasks, saveTask, deleteTask, refresh, loading } = useWorkspace();
  const { token } = useAuth();
  const project = projects.find((item) => item.id === projectId);
  const projectTasks = useMemo(() => tasks.filter((task) => task.projectId === projectId), [tasks, projectId]);
  const [tab, setTab] = useState("Overview");
  const [search, setSearch] = useState("");
  const [taskEditor, setTaskEditor] = useState(null);
  const [taskDetails, setTaskDetails] = useState(null);
  const [memberSearch, setMemberSearch] = useState("");
  const [eligibleUsers, setEligibleUsers] = useState([]);
  const [selectedUser, setSelectedUser] = useState("");
  const [workload, setWorkload] = useState(null);
  const [activities, setActivities] = useState([]);
  const [pendingRemove, setPendingRemove] = useState(null);
  const [pendingLead, setPendingLead] = useState(null);
  const [showAddMember, setShowAddMember] = useState(false);
  const [pendingTaskDelete, setPendingTaskDelete] = useState(null);
  const [busy, setBusy] = useState(false);
  const [pageError, setPageError] = useState("");
  const notify = useToast();
  const isOwner = project?.role === "OWNER";
  const canManageTasks = isOwner || project?.role === "TEAM_LEAD";
  const canViewWorkload = ["OWNER", "TEAM_LEAD"].includes(project?.role);
  const completed = projectTasks.filter((task) => task.status === "Completed").length;
  const todo = projectTasks.filter((task) => task.status === "Todo").length;
  const inProgress = projectTasks.filter((task) => task.status === "In Progress").length;
  const overdue = projectTasks.filter((task) => task.dueDate && task.status !== "Completed" && new Date(`${task.dueDate}T23:59:59`) < new Date()).length;
  const progress = projectTasks.length ? Math.round((completed / projectTasks.length) * 100) : 0;
  const filteredTasks = projectTasks.filter((task) => `${task.title} ${task.description}`.toLowerCase().includes(search.toLowerCase()));

  useEffect(() => {
    const requestedTab = searchParams.get("tab");
    if (["Overview", "Tasks", "Team Members", "Reports", "Activity"].includes(requestedTab)) {
      setTab(requestedTab);
    }
  }, [searchParams]);

  useEffect(() => {
    const requestedTaskId = searchParams.get("task");
    if (!requestedTaskId) return;
    const matchingTask = projectTasks.find((task) => String(task.id) === requestedTaskId);
    if (!matchingTask) return;
    setTaskDetails(matchingTask);
    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete("task");
    setSearchParams(nextParams, { replace: true });
  }, [projectTasks, searchParams, setSearchParams]);

  useEffect(() => {
    if (!project || !isOwner || tab !== "Team Members") return;
    let active = true;
    apiRequest(`/api/projects/${project.id}/eligible-users?search=${encodeURIComponent(memberSearch)}&page=1&page_size=30`, { token })
      .then((response) => {
        if (active) {
          setEligibleUsers(response.items);
          setSelectedUser((current) => response.items.some((item) => String(item.id) === current) ? current : String(response.items[0]?.id || ""));
        }
      })
      .catch((error) => {
        if (active) setPageError(error.message);
      });
    return () => { active = false; };
  }, [project, isOwner, tab, memberSearch, token]);

  useEffect(() => {
    if (!project || !["OWNER", "TEAM_LEAD"].includes(project.role) || !["Reports", "Team Members"].includes(tab)) return;
    let active = true;
    setWorkload(null);
    apiRequest(`/api/projects/${project.id}/workload`, { token })
      .then((response) => { if (active) setWorkload(response); })
      .catch((error) => { if (active) setPageError(error.message); });
    return () => { active = false; };
  }, [project, tab, token]);

  useEffect(() => {
    if (!project || tab !== "Activity") return;
    let active = true;
    apiRequest(`/api/projects/${project.id}/activities?page=1&page_size=8`, { token })
      .then((response) => { if (active) setActivities(response.items); })
      .catch((error) => { if (active) setPageError(error.message); });
    return () => { active = false; };
  }, [project, tab, token]);

  const saveProjectTask = async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setPageError("");
    try {
      await saveTask({
        ...(taskEditor?.id ? { id: taskEditor.id } : {}),
        title: String(form.get("title")).trim(),
        description: String(form.get("description")).trim(),
        projectId,
        assignedTo: form.get("assignee") ? Number(form.get("assignee")) : null,
        status: String(form.get("status")),
        priority: String(form.get("priority")),
        dueDate: String(form.get("dueDate")) || "",
        progress: taskEditor?.progress || 0,
      });
      setTaskEditor(null);
      notify(taskEditor?.id ? "Task updated." : "Task created.");
    } catch (error) {
      setPageError(error.message);
    } finally {
      setBusy(false);
    }
  };

  const addMember = async () => {
    const selected = eligibleUsers.find((item) => String(item.id) === selectedUser);
    if (!selected) return;
    setBusy(true);
    setPageError("");
    try {
      await apiRequest(`/api/projects/${project.id}/members`, {
        method: "POST",
        token,
        body: { email: selected.email },
      });
      await refresh();
      notify(`${selected.name} added to the project.`);
      setMemberSearch("");
      setShowAddMember(false);
    } catch (error) {
      setPageError(error.message);
    } finally {
      setBusy(false);
    }
  };

  const changeRole = async (member, role) => {
    setBusy(true);
    setPageError("");
    try {
      await apiRequest(`/api/projects/${project.id}/members/${member.id}/role`, {
        method: "PATCH",
        token,
        body: { role },
      });
      await refresh();
      notify(role === "TEAM_LEAD" ? `${member.name} assigned as Team Lead.` : `${member.name} is now a Team Member.`);
      return true;
    } catch (error) {
      setPageError(error.message);
      return false;
    } finally {
      setBusy(false);
    }
  };

  const confirmTeamLead = async () => {
    if (pendingLead && await changeRole(pendingLead, "TEAM_LEAD")) {
      setPendingLead(null);
    }
  };

  const removeMember = async () => {
    if (!pendingRemove) return;
    setBusy(true);
    setPageError("");
    try {
      await apiRequest(`/api/projects/${project.id}/members/${pendingRemove.id}`, {
        method: "DELETE",
        token,
      });
      await refresh();
      notify(`${pendingRemove.name} removed from the project.`, "info");
      setPendingRemove(null);
    } catch (error) {
      setPageError(error.message);
    } finally {
      setBusy(false);
    }
  };

  const confirmTaskDelete = async () => {
    if (!pendingTaskDelete) return;
    setBusy(true);
    setPageError("");
    try {
      await deleteTask(pendingTaskDelete.id);
      setTaskEditor(null);
      setPendingTaskDelete(null);
      notify("Task deleted.", "info");
    } catch (error) {
      setPageError(error.message);
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <div className="empty-state page-empty" role="status">Loading project…</div>;
  if (!project) return <div className="empty-state page-empty"><div className="empty-icon"><Users size={22} /></div><h3>Project not found</h3><p>This project may have been removed or you no longer have access.</p><Link className="button button-outline" to="/projects"><ArrowLeft size={16} />Back to projects</Link></div>;

  return (
    <>
      <Link to="/projects" className="back-link"><ArrowLeft size={16} />All projects</Link>
      <div className="project-detail-heading">
        <div className="project-detail-title">
          <span className="project-icon project-icon-large" style={{ color: project.color, background: `${project.color}15` }}>{project.icon}</span>
          <div><div className="eyebrow-label">PROJECT · <RoleBadge role={project.role} /></div><h1>{project.name}</h1><p>{project.description}</p></div>
        </div>
        {canManageTasks && <button className="button button-primary" onClick={() => setTaskEditor({})}><Plus size={17} />Add task</button>}
      </div>
      <nav className="project-tabs" aria-label="Project sections">
        {["Overview", "Tasks", "Team Members", "Reports", "Activity"].map((item) => (
          <button key={item} className={tab === item ? "project-tab project-tab-active" : "project-tab"} onClick={() => { setTab(item); setPageError(""); }}>{item}</button>
        ))}
      </nav>
      {pageError && <div className="inline-error" role="alert">{pageError}</div>}

      {tab === "Overview" && (
        <>
          <section className="project-summary-grid">
            <article className="project-summary-card"><span>Progress</span><strong>{progress}%</strong><div className="progress-track"><span style={{ width: `${progress}%`, background: project.color }} /></div></article>
            <article className="project-summary-card"><span>Total tasks</span><strong>{projectTasks.length}</strong><div className="summary-subtle">Across this project</div></article>
            <article className="project-summary-card"><span>To Do</span><strong>{todo}</strong><div className="summary-subtle">Tasks not started</div></article>
            <article className="project-summary-card"><span>In Progress</span><strong>{inProgress}</strong><div className="summary-subtle">Currently active</div></article>
            <article className="project-summary-card"><span>Tasks completed</span><strong>{completed}<small> / {projectTasks.length}</small></strong><div className="summary-subtle"><Check size={14} />{projectTasks.length - completed} tasks remaining</div></article>
            <article className="project-summary-card"><span>Overdue</span><strong>{overdue}</strong><div className="summary-subtle">Unfinished past deadlines</div></article>
            <article className="project-summary-card"><span>Target date</span><strong className="summary-date"><CalendarDays size={18} />{project.dueDate ? new Date(`${project.dueDate}T12:00:00`).toLocaleDateString() : "Not set"}</strong><div className="summary-subtle">Project deadline</div></article>
            <article className="project-summary-card"><span>Team members</span><strong>{project.members.length}<small> people</small></strong><div className="summary-subtle">{project.members.filter((member) => member.role === "TEAM_LEAD").map((member) => member.name).join(", ") || "No Team Lead assigned"}</div></article>
          </section>
          <section className="project-metadata-strip" aria-label="Project metadata">
            <span><strong>Owner</strong>{project.ownerName}</span>
            <span><strong>Key</strong>{project.projectKey || "Not set"}</span>
            <span><strong>Status</strong>{project.status}</span>
            <span><strong>Priority</strong>{project.priority}</span>
            <span><strong>Category</strong>{project.category || "Not set"}</span>
            <span><strong>Start date</strong>{project.startDate}</span>
          </section>
          <TaskList project={project} tasks={projectTasks.slice(0, 5)} canManageTasks={canManageTasks} onEdit={setTaskEditor} onCreate={() => setTaskEditor({})} />
        </>
      )}

      {tab === "Activity" && (
        <>
          <section className="panel activity-feed-panel">
            <div className="panel-heading"><div><h2><ActivityIcon size={18} /> Project activity</h2><p>Changes recorded for this project.</p></div></div>
            {activities.length ? <ol className="activity-feed">{activities.map((item) => <li key={item.id}><span className="activity-feed-dot" /><span>{item.description}<small>{item.actor_name || "Former user"} · {new Date(item.created_at).toLocaleString()}</small></span></li>)}</ol> : <div className="empty-state"><p>No activity recorded yet.</p></div>}
          </section>
        </>
      )}

      {tab === "Tasks" && (
        <section className="panel project-task-panel">
          <div className="panel-heading"><div><h2>Tasks</h2><p>All work in this project.</p></div>{canManageTasks && <button className="button button-outline button-small" onClick={() => setTaskEditor({})}><Plus size={15} />Add task</button>}</div>
          <div className="projects-toolbar task-toolbar">
            <label className="toolbar-search"><Search size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search tasks..." /></label>
          </div>
          <TaskTable tasks={filteredTasks} showProject={false} onEdit={canManageTasks ? setTaskEditor : undefined} />
        </section>
      )}

      {tab === "Team Members" && (
        <section className="panel team-panel">
          <div className="panel-heading"><div><h2>Team members <span className="heading-count">{project.members.length}</span></h2><p>Project roles are scoped to this project.</p></div>{isOwner && <button className="button button-primary button-small" onClick={() => setShowAddMember(true)}><Plus size={15} />Add member</button>}</div>
          {isOwner && (
            <p className="team-management-hint">Add registered users and manage project-specific roles.</p>
          )}
          <div className="team-member-list">
            {project.members.map((member) => {
              const stats = workload?.members.find((item) => item.user_id === member.id);
              const pendingTasks = (stats?.todo_tasks || 0) + (stats?.in_progress_tasks || 0);
              const joinedDate = member.joinedAt
                ? new Date(member.joinedAt).toLocaleDateString()
                : "—";

              return (
                <article className="team-member-row" key={member.id}>
                  <div className="team-member-profile">
                    <span className="avatar avatar-user">{member.initials}</span>
                    <span className="team-member-info">
                      <strong>{member.name}</strong>
                      <small>{member.email}</small>
                    </span>
                  </div>
                  <RoleBadge role={member.role} />
                  <div className="team-member-joined">
                    <span className="team-member-meta-label">Joined</span>
                    <time dateTime={member.joinedAt || undefined}>{joinedDate}</time>
                  </div>
                  {canViewWorkload && (workload ? (
                    <div className="team-member-stats" role="group" aria-label={`Task statistics for ${member.name}`}>
                      <div className="team-member-stat">
                        <strong>{stats?.total_assigned_tasks || 0}</strong>
                        <span>Assigned</span>
                      </div>
                      <div className="team-member-stat">
                        <strong>{stats?.completed_tasks || 0}</strong>
                        <span>Completed</span>
                      </div>
                      <div className="team-member-stat" title="Tasks that are To Do or In Progress">
                        <strong>{pendingTasks}</strong>
                        <span>Pending</span>
                      </div>
                    </div>
                  ) : (
                    <div className="team-member-stats-loading" role="status">Loading task totals…</div>
                  ))}
                  {isOwner && member.role !== "OWNER" && (
                    <div className="team-member-actions">
                      {member.role !== "TEAM_LEAD" && <button className="button button-outline button-small" disabled={busy} onClick={() => setPendingLead(member)}>Assign as Team Lead</button>}
                      {member.role === "TEAM_LEAD" && <button className="button button-outline button-small" disabled={busy} onClick={() => changeRole(member, "MEMBER")}>Remove lead role</button>}
                      <button className="button button-danger button-small" disabled={busy} onClick={() => setPendingRemove(member)}>Remove</button>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        </section>
      )}

      {tab === "Reports" && (
        <section className="panel team-panel">
          <div className="panel-heading"><div><h2>Team workload</h2><p>Live task assignment and progress for this project.</p></div></div>
          {!["OWNER", "TEAM_LEAD"].includes(project.role)
            ? <div className="empty-state"><h3>Workload is private</h3><p>Only the project owner and Team Lead can view team workload.</p></div>
            : workload ? <div className="table-wrap"><table className="task-table workload-table"><thead><tr><th>Member</th><th>Role</th><th>Total</th><th>To Do</th><th>In Progress</th><th>Completed</th><th>Overdue</th><th>Completion</th></tr></thead><tbody>
              {workload.members.map((member) => <tr key={member.user_id}><td><strong>{member.name}</strong><div className="subtle-text">{member.email}</div></td><td><RoleBadge role={member.role} /></td><td>{member.total_assigned_tasks}</td><td>{member.todo_tasks}</td><td>{member.in_progress_tasks}</td><td>{member.completed_tasks}</td><td>{member.overdue_tasks}</td><td><div className="workload-progress"><div className="progress-track"><span style={{ width: `${member.completion_percentage}%` }} /></div><small>{member.completion_percentage}%</small></div></td></tr>)}
            </tbody></table></div> : <div className="empty-state" role="status">Loading workload…</div>}
        </section>
      )}

      <Modal
        open={taskEditor !== null}
        onClose={() => setTaskEditor(null)}
        title={taskEditor?.id ? (canManageTasks ? "Edit task" : "Task discussion") : "Add task"}
        description={taskEditor?.id && !canManageTasks ? `Discussion for ${project.name}.` : `Update work for ${project.name}.`}
      >
        {taskEditor?.id && !canManageTasks ? (
          <div className="modal-form">
            <p>{taskEditor.description || "No task description provided."}</p>
            <p className="task-detail-meta">Status: {taskEditor.status} · Priority: {taskEditor.priority}</p>
            <p className="task-detail-meta">Due {taskEditor.dueDate || "date not set"}</p>
          </div>
        ) : (
          <form className="modal-form" onSubmit={saveProjectTask}>
            <label>Task name<input name="title" autoFocus required defaultValue={taskEditor?.title || ""} placeholder="e.g. Review project brief" /></label>
            <label>Description<textarea name="description" rows="3" defaultValue={taskEditor?.description || ""} /></label>
            <div className="form-two-col"><label>Status<select name="status" defaultValue={taskEditor?.status || "Todo"}>{statuses.map((value) => <option key={value}>{value}</option>)}</select></label><label>Priority<select name="priority" defaultValue={taskEditor?.priority || "Medium"}>{priorities.map((value) => <option key={value}>{value}</option>)}</select></label></div>
            <div className="form-two-col"><label>Assignee<select name="assignee" defaultValue={taskEditor?.assignedTo || ""}><option value="">Unassigned</option>{project.members.map((member) => <option value={member.id} key={member.id}>{member.name} ({formatProjectRole(member.role)})</option>)}</select></label><label>Due date<input name="dueDate" type="date" defaultValue={taskEditor?.dueDate || ""} /></label></div>
            <p className="subtle-text">Only project members can be assigned. {isOwner ? <Link to="?tab=Team%20Members" onClick={() => setTaskEditor(null)}>Manage team members</Link> : "Ask the project owner to add any missing teammates in Team Members."}</p>
            {pageError && <p className="form-error" role="alert">{pageError}</p>}
            <div className="modal-actions">{taskEditor?.id && <button type="button" className="delete-task-link" onClick={() => setPendingTaskDelete(taskEditor)}>Delete task</button>}<button type="button" className="button button-outline" onClick={() => setTaskEditor(null)}>Cancel</button><button type="submit" className="button button-primary" disabled={busy}>{busy ? "Saving…" : taskEditor?.id ? "Save changes" : "Create task"}</button></div>
          </form>
        )}
        {taskEditor?.id && <TaskDiscussion key={taskEditor.id} taskId={taskEditor.id} taskTitle={taskEditor.title} />}
      </Modal>

      <Modal
        open={taskDetails !== null}
        onClose={() => setTaskDetails(null)}
        title={taskDetails?.title || "Task details"}
        description={project?.name || ""}
      >
        {taskDetails && (
          <>
            <div className="modal-form">
              <p>{taskDetails.description || "No task description provided."}</p>
              <p className="task-detail-meta">Status: {taskDetails.status} · Priority: {taskDetails.priority}</p>
              <p className="task-detail-meta">Progress: {taskDetails.progress}%</p>
              <p className="task-detail-meta">Assigned to: {taskDetails.assignee?.name || "Unassigned"}</p>
              <p className="task-detail-meta">Due {taskDetails.dueDate || "date not set"}</p>
              <p className="task-detail-meta">Created by {taskDetails.createdByName}</p>
              <div className="modal-actions">
                <button type="button" className="button button-outline" onClick={() => setTaskDetails(null)}>Close</button>
              </div>
            </div>
            <TaskDiscussion key={taskDetails.id} taskId={taskDetails.id} taskTitle={taskDetails.title} />
          </>
        )}
      </Modal>

      <Modal open={showAddMember} onClose={() => setShowAddMember(false)} title="Add a team member" description={`Choose a registered user to add to ${project.name}.`}>
        <div className="modal-form">
          <label>Search by name or email<input value={memberSearch} onChange={(event) => setMemberSearch(event.target.value)} placeholder="Search registered users" /></label>
          <label>Eligible users<select value={selectedUser} onChange={(event) => setSelectedUser(event.target.value)}>
            {!eligibleUsers.length && <option value="">No eligible users found</option>}
            {eligibleUsers.map((candidate) => <option key={candidate.id} value={candidate.id}>{candidate.name} · {candidate.email}</option>)}
          </select></label>
          {pageError && <p className="form-error" role="alert">{pageError}</p>}
          <div className="modal-actions"><button className="button button-outline" onClick={() => setShowAddMember(false)}>Cancel</button><button className="button button-primary" disabled={busy || !selectedUser} onClick={addMember}>{busy ? "Adding…" : "Add member"}</button></div>
        </div>
      </Modal>

      <Modal open={Boolean(pendingLead)} onClose={() => setPendingLead(null)} title="Assign Team Lead?" description={`Make ${pendingLead?.name} the Team Lead for ${project.name}? Any existing Team Lead will become a Member.`} size="small">
        <div className="modal-actions"><button className="button button-outline" onClick={() => setPendingLead(null)}>Cancel</button><button className="button button-primary" disabled={busy} onClick={confirmTeamLead}>{busy ? "Saving…" : "Confirm assignment"}</button></div>
      </Modal>

      <Modal open={Boolean(pendingTaskDelete)} onClose={() => setPendingTaskDelete(null)} title="Delete task?" description={`Delete “${pendingTaskDelete?.title}” from this project?`} size="small">
        <div className="modal-actions"><button className="button button-outline" onClick={() => setPendingTaskDelete(null)}>Cancel</button><button className="button button-danger" disabled={busy} onClick={confirmTaskDelete}>{busy ? "Deleting…" : "Delete task"}</button></div>
      </Modal>

      <Modal open={Boolean(pendingRemove)} onClose={() => setPendingRemove(null)} title="Remove project member?" description={`Remove ${pendingRemove?.name} from ${project.name}? Their project access will end immediately.`} size="small">
        <div className="modal-actions"><button className="button button-outline" onClick={() => setPendingRemove(null)}>Cancel</button><button className="button button-danger" disabled={busy} onClick={removeMember}>{busy ? "Removing…" : "Remove member"}</button></div>
      </Modal>
    </>
  );
}

function TaskList({ project, tasks, canManageTasks, onEdit, onCreate }) {
  return (
    <section className="panel project-task-panel">
      <div className="panel-heading"><div><h2>Recent tasks</h2><p>Current work in {project.name}.</p></div>{canManageTasks && <button className="button button-outline button-small" onClick={onCreate}><Plus size={15} />Add task</button>}</div>
      <TaskTable tasks={tasks} showProject={false} onEdit={canManageTasks ? onEdit : undefined} />
    </section>
  );
}
