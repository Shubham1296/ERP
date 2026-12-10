import { useState, type FormEvent } from "react";
import { api, ApiError, PASSWORD_RULES, type User } from "../api";
import { useAuth } from "../auth";
import Field from "../components/Field";
import PasswordChecklist from "../components/PasswordChecklist";

export default function ProfilePage() {
  const { user, setUser } = useAuth();
  const [first, setFirst] = useState(user!.first_name);
  const [last, setLast] = useState(user!.last_name);
  const [profileErr, setProfileErr] = useState<Record<string, string>>({});
  const [profileMsg, setProfileMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [pwErr, setPwErr] = useState<Record<string, string>>({});
  const [pwMsg, setPwMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function saveProfile(e: FormEvent) {
    e.preventDefault();
    setProfileErr({}); setProfileMsg(null); setBusy(true);
    try {
      setUser(await api<User>("/auth/me", { method: "PATCH", body: { first_name: first, last_name: last } }));
      setProfileMsg({ ok: true, text: "Profile updated" });
    } catch (err) {
      if (err instanceof ApiError) { setProfileErr(err.fieldErrors); setProfileMsg({ ok: false, text: err.message }); }
    } finally { setBusy(false); }
  }

  async function changePassword(e: FormEvent) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (!current) v.current_password = "Enter your current password";
    if (!PASSWORD_RULES.every(([, t]) => t(next))) v.new_password = "Password does not meet all requirements";
    setPwErr(v); setPwMsg(null);
    if (Object.keys(v).length) return;
    setBusy(true);
    try {
      await api("/auth/change-password", { method: "POST", body: { current_password: current, new_password: next } });
      setCurrent(""); setNext("");
      setPwMsg({ ok: true, text: "Password changed. Other devices were signed out." });
    } catch (err) {
      if (err instanceof ApiError) { setPwErr(err.fieldErrors); setPwMsg({ ok: false, text: err.message }); }
    } finally { setBusy(false); }
  }

  return (
    <>
      <h1>My profile</h1>
      <div className="two-col">
        <form className="card" onSubmit={saveProfile} noValidate>
          <h2>Details</h2>
          {profileMsg && <div className={`alert ${profileMsg.ok ? "success" : "error"}`} role="status">{profileMsg.text}</div>}
          <Field label="First name" value={first} onChange={(e) => setFirst(e.target.value)} error={profileErr.first_name} />
          <Field label="Last name" value={last} onChange={(e) => setLast(e.target.value)} error={profileErr.last_name} />
          <p className="muted">Role, location and team are managed by an administrator.</p>
          <button className="btn primary" disabled={busy}>Save changes</button>
        </form>
        <form className="card" onSubmit={changePassword} noValidate>
          <h2>Change password</h2>
          {pwMsg && <div className={`alert ${pwMsg.ok ? "success" : "error"}`} role="status">{pwMsg.text}</div>}
          <Field label="Current password" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} error={pwErr.current_password} />
          <Field label="New password" type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} error={pwErr.new_password} hint={<PasswordChecklist value={next} />} />
          <button className="btn primary" disabled={busy}>Change password</button>
        </form>
      </div>
    </>
  );
}
