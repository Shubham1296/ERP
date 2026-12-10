import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { can } from "./api";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import AuditPage from "./pages/AuditPage";
import Dashboard from "./pages/Dashboard";
import { ForgotPassword, ResetPassword } from "./pages/PasswordPages";
import LoginPage from "./pages/LoginPage";
import ProfilePage from "./pages/ProfilePage";
import UsersPage from "./pages/UsersPage";

/** Gate: must be signed in (and optionally hold a permission), otherwise redirect. */
function Protected({ perm }: { perm?: string }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="center"><div className="spinner" aria-label="Loading" /></div>;
  if (!user) return <Navigate to="/login" replace />;
  if (perm && !can(user, perm)) return <Navigate to="/" replace />;
  return <Outlet />;
}

export default function App() {
  const { user, loading } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={!loading && user ? <Navigate to="/" replace /> : <LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route element={<Protected />}>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="profile" element={<ProfilePage />} />
          <Route element={<Protected perm="users:read_team" />}>
            <Route path="users" element={<UsersPage />} />
          </Route>
          <Route element={<Protected perm="audit:read" />}>
            <Route path="audit" element={<AuditPage />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
