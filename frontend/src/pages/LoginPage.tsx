import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError } from "../api";
import { useAuth } from "../auth";
import AuthCard from "../components/AuthCard";
import Field from "../components/Field";

const DEMO = [
  ["admin@example.com", "Admin"],
  ["manager.us.ar@example.com", "Manager · US · AR"],
  ["manager.in.epa@example.com", "Manager · IN · EPA"],
  ["user.eu.pri@example.com", "User · EU · PRI"],
  ["user.au.ar@example.com", "User · AU · AR"],
];

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const v: typeof errors = {};
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) v.email = "Enter a valid e-mail address";
    if (!password) v.password = "Enter your password";
    setErrors(v);
    setFormError("");
    if (Object.keys(v).length) return;
    setBusy(true);
    try {
      await login(email.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unexpected error");
      setPassword("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard title="Sign in" subtitle="Use your work account to continue.">
      <form onSubmit={submit} noValidate>
        {formError && <div className="alert error" role="alert">{formError}</div>}
        <Field label="E-mail" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} error={errors.email} autoFocus />
        <Field label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} error={errors.password} />
        <button className="btn primary block" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        <p className="center-text"><Link to="/forgot-password">Forgot your password?</Link></p>
      </form>
      <details className="demo">
        <summary>Demo accounts (password <code>Demo@Pass123!</code>)</summary>
        <ul>
          {DEMO.map(([mail, label]) => (
            <li key={mail}><button type="button" className="link" onClick={() => { setEmail(mail); setPassword("Demo@Pass123!"); }}>{label}</button> <span className="muted">{mail}</span></li>
          ))}
        </ul>
      </details>
    </AuthCard>
  );
}
