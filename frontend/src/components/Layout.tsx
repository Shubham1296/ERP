import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { can, fullName } from "../api";
import { useAuth } from "../auth";
import Logo from "./Logo";
import ThemeToggle from "./ThemeToggle";

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  if (!user) return null;
  // Navigation is derived from permissions, so new roles need no frontend change.
  const links = [
    { to: "/", label: "Dashboard", show: true, end: true },
    { to: "/users", label: "Users", show: can(user, "users:read_team") },
    { to: "/audit", label: "Audit log", show: can(user, "audit:read") },
    { to: "/profile", label: "My profile", show: true },
  ].filter((l) => l.show);

  return (
    <div className="shell">
      <header className="topbar">
        <strong className="brand"><Logo />ERP Portal</strong>
        <nav aria-label="Main">
          {links.map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end}>{l.label}</NavLink>
          ))}
        </nav>
        <div className="who">
          <span>{fullName(user)} <span className={`badge role-${user.role.code}`}>{user.role.name}</span></span>
          <ThemeToggle />
          <button className="btn ghost" onClick={async () => { await logout(); navigate("/login"); }}>Sign out</button>
        </div>
      </header>
      <main className="content"><Outlet /></main>
    </div>
  );
}
