import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./components/AppLayout";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import { WorkspaceProvider } from "./context/WorkspaceContext";

const Dashboard = lazy(() => import("./pages/Dashboard"));
const Projects = lazy(() => import("./pages/Projects"));
const ProjectDetails = lazy(() => import("./pages/ProjectDetails"));
const Tasks = lazy(() => import("./pages/Tasks"));
const Profile = lazy(() => import("./pages/Profile"));
const AuthPages = lazy(() => import("./pages/AuthPages"));

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <WorkspaceProvider>
          <ApplicationRoutes />
        </WorkspaceProvider>
      </ToastProvider>
    </AuthProvider>
  );
}

function ApplicationRoutes() {
  const { authenticated, loading, signOut } = useAuth();
  if (loading) return <RouteLoading />;
  return (
    <Routes>
      <Route path="/login" element={authenticated ? <Navigate to="/dashboard" replace /> : <Suspense fallback={<RouteLoading />}><AuthPages mode="login" /></Suspense>} />
      <Route path="/register" element={authenticated ? <Navigate to="/dashboard" replace /> : <Suspense fallback={<RouteLoading />}><AuthPages mode="register" /></Suspense>} />
      <Route element={authenticated ? <AppLayout onSignOut={signOut} /> : <Navigate to="/login" replace />}>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<Suspense fallback={<RouteLoading />}><Dashboard /></Suspense>} />
        <Route path="/projects" element={<Suspense fallback={<RouteLoading />}><Projects /></Suspense>} />
        <Route path="/projects/:projectId" element={<Suspense fallback={<RouteLoading />}><ProjectDetails /></Suspense>} />
        <Route path="/tasks" element={<Suspense fallback={<RouteLoading />}><Tasks /></Suspense>} />
        <Route path="/profile" element={<Suspense fallback={<RouteLoading />}><Profile /></Suspense>} />
      </Route>
      <Route path="*" element={<Navigate to={authenticated ? "/dashboard" : "/login"} replace />} />
    </Routes>
  );
}

function RouteLoading() {
  return <div className="route-loading" role="status" aria-label="Loading page"><span className="skeleton skeleton-stat" /><span className="skeleton skeleton-chart" /></div>;
}
