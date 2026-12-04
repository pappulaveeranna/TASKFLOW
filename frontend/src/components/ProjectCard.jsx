import { ArrowUpRight, CalendarDays, MoreHorizontal, Users } from "lucide-react";
import { Link } from "react-router-dom";

export default function ProjectCard({ project, onEdit, onDelete }) {
  return (
    <article className="project-card">
      <div className="project-card-top">
        <span className="project-icon" style={{ color: project.color, background: `${project.color}14` }}>{project.icon}</span>
        <div className="project-card-actions">
          {project.role === "OWNER" && <button className="icon-button" aria-label={`Edit ${project.name}`} onClick={() => onEdit(project)}><MoreHorizontal size={18} /></button>}
        </div>
      </div>
      <Link to={`/projects/${project.id}`} className="project-card-title">{project.name}<ArrowUpRight size={16} /></Link>
      <p className="project-card-description">{project.description || "No description yet."}</p>
      <div className="project-progress-label"><span>Progress</span><strong>{project.progress}%</strong></div>
      <div className="progress-track"><span style={{ width: `${project.progress}%`, background: project.color }} /></div>
      <div className="project-card-footer">
        <div className="member-stack" aria-label={`${project.members.length} team members`}>
          {project.members.slice(0, 3).map((member, index) => <span key={member.id} title={`${member.name} (${member.role})`} className={`avatar avatar-xs member-${index}`}>{member.initials}</span>)}
          {project.members.length > 3 && <span className="avatar avatar-xs avatar-more">+{project.members.length - 3}</span>}
          <span className="member-count"><Users size={14} />{project.members.length}</span>
        </div>
        <span className="project-due"><CalendarDays size={14} />{project.dueDate ? new Date(`${project.dueDate}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" }) : "No date"}</span>
      </div>
      {project.role === "OWNER" && <button className="project-delete-link" onClick={() => onDelete(project)}>Delete project</button>}
    </article>
  );
}
