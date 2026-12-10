import type { ReactNode } from "react";
import ThemeToggle from "./ThemeToggle";

export default function AuthCard({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <div className="center">
      <div className="auth-theme"><ThemeToggle /></div>
      <div className="card auth-card">
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
        {children}
      </div>
    </div>
  );
}
