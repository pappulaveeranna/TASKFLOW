import { useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  ChevronDown, ChevronRight, CircleHelp, Command, FolderKanban, LayoutDashboard,
  LogOut, Menu, Plus, Search, Settings2, UserRound, X, CheckSquare,
} from "lucide-react";
import NotificationBell from "./NotificationBell";
import Modal from "./Modal";
import { useToast } from "../context/ToastContext";
import { useWorkspace } from "../context/WorkspaceContext";
import { useAuth } from "../context/AuthContext";

const navItems = [
  { label: "Overview", to: "/dashboard", icon: LayoutDashboard },
  { label: "Projects", to: "/projects", icon: FolderKanban },
  { label: "My tasks", to: "/tasks", icon: CheckSquare },
];

export default function AppLayout({ onSignOut }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const notify = useToast();
  const { projects, myTasks } = useWorkspace();
  const { user } = useAuth();
  const initials = getInitials(user?.name);
  const title = location.pathname.startsWith("/projects/")
    ? "Project details"
    : navItems.find((item) => item.to === location.pathname)?.label || "My profile";

  const signOut = () => {
    onSignOut();
    navigate("/login");
  };

  const openHelp = () => {
    setMobileOpen(false);
    setHelpOpen(true);
  };

  const openSettings = () => {
    setMobileOpen(false);
    navigate("/profile");
  };

  const sidebar = (
    <>
      <Link to="/dashboard" className="brand-lockup" onClick={() => setMobileOpen(false)}>
        <span className="brand-mark"><Command size={19} strokeWidth={2.8} /></span>
        <span>taskflow<span className="brand-period">.</span></span>
      </Link>
      <div className="workspace-switcher">
        <span className="workspace-mark">{initials[0]}</span>
        <span className="workspace-label"><strong>{user?.name ? `${user.name.split(" ")[0]}'s workspace` : "My workspace"}</strong><small>TaskFlow workspace</small></span>
        <ChevronDown size={16} className="workspace-chevron" />
      </div>
      <div className="sidebar-label">WORKSPACE</div>
      <nav className="side-nav" aria-label="Main navigation">
        {navItems.map(({ label, to, icon: Icon }) => (
          <NavLink key={to} to={to} className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`} onClick={() => setMobileOpen(false)}>
            <Icon size={18} strokeWidth={1.8} /><span>{label}</span>
            {label === "My tasks" && <span className="nav-count">{myTasks.length}</span>}
          </NavLink>
        ))}
      </nav>
      <div className="sidebar-section-heading"><span>YOUR PROJECTS</span><button className="icon-button sidebar-add" aria-label="Create project" onClick={() => notify("Use the Projects page to create a project.", "info")}><Plus size={16} /></button></div>
      <nav className="side-nav project-nav" aria-label="Your projects">
        {projects.slice(0, 5).map((project) => <Link to={`/projects/${project.id}`} className="project-nav-link" key={project.id} onClick={() => setMobileOpen(false)}><i className="project-dot" style={{ background: project.color }} />{project.name}</Link>)}
      </nav>
      <div className="sidebar-bottom">
        <button className="sidebar-help" onClick={openHelp}><CircleHelp size={17} />Help & support</button>
        <button className="sidebar-help" onClick={openSettings}><Settings2 size={17} />Settings</button>
        <div className="sidebar-user">
          <span className="avatar avatar-user">{user?.profile_photo ? <img src={user.profile_photo} alt="" /> : initials}</span>
          <span className="user-meta"><strong>{user?.name}</strong><small>{user?.email}</small></span>
          <button className="icon-button user-menu-trigger" aria-label="Profile menu" onClick={() => setProfileOpen((open) => !open)}><MoreMenuIcon /></button>
          {profileOpen && <div className="profile-popover"><Link to="/profile" onClick={() => setProfileOpen(false)}><UserRound size={16} />My profile</Link><button onClick={signOut}><LogOut size={16} />Sign out</button></div>}
        </div>
      </div>
    </>
  );

  return (
    <div className="app-shell">
      <aside className="sidebar">{sidebar}</aside>
      {mobileOpen && <div className="mobile-overlay" onClick={() => setMobileOpen(false)}><aside className="sidebar mobile-sidebar" onClick={(event) => event.stopPropagation()}><button className="mobile-close icon-button" onClick={() => setMobileOpen(false)} aria-label="Close navigation"><X size={20} /></button>{sidebar}</aside></div>}
      <div className="main-column">
        <header className="topbar">
          <div className="topbar-left"><button className="mobile-menu icon-button" aria-label="Open navigation" onClick={() => setMobileOpen(true)}><Menu size={21} /></button><span className="breadcrumb-muted">Workspace</span><span className="breadcrumb-divider">/</span><strong>{title}</strong></div>
          <div className="topbar-right">
            <label className="global-search"><Search size={16} /><input placeholder="Search anything..." aria-label="Search anything" onKeyDown={(event) => event.key === "Enter" && navigate(`/tasks?search=${encodeURIComponent(event.currentTarget.value)}`)} /><kbd>⌘ K</kbd></label>
            <NotificationBell />
            <button className="topbar-avatar" aria-label="Open profile" onClick={() => navigate("/profile")}>{user?.profile_photo ? <img src={user.profile_photo} alt="" /> : initials}</button>
          </div>
        </header>
        <main className="page-content"><Outlet /></main>
      </div>
      <Modal
        open={helpOpen}
        onClose={() => setHelpOpen(false)}
        title="Help & support"
        description="Quick guidance for using TaskFlow."
      >
        <div className="help-topics">
          <section className="help-topic">
            <h3>Projects and team members</h3>
            <p>Create projects, invite registered teammates, and manage project access.</p>
            <Link to="/projects" onClick={() => setHelpOpen(false)}>Go to projects <ChevronRight size={14} /></Link>
          </section>
          <section className="help-topic">
            <h3>Tasks and assignments</h3>
            <p>Review your assigned work, update progress, and open task discussions.</p>
            <Link to="/tasks" onClick={() => setHelpOpen(false)}>Go to my tasks <ChevronRight size={14} /></Link>
          </section>
          <section className="help-topic">
            <h3>Account and security</h3>
            <p>Update your profile, choose notification preferences, or change your password.</p>
            <Link to="/profile" onClick={() => setHelpOpen(false)}>Open profile settings <ChevronRight size={14} /></Link>
          </section>
        </div>
      </Modal>
    </div>
  );
}

function getInitials(name = "") {
  const initials = name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("");
  return initials.toUpperCase() || "U";
}

function MoreMenuIcon() {
  return <ChevronDown size={16} />;
}
