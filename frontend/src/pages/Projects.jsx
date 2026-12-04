import { useMemo, useState } from "react";
import { FolderKanban, LayoutGrid, List, Plus, Search, SlidersHorizontal } from "lucide-react";
import { useNavigate } from "react-router-dom";
import Modal from "../components/Modal";
import ProjectCard from "../components/ProjectCard";
import { useWorkspace } from "../context/WorkspaceContext";
import { useToast } from "../context/ToastContext";

export default function Projects() {
  const { projects, saveProject, deleteProject, loading, error: workspaceError } = useWorkspace();
  const notify = useToast();
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("All statuses");
  const [view, setView] = useState("grid");
  const [modalProject, setModalProject] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [formError, setFormError] = useState("");
  const filtered = useMemo(() => projects.filter((project) => (
    `${project.name} ${project.description} ${project.category}`.toLowerCase().includes(search.toLowerCase())
    && (statusFilter === "All statuses" || project.status === statusFilter)
  )), [projects, search, statusFilter]);

  const submitProject = async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const project = {
      ...(modalProject?.id ? { id: modalProject.id } : {}),
      name: String(form.get("name")).trim(),
      description: String(form.get("description")).trim(),
      projectKey: String(form.get("projectKey")).trim(),
      status: String(form.get("status")),
      startDate: String(form.get("startDate")),
      dueDate: String(form.get("dueDate")) || "",
      priority: String(form.get("priority")),
      category: String(form.get("category")).trim(),
    };
    if (!project.name) return setFormError("Enter a project name.");
    if (!project.startDate) return setFormError("Choose a project start date.");
    if (!project.dueDate) return setFormError("Choose a target date.");
    if (project.dueDate < project.startDate) return setFormError("Target date cannot be before the start date.");
    setFormError("");
    try {
      const saved = await saveProject(project);
      setModalProject(null);
      if (modalProject?.id) {
        notify("Project updated.");
      } else {
        notify("Project created.");
        navigate(`/projects/${saved.id}`);
      }
    } catch (requestError) {
      setFormError(requestError.message);
    }
  };
  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await deleteProject(deleteTarget.id);
      setDeleteTarget(null);
      notify("Project and its tasks deleted.", "info");
    } catch (requestError) {
      setFormError(requestError.message);
    }
  };

  return (
    <>
      <div className="page-header">
        <div><div className="eyebrow-label">YOUR WORKSPACE</div><h1>Projects <span className="heading-count">{projects.length}</span></h1><p>Keep all your team’s work organized in one place.</p></div>
        <button className="button button-primary" onClick={() => { setFormError(""); setModalProject({}); }}><Plus size={17} />Create project</button>
      </div>
      <section className="projects-toolbar">
        <label className="toolbar-search"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search projects..." aria-label="Search projects" /></label>
        <div className="toolbar-right"><label className="filter-select-label"><SlidersHorizontal size={16} /><select className="filter-select" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} aria-label="Filter by project status"><option>All statuses</option><option>Active</option><option>Completed</option><option>On Hold</option></select></label><div className="view-switch"><button aria-label="Grid view" className={view === "grid" ? "view-active" : ""} onClick={() => setView("grid")}><LayoutGrid size={17} /></button><button aria-label="List view" className={view === "list" ? "view-active" : ""} onClick={() => setView("list")}><List size={17} /></button></div></div>
      </section>
      {(workspaceError || formError) && <div className="inline-error" role="alert">{formError || workspaceError}</div>}
      {loading ? <div className="empty-state" role="status">Loading projects…</div> : filtered.length ? <section className={`projects-grid ${view === "list" ? "projects-list-view" : ""}`} aria-label="Projects">
        {filtered.map((project) => <ProjectCard key={project.id} project={project} onEdit={setModalProject} onDelete={setDeleteTarget} />)}
      </section> : <div className="empty-state page-empty"><div className="empty-icon"><FolderKanban size={22} /></div><h3>{search ? "No matching projects" : "No projects yet"}</h3><p>{search ? "Try a different search term." : "Create your first project and give your team's ideas a home."}</p>{!search && <button className="button button-primary" onClick={() => setModalProject({})}><Plus size={16} />Create a project</button>}</div>}

      <Modal open={modalProject !== null} onClose={() => setModalProject(null)} title={modalProject?.id ? "Edit project" : "Create a project"} description="A clear name helps everyone know what they’re working toward.">
        <form className="modal-form" onSubmit={submitProject}>
          <label>Project name<input autoFocus name="name" required defaultValue={modalProject?.name || ""} placeholder="e.g. Website redesign" /></label>
          <label>Description<textarea name="description" rows="3" defaultValue={modalProject?.description || ""} placeholder="What is this project about?" /></label>
          <label>Project key (optional)<input name="projectKey" maxLength="20" defaultValue={modalProject?.projectKey || ""} placeholder="e.g. WEB-REDESIGN" /></label>
          <div className="form-two-col">
            <label>Status<select name="status" defaultValue={modalProject?.status || "Active"}><option>Active</option><option>Completed</option><option>On Hold</option></select></label>
            <label>Priority<select name="priority" defaultValue={modalProject?.priority || "Medium"}><option>Low</option><option>Medium</option><option>High</option></select></label>
          </div>
          <div className="form-two-col">
            <label>Start date<input name="startDate" type="date" required defaultValue={modalProject?.startDate || new Date().toISOString().slice(0, 10)} /></label>
            <label>Target date<input name="dueDate" type="date" required defaultValue={modalProject?.dueDate || ""} /></label>
          </div>
          <label>Category (optional)<input name="category" maxLength="100" defaultValue={modalProject?.category || ""} placeholder="e.g. Product, Marketing" /></label>
          {formError && <p className="form-error" role="alert">{formError}</p>}
          <div className="modal-actions"><button type="button" className="button button-outline" onClick={() => setModalProject(null)}>Cancel</button><button type="submit" className="button button-primary">{modalProject?.id ? "Save changes" : "Create project"}</button></div>
        </form>
      </Modal>
      <Modal open={Boolean(deleteTarget)} onClose={() => setDeleteTarget(null)} title="Delete this project?" description={`“${deleteTarget?.name}” and its tasks will be deleted from the project.`} size="small">
        <div className="modal-actions"><button className="button button-outline" onClick={() => setDeleteTarget(null)}>Cancel</button><button className="button button-danger" onClick={confirmDelete}>Delete project</button></div>
      </Modal>
    </>
  );
}
