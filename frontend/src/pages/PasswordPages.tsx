import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, ApiError, PASSWORD_RULES } from "../api";
import AuthCard from "../components/AuthCard";
import Field from "../components/Field";
import PasswordChecklist from "../components/PasswordChecklist";

export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return setError("Enter a valid e-mail address");
    setBusy(true);
    setError("");
    try {
      await api("/auth/forgot-password", { method: "POST", body: { email: email.trim() } });
      setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unexpected error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard title="Reset password" subtitle="We'll e-mail you a link to choose a new password.">
      {done ? (
        <>
          <div className="alert success">If that e-mail is registered, a reset link is on its way. (Local demo: open Mailpit at <a href="http://localhost:8025" target="_blank" rel="noreferrer">localhost:8025</a>.)</div>
          <Link to="/login">Back to sign in</Link>
        </>
      ) : (
        <form onSubmit={submit} noValidate>
          <Field label="E-mail" type="email" value={email} onChange={(e) => setEmail(e.target.value)} error={error} autoFocus />
          <button className="btn primary block" disabled={busy}>{busy ? "Sending…" : "Send reset link"}</button>
          <p className="center-text"><Link to="/login">Back to sign in</Link></p>
        </form>
      )}
    </AuthCard>
  );
}

export function ResetPassword() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const navigate = useNavigate();
  const [pw, setPw] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<{ pw?: string; confirm?: string }>({});
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const v: typeof errors = {};
    if (!PASSWORD_RULES.every(([, t]) => t(pw))) v.pw = "Password does not meet all requirements";
    if (pw !== confirm) v.confirm = "Passwords do not match";
    setErrors(v);
    if (Object.keys(v).length) return;
    setBusy(true);
    setFormError("");
    try {
      await api("/auth/reset-password", { method: "POST", body: { token, new_password: pw } });
      navigate("/login", { replace: true });
    } catch (err) {
      setFormError(err instanceof ApiError ? err.fieldErrors.new_password ?? err.message : "Unexpected error");
    } finally {
      setBusy(false);
    }
  }

  if (!token) return <AuthCard title="Invalid link"><p>This reset link is incomplete.</p><Link to="/forgot-password">Request a new one</Link></AuthCard>;
  return (
    <AuthCard title="Choose a new password">
      <form onSubmit={submit} noValidate>
        {formError && <div className="alert error" role="alert">{formError}</div>}
        <Field label="New password" type="password" autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} error={errors.pw} hint={<PasswordChecklist value={pw} />} autoFocus />
        <Field label="Confirm password" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} error={errors.confirm} />
        <button className="btn primary block" disabled={busy}>{busy ? "Saving…" : "Update password"}</button>
      </form>
    </AuthCard>
  );
}
