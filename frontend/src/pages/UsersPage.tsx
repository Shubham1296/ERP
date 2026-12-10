import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, ApiError, can, fmtDate, fullName, PASSWORD_RULES, type Page, type Ref, type Role, type User } from "../api";
import { useAuth } from "../auth";
import Field from "../components/Field";
import Pager from "../components/Pager";
import PasswordChecklist from "../components/PasswordChecklist";

const STATUSES = ["active", "inactive", "suspended"] as const;

export default function UsersPage() {
  const { user: me } = useAuth();
  const canManage = can(me, "users:manage");
  const [data, setData] = useState<Page<User> | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({ search: "", role: "", location: "", team: "", status: "" });
  const [search, setSearch] = useState("");
  const [roles, setRoles] = useState<Role[]>([]);
  const [locations, setLocations] = useState<Ref[]>([]);
  const [teams, setTeams] = useState<Ref[]>([]);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    Promise.all([api<Role[]>("/meta/roles"), api<Ref[]>("/meta/locations"), api<Ref[]>("/meta/teams")])
      .then(([r, l, t]) => { setRoles(r); setLocations(l); setTeams(t); })
      .catch(() => {});
  }, []);

  // Debounce the free-text search so we don't query on every keystroke.
  useEffect(() => {
    const t = setTimeout(() => { setFilters((f) => ({ ...f, search })); setPage(1); }, 300);
    return () => clearTimeout(t);
  }, [search]);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try { setData(await api<Page<User>>("/users", { query: { page, page_size: 15, ...filters } })); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Failed to load users"); }
    finally { setLoading(false); }
  }, [page, filters]);
  useEffect(() => { load(); }, [load]);

  async function act(fn: () => Promise<unknown>) {
    setError("");
    try { await fn(); await load(); } catch (e) { setError(e instanceof ApiError ? e.message : "Action failed"); }
  }
  const setFilter = (k: string, v: string) => { setFilters((f) => ({ ...f, [k]: v })); setPage(1); };

  return (
    <>
      <div className="row between">
        <div>
          <h1>Users</h1>
          <p className="muted">{canManage ? "All users in the organisation." : `Users in ${me!.location.code} · ${me!.team.code} (your location and team).`}</p>
        </div>
        {canManage && <button className="btn primary" onClick={() => setCreating(true)}>+ New user</button>}
      </div>

      <div className="filters">
        <input aria-label="Search users" placeholder="Search name or e-mail…" value={search} onChange={(e) => setSearch(e.target.value)} />
        {canManage && (
          <>
            <select aria-label="Role" value={filters.role} onChange={(e) => setFilter("role", e.target.value)}><option value="">All roles</option>{roles.map((r) => <option key={r.id} value={r.code}>{r.name}</option>)}</select>
            <select aria-label="Location" value={filters.location} onChange={(e) => setFilter("location", e.target.value)}><option value="">All locations</option>{locations.map((r) => <option key={r.id} value={r.code}>{r.code}</option>)}</select>
            <select aria-label="Team" value={filters.team} onChange={(e) => setFilter("team", e.target.value)}><option value="">All teams</option>{teams.map((r) => <option key={r.id} value={r.code}>{r.code}</option>)}</select>
          </>
        )}
        <select aria-label="Status" value={filters.status} onChange={(e) => setFilter("status", e.target.value)}><option value="">Any status</option>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select>
      </div>

      {error && <div className="alert error" role="alert">{error}</div>}
      <div className="card table-wrap" aria-busy={loading}>
        <table>
          <thead><tr><th>Name</th><th>E-mail</th><th>Role</th><th>Location</th><th>Team</th><th>Status</th><th>Last sign-in</th>{canManage && <th>Actions</th>}</tr></thead>
          <tbody>
            {loading && !data && <tr><td colSpan={8}><div className="spinner" /></td></tr>}
            {data?.items.length === 0 && <tr><td colSpan={8} className="muted">No users match your filters.</td></tr>}
            {data?.items.map((u) => (
              <tr key={u.id}>
                <td>{fullName(u)}</td><td>{u.email}</td>
                <td><span className={`badge role-${u.role.code}`}>{u.role.name}</span></td>
                <td>{u.location.code}</td><td>{u.team.code}</td>
                <td>
                  {canManage && u.id !== me!.id ? (
                    <select aria-label={`Status of ${fullName(u)}`} value={u.status} onChange={(e) => act(() => api(`/users/${u.id}`, { method: "PATCH", body: { status: e.target.value } }))}>
                      {STATUSES.map((s) => <option key={s}>{s}</option>)}
                    </select>
                  ) : <span className={`badge status-${u.status}`}>{u.status}</span>}
                  {u.is_locked && <span className="badge status-suspended" title="Too many failed sign-ins"> locked</span>}
                </td>
                <td>{fmtDate(u.last_login_at)}</td>
                {canManage && <td>{u.is_locked && <button className="btn ghost" onClick={() => act(() => api(`/users/${u.id}/unlock`, { method: "POST" }))}>Unlock</button>}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data && <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />}

      {creating && <CreateUser roles={roles} locations={locations} teams={teams} onClose={() => setCreating(false)} onCreated={() => { setCreating(false); load(); }} />}
    </>
  );
}

function CreateUser({ roles, locations, teams, onClose, onCreated }: { roles: Role[]; locations: Ref[]; teams: Ref[]; onClose: () => void; onCreated: () => void }) {
  const [f, setF] = useState({ email: "", first_name: "", last_name: "", password: "", role_id: roles.find((r) => r.code === "user")?.id ?? roles[0]?.id, location_id: locations[0]?.id, team_id: teams[0]?.id });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k: string, v: string | number) => setF((s) => ({ ...s, [k]: v }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email)) v.email = "Enter a valid e-mail address";
    if (!f.first_name.trim()) v.first_name = "Required";
    if (!f.last_name.trim()) v.last_name = "Required";
    if (!PASSWORD_RULES.every(([, t]) => t(f.password))) v.password = "Password does not meet all requirements";
    setErrors(v);
    if (Object.keys(v).length) return;
    setBusy(true); setFormError("");
    try { await api("/users", { method: "POST", body: f }); onCreated(); }
    catch (err) { if (err instanceof ApiError) { setErrors(err.fieldErrors); setFormError(err.message); } }
    finally { setBusy(false); }
  }

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Create user">
      <form className="card modal" onSubmit={submit} noValidate>
        <h2>New user</h2>
        {formError && <div className="alert error" role="alert">{formError}</div>}
        <Field label="E-mail" type="email" value={f.email} onChange={(e) => set("email", e.target.value)} error={errors.email} autoFocus />
        <div className="two-col">
          <Field label="First name" value={f.first_name} onChange={(e) => set("first_name", e.target.value)} error={errors.first_name} />
          <Field label="Last name" value={f.last_name} onChange={(e) => set("last_name", e.target.value)} error={errors.last_name} />
        </div>
        <div className="three-col">
          <div className="field"><label htmlFor="nr">Role</label><select id="nr" value={f.role_id} onChange={(e) => set("role_id", +e.target.value)}>{roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></div>
          <div className="field"><label htmlFor="nl">Location</label><select id="nl" value={f.location_id} onChange={(e) => set("location_id", +e.target.value)}>{locations.map((r) => <option key={r.id} value={r.id}>{r.code}</option>)}</select></div>
          <div className="field"><label htmlFor="nt">Team</label><select id="nt" value={f.team_id} onChange={(e) => set("team_id", +e.target.value)}>{teams.map((r) => <option key={r.id} value={r.id}>{r.code}</option>)}</select></div>
        </div>
        <Field label="Initial password" type="password" autoComplete="new-password" value={f.password} onChange={(e) => set("password", e.target.value)} error={errors.password} hint={<PasswordChecklist value={f.password} />} />
        <div className="row end"><button type="button" className="btn ghost" onClick={onClose}>Cancel</button><button className="btn primary" disabled={busy}>{busy ? "Creating…" : "Create user"}</button></div>
      </form>
    </div>
  );
}
