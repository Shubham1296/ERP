import type { ReactNode } from "react";
import AuthField from "./AuthField";
import Logo from "./Logo";
import ThemeToggle from "./ThemeToggle";

export default function AuthCard({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <div className="center">
      <AuthField />
      <div className="auth-theme"><ThemeToggle /></div>
      <div className="card auth-card">
        <div className="auth-brand"><Logo size={26} /><span>ERP Portal</span></div>
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
        {children}
      </div>
    </div>
  );
}
