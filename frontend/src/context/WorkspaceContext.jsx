import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { apiRequest } from "../api";
import { useAuth } from "./AuthContext";

const WorkspaceContext = createContext(null);
const projectColors = ["#5b6df8", "#f49b4b", "#24a88b", "#a16be0"];
const projectIcons = ["✳", "◈", "✦", "◎"];

const statusFromApi = {
  TODO: "Todo",
  IN_PROGRESS: "In Progress",
  COMPLETED: "Completed",
};
const statusToApi = {
  Todo: "TODO",
  "In Progress": "IN_PROGRESS",
  Completed: "COMPLETED",
};
const priorityFromApi = { LOW: "Low", MEDIUM: "Medium", HIGH: "High" };
const priorityToApi = { Low: "LOW", Medium: "MEDIUM", High: "HIGH" };

function mapProject(project, members, progress, index) {
  return {
    id: String(project.id),
    name: project.name,
    description: project.description || "",
    projectKey: project.project_key || "",
    status: project.status,
    ownerId: project.owner_id,
    ownerName: project.owner_name,
    startDate: project.start_date,
    role: members.find((member) => member.user_id === project.current_user_id)?.role,
    color: projectColors[index % projectColors.length],
    icon: projectIcons[index % projectIcons.length],
    dueDate: project.deadline || "",
    priority: priorityFromApi[project.priority],
    category: project.category || "",
    members: members.map((member) => ({
      id: member.user_id,
      name: member.name,
      email: member.email,
      role: member.role,
      joinedAt: member.joined_at,
      initials: getInitials(member.name),
    })),
    progress,
  };
}

function mapTask(task, projectColorsById) {
  const assigneeName = task.assigned_to_name || "Unassigned";
  return {
    id: String(task.id),
    title: task.title,
    description: task.description || "",
    projectId: String(task.project_id),
    projectName: task.project_name,
    projectColor: projectColorsById.get(task.project_id) || "#dce2ff",
    assignedTo: task.assigned_to,
    assignedAt: task.assigned_at,
    createdBy: task.created_by,
    createdByName: task.created_by_name,
    status: statusFromApi[task.status],
    priority: priorityFromApi[task.priority],
    dueDate: task.due_date || "",
    progress: task.progress,
    createdAt: task.created_at,
    updatedAt: task.updated_at,
    assignee: {
      id: task.assigned_to,
      name: assigneeName,
      email: task.assigned_to_email || "",
      initials: getInitials(assigneeName),
      color: "#e8eaff",
    },
  };
}

async function fetchPages(path, token) {
  const first = await apiRequest(`${path}${path.includes("?") ? "&" : "?"}page=1&page_size=100`, { token });
  const items = [...first.items];
  for (let page = 2; items.length < first.total; page += 1) {
    const result = await apiRequest(`${path}${path.includes("?") ? "&" : "?"}page=${page}&page_size=100`, { token });
    items.push(...result.items);
  }
  return items;
}

function getInitials(name = "") {
  return name.trim().split(/\s+/).slice(0, 2).map((part) => part[0] || "").join("").toUpperCase() || "?";
}

export function WorkspaceProvider({ children }) {
  const { token, user, loading: authLoading, authenticated } = useAuth();
  const [projects, setProjects] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [myTasks, setMyTasks] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(Boolean(token));
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    if (authLoading) {
      setLoading(true);
      return;
    }

    if (!token || !authenticated) {
      setProjects([]);
      setTasks([]);
      setMyTasks([]);
      setDashboard(null);
      setError("");
      setLoading(false);
      return;
    }

    setLoading(true);
    setError("");
    try {
      const [apiProjects, apiTasks, apiMyTasks, stats] = await Promise.all([
        fetchPages("/api/projects", token),
        fetchPages("/api/tasks", token),
        fetchPages("/api/tasks/mine", token),
        apiRequest("/api/dashboard/stats", { token }),
      ]);
      const projectProgress = new Map(
        stats.project_progress.map((item) => [item.project_id, item.completion_percentage]),
      );
      const projectMembers = await Promise.all(
        apiProjects.map((project) => apiRequest(`/api/projects/${project.id}/members`, { token })),
      );
      const mappedProjects = apiProjects.map((project, index) => {
        const members = projectMembers[index];
        const projectWithUser = { ...project, current_user_id: user?.id };
        return mapProject(
          projectWithUser,
          members,
          projectProgress.get(project.id) || 0,
          index,
        );
      });
      const colorsById = new Map(
        mappedProjects.map((project) => [Number(project.id), project.color]),
      );
      setProjects(mappedProjects);
      setTasks(apiTasks.map((task) => mapTask(task, colorsById)));
      setMyTasks(apiMyTasks.map((task) => mapTask(task, colorsById)));
      setDashboard(stats);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }, [token, user?.id, authLoading, authenticated]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const value = useMemo(() => ({
    projects,
    tasks,
    myTasks,
    dashboard,
    loading,
    error,
    refresh,
    async saveProject(project) {
      const body = {
        name: project.name,
        description: project.description || null,
        project_key: project.projectKey || null,
        status: project.status || "Active",
        start_date: project.startDate || new Date().toISOString().slice(0, 10),
        deadline: project.dueDate || null,
        priority: priorityToApi[project.priority] || project.priority || "MEDIUM",
        category: project.category || null,
      };
      const saved = await apiRequest(
        project.id ? `/api/projects/${project.id}` : "/api/projects",
        {
          method: project.id ? "PUT" : "POST",
          token,
          body,
        },
      );
      await refresh();
      return saved;
    },
    async deleteProject(projectId) {
      await apiRequest(`/api/projects/${projectId}`, {
        method: "DELETE",
        token,
      });
      await refresh();
    },
    async saveTask(task) {
      const projectId = task.projectId || task.project_id;
      const body = {
        title: task.title,
        description: task.description || null,
        project_id: Number(projectId),
        assigned_to: task.assignedTo ?? task.assigned_to ?? task.assignee?.id ?? null,
        priority: priorityToApi[task.priority] || task.priority || "MEDIUM",
        status: statusToApi[task.status] || task.status || "TODO",
        due_date: task.dueDate || task.due_date || null,
        progress: task.progress ?? 0,
      };
      const saved = await apiRequest(
        task.id ? `/api/tasks/${task.id}` : "/api/tasks",
        {
          method: task.id ? "PUT" : "POST",
          token,
          body: task.id ? Object.fromEntries(Object.entries(body).filter(([key]) => key !== "project_id")) : body,
        },
      );
      await refresh();
      return saved;
    },
    async updateTaskStatus(taskId, status) {
      const saved = await apiRequest(`/api/tasks/${taskId}`, {
        method: "PUT",
        token,
        body: { status: statusToApi[status] || status },
      });
      await refresh();
      return saved;
    },
    async deleteTask(taskId) {
      await apiRequest(`/api/tasks/${taskId}`, {
        method: "DELETE",
        token,
      });
      await refresh();
    },
  }), [projects, tasks, myTasks, dashboard, loading, error, refresh, token]);

  return (
    <WorkspaceContext.Provider value={value}>
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  const context = useContext(WorkspaceContext);
  if (!context) throw new Error("useWorkspace must be used within WorkspaceProvider");
  return context;
}
