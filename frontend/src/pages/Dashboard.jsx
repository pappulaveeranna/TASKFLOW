import { useEffect, useMemo, useState } from "react";
import {
  ArrowRight, ArrowUpRight, CheckCircle2, CircleDashed, Plus, Target, TrendingUp,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { apiRequest } from "../api";
import { useWorkspace } from "../context/WorkspaceContext";
import { useToast } from "../context/ToastContext";
import { useAuth } from "../context/AuthContext";
import TaskTable from "../components/TaskTable";
import Modal from "../components/Modal";
import { formatProjectRole } from "../projectRoles";

export default function Dashboard() {
  const { projects, tasks, saveTask, dashboard, refresh, loading: workspaceLoading, error: workspaceError } = useWorkspace();
  const { user, token } = useAuth();
  const notify = useToast();
  const [taskOpen, setTaskOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [eligibleUsers, setEligibleUsers] = useState([]);
  const [selectedEligibleUser, setSelectedEligibleUser] = useState("");
  const [eligibleUsersLoading, setEligibleUsersLoading] = useState(false);
  const [addingMember, setAddingMember] = useState(false);
  const [memberError, setMemberError] = useState("");
  const [recentlyAddedMember, setRecentlyAddedMember] = useState(null);
  const manageableProjects = projects.filter((project) => ["OWNER", "TEAM_LEAD"].includes(project.role));
  const [newTask, setNewTask] = useState({ title: "", description: "", projectId: manageableProjects[0]?.id || "", assignedTo: "", priority: "Medium", dueDate: "" });
  useEffect(() => {
    if (!newTask.projectId && manageableProjects.length) {
      setNewTask((current) => ({ ...current, projectId: manageableProjects[0].id }));
    }
  }, [manageableProjects, newTask.projectId]);
  const selectedProject = manageableProjects.find((project) => project.id === newTask.projectId);
  const taskAssignees = selectedProject?.members || [];
  const showRecentlyAddedMember = recentlyAddedMember
    && !taskAssignees.some((member) => String(member.id) === String(recentlyAddedMember.id));
  const availableTaskAssignees = showRecentlyAddedMember
    ? [...taskAssignees, recentlyAddedMember]
    : taskAssignees;
  const firstName = user?.name?.trim().split(/\s+/)[0] || "there";
  const visibleTasks = useMemo(() => tasks.slice(0, 5), [tasks]);
  const completeCount = dashboard?.completed_tasks || 0;
  const progress = dashboard?.completion_percentage || 0;
  const pieData = [
    { name: "Completed", value: dashboard?.tasks_by_status?.COMPLETED || 0, color: "#4ec7a1" },
    { name: "In progress", value: dashboard?.tasks_by_status?.IN_PROGRESS || 0, color: "#7080f5" },
    { name: "To do", value: dashboard?.tasks_by_status?.TODO || 0, color: "#e9edf4" },
  ];
  const today = new Date();
  const overdueTasks = dashboard?.overdue_tasks || 0;
  useEffect(() => {
    if (!taskOpen || selectedProject?.role !== "OWNER") {
      setEligibleUsers([]);
      setSelectedEligibleUser("");
      setEligibleUsersLoading(false);
      setMemberError("");
      return;
    }

    let active = true;
    setEligibleUsersLoading(true);
    setMemberError("");
    apiRequest(`/api/projects/${selectedProject.id}/eligible-users?page=1&page_size=30`, { token })
      .then((response) => {
        if (!active) return;
        setEligibleUsers(response.items);
        setSelectedEligibleUser(String(response.items[0]?.id || ""));
      })
      .catch((error) => {
        if (active) setMemberError(error.message);
      })
      .finally(() => {
        if (active) setEligibleUsersLoading(false);
      });

    return () => { active = false; };
  }, [taskOpen, selectedProject?.id, selectedProject?.role, token]);

  const addEligibleMember = async () => {
    const candidate = eligibleUsers.find((item) => String(item.id) === selectedEligibleUser);
    if (!candidate || selectedProject?.role !== "OWNER") return;

    setAddingMember(true);
    setMemberError("");
    try {
      await apiRequest(`/api/projects/${selectedProject.id}/members`, {
        method: "POST",
        token,
        body: { email: candidate.email },
      });
      await refresh();
      setRecentlyAddedMember({ ...candidate, role: "MEMBER" });
      setNewTask((current) => ({ ...current, assignedTo: String(candidate.id) }));
      setEligibleUsers((current) => current.filter((item) => String(item.id) !== String(candidate.id)));
      setSelectedEligibleUser("");
      notify(`${candidate.name} added to the project and selected as assignee.`);
    } catch (error) {
      setMemberError(error.message);
    } finally {
      setAddingMember(false);
    }
  };

  const submitTask = (event) => {
    event.preventDefault();
    if (!newTask.title.trim()) return;
    const project = projects.find((item) => item.id === newTask.projectId);
    saveTask({
      ...newTask,
      title: newTask.title.trim(),
      assignedTo: newTask.assignedTo ? Number(newTask.assignedTo) : null,
      projectName: project?.name || "New project",
      status: "Todo",
    })
      .then(() => {
        setTaskOpen(false);
        setNewTask({ title: "", description: "", projectId: manageableProjects[0]?.id || "", assignedTo: "", priority: "Medium", dueDate: "" });
        notify("Task created successfully.");
      })
      .catch((error) => notify(error.message, "error"));
  };

  return (
    <>
      <div className="page-header dashboard-header">
        <div><div className="greeting-label">{today.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric" }).toUpperCase()} <span className="greeting-sun">✳</span></div><h1>Good morning, {firstName} <span>✦</span></h1><p>Here’s what’s happening with your team today.</p></div>
        {manageableProjects.length > 0 && <button className="button button-primary" onClick={() => setTaskOpen(true)}><Plus size={17} />New task</button>}
      </div>
      {(loading || workspaceLoading) ? <DashboardSkeleton /> : (
        <>
          {workspaceError && <div className="inline-error" role="alert">{workspaceError}</div>}
          <section className="stats-grid">
            <StatCard label="Total projects" value={dashboard?.total_accessible_projects || 0} note={`${dashboard?.owned_projects || 0} owned · ${dashboard?.member_projects || 0} joined`} icon={Target} tone="violet" />
            <StatCard label="My assigned tasks" value={dashboard?.my_assigned_tasks || 0} note="Across accessible projects" icon={CircleDashed} tone="blue" />
            <StatCard label="Completed" value={completeCount} note={`${progress}% completion rate`} positive icon={CheckCircle2} tone="green" />
            <StatCard label="Overdue" value={overdueTasks} note="Unfinished past deadlines" icon={CircleDashed} tone="orange" />
          </section>
          <section className="dashboard-chart-grid">
            <article className="panel activity-panel">
              <div className="panel-heading"><div><h2>Project progress</h2><p>Live completion across your accessible projects</p></div></div>
              <div className="dashboard-progress-list">
                {(dashboard?.project_progress || []).map((item) => {
                  const project = projects.find((candidate) => Number(candidate.id) === item.project_id);
                  return <div className="dashboard-progress-row" key={item.project_id}><span>{item.name}</span><div className="progress-track"><span style={{ width: `${item.completion_percentage}%`, background: project?.color || "#5268f5" }} /></div><strong>{item.completion_percentage}%</strong></div>;
                })}
                {!dashboard?.project_progress?.length && <div className="empty-state"><p>No project progress to show yet.</p></div>}
              </div>
            </article>
            <article className="panel completion-panel">
              <div className="panel-heading"><div><h2>Task completion</h2><p>Current status breakdown</p></div></div>
              <div className="donut-wrap">
                <ResponsiveContainer width="100%" height={185}><PieChart><Pie data={pieData} cx="50%" cy="50%" innerRadius={61} outerRadius={78} paddingAngle={4} dataKey="value" stroke="none">{pieData.map((item) => <Cell key={item.name} fill={item.color} />)}</Pie><Tooltip /></PieChart></ResponsiveContainer>
                <div className="donut-center"><strong>{dashboard?.total_accessible_tasks || 0}</strong><span>total tasks</span></div>
              </div>
              <div className="donut-legend">{pieData.map((item) => <div key={item.name}><span><i style={{ background: item.color }} />{item.name}</span><strong>{item.value}</strong></div>)}</div>
            </article>
          </section>
          <section className="dashboard-lower-grid">
            <article className="panel tasks-panel">
              <div className="panel-heading"><div><h2>Recent tasks</h2><p>Keep an eye on what’s moving</p></div><Link className="text-link" to="/tasks">View all <ArrowRight size={15} /></Link></div>
              <TaskTable tasks={visibleTasks} showProject={false} compact onEdit={() => notify("Open My tasks to update task details.", "info")} />
              <Link to="/tasks" className="panel-footer-link">See all tasks <ArrowRight size={15} /></Link>
            </article>
            <article className="panel projects-panel">
              <div className="panel-heading"><div><h2>Projects</h2><p>Progress across your workspace</p></div><Link className="text-link" to="/projects">All projects <ArrowRight size={15} /></Link></div>
              <div className="mini-project-list">
                {projects.slice(0, 4).map((project) => <Link className="mini-project" to={`/projects/${project.id}`} key={project.id}><span className="mini-project-icon" style={{ color: project.color, background: `${project.color}15` }}>{project.icon}</span><span className="mini-project-info"><strong>{project.name}</strong><span className="mini-progress"><i><b style={{ width: `${project.progress}%`, background: project.color }} /></i><small>{project.progress}%</small></span></span><ArrowUpRight size={15} className="mini-project-arrow" /></Link>)}
              </div>
            </article>
          </section>
          <div className="dashboard-footnote"><span><TrendingUp size={15} />Project and task figures are loaded from your backend workspace.</span><button onClick={async () => { setLoading(true); await refresh(); setLoading(false); }} className="refresh-link">Refresh data</button></div>
        </>
      )}
      <Modal open={taskOpen} onClose={() => setTaskOpen(false)} title="Create a task" description="Assign the task to a member of the selected project. Owners can add registered teammates here or from Team Members.">
        <form className="modal-form" onSubmit={submitTask}>
          <label>Task name<input autoFocus required value={newTask.title} onChange={(event) => setNewTask({ ...newTask, title: event.target.value })} placeholder="e.g. Review project brief" /></label>
          <div className="form-two-col">
            <label>Project<select value={newTask.projectId} onChange={(event) => {
              setNewTask({ ...newTask, projectId: event.target.value, assignedTo: "" });
              setRecentlyAddedMember(null);
            }}>{manageableProjects.map((project) => <option value={project.id} key={project.id}>{project.name}</option>)}</select></label>
            <label>Priority<select value={newTask.priority} onChange={(event) => setNewTask({ ...newTask, priority: event.target.value })}><option>Low</option><option>Medium</option><option>High</option></select></label>
          </div>
          <label>Assignee<select value={newTask.assignedTo} onChange={(event) => setNewTask({ ...newTask, assignedTo: event.target.value })}>
            <option value="">Unassigned</option>
            {availableTaskAssignees.map((member) => <option value={member.id} key={member.id}>{member.name} ({formatProjectRole(member.role)})</option>)}
          </select></label>
          <label>Task description<textarea value={newTask.description} onChange={(event) => setNewTask({ ...newTask, description: event.target.value })} maxLength={5000} rows="3" placeholder="Add instructions or context for the assignee" /></label>
          {selectedProject && <p className="subtle-text">Only this project's members can be assigned. <Link to={`/projects/${selectedProject.id}?tab=Team%20Members`}>Manage team members</Link></p>}
          {selectedProject?.role === "OWNER" && (
            <div className="task-add-member">
              <label>Add a registered teammate
                <select
                  value={selectedEligibleUser}
                  onChange={(event) => setSelectedEligibleUser(event.target.value)}
                  disabled={eligibleUsersLoading || eligibleUsers.length === 0}
                >
                  {eligibleUsersLoading && <option value="">Loading registered users…</option>}
                  {!eligibleUsersLoading && eligibleUsers.length === 0 && <option value="">No other registered users available</option>}
                  {eligibleUsers.map((candidate) => <option key={candidate.id} value={candidate.id}>{candidate.name} · {candidate.email}</option>)}
                </select>
              </label>
              <button type="button" className="button button-outline button-small" onClick={addEligibleMember} disabled={addingMember || eligibleUsersLoading || !selectedEligibleUser}>
                {addingMember ? "Adding…" : "Add member"}
              </button>
              {memberError && <p className="form-error" role="alert">{memberError}</p>}
            </div>
          )}
          <label>Due date<input type="date" value={newTask.dueDate} onChange={(event) => setNewTask({ ...newTask, dueDate: event.target.value })} /></label>
          <div className="modal-actions"><button type="button" className="button button-outline" onClick={() => setTaskOpen(false)}>Cancel</button><button type="submit" className="button button-primary">Create task</button></div>
        </form>
      </Modal>
    </>
  );
}

function StatCard({ label, value, note, positive, icon: Icon, tone }) {
  return <article className="stat-card"><div className="stat-top"><span>{label}</span><span className={`stat-icon stat-${tone}`}><Icon size={18} /></span></div><div className="stat-value">{value}</div><div className="stat-note">{positive ? <ArrowUpRight size={14} className="note-positive" /> : <span className="note-dot" />}{note}</div></article>;
}

function DashboardSkeleton() {
  return <div className="skeleton-layout" aria-label="Loading dashboard"><div className="stats-grid">{[1, 2, 3, 4].map((item) => <div className="skeleton skeleton-stat" key={item} />)}</div><div className="skeleton skeleton-chart" /><div className="skeleton skeleton-chart" /></div>;
}
