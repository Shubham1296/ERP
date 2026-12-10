import { fmtDate, fullName } from "../api";
import { useAuth } from "../auth";

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (<div className="item"><dt>{label}</dt><dd>{children}</dd></div>);
}

/** One dashboard for every role: it shows the signed-in user's details. */
export default function Dashboard() {
  const { user } = useAuth();
  if (!user) return null;
  return (
    <>
      <h1>Welcome, {user.first_name}</h1>
      <p className="muted">{user.role.description} · {user.location.name} · {user.team.name}</p>
      <section className="card">
        <h2>Your details</h2>
        <dl className="grid">
          <Item label="Full name">{fullName(user)}</Item>
          <Item label="E-mail"><span className="mono">{user.email}</span></Item>
          <Item label="Role"><span className={`badge role-${user.role.code}`}>{user.role.name}</span></Item>
          <Item label="Location">{user.location.name} ({user.location.code})</Item>
          <Item label="Team">{user.team.name} ({user.team.code})</Item>
          <Item label="Account status"><span className={`badge status-${user.status}`}>{user.status}</span></Item>
          <Item label="User ID"><span className="mono">{user.id}</span></Item>
          <Item label="Last sign-in"><span className="mono">{fmtDate(user.last_login_at)}</span></Item>
          <Item label="Password changed"><span className="mono">{fmtDate(user.password_changed_at)}</span></Item>
          <Item label="Member since"><span className="mono">{fmtDate(user.created_at)}</span></Item>
        </dl>
      </section>
      <section className="card">
        <h2>Your permissions</h2>
        <p className="muted">Inherited through the role hierarchy.</p>
        <ul className="chips">{user.permissions.map((p) => <li key={p}><code>{p}</code></li>)}</ul>
      </section>
    </>
  );
}
