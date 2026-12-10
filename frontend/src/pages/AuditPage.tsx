import { useCallback, useEffect, useState } from "react";
import { api, ApiError, fmtDate, type AuditLog, type Page } from "../api";
import Pager from "../components/Pager";

export default function AuditPage() {
  const [data, setData] = useState<Page<AuditLog> | null>(null);
  const [page, setPage] = useState(1);
  const [success, setSuccess] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try { setData(await api<Page<AuditLog>>("/audit-logs", { query: { page, page_size: 25, success: success || undefined } })); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Failed to load audit log"); }
    finally { setLoading(false); }
  }, [page, success]);
  useEffect(() => { load(); }, [load]);

  return (
    <>
      <div className="row between">
        <div><h1>Audit log</h1><p className="muted">Every authentication attempt and administrative change, newest first.</p></div>
        <div className="row"><select aria-label="Outcome" value={success} onChange={(e) => { setSuccess(e.target.value); setPage(1); }}><option value="">All outcomes</option><option value="true">Success</option><option value="false">Failure</option></select><button className="btn ghost" onClick={load}>Refresh</button></div>
      </div>
      {error && <div className="alert error" role="alert">{error}</div>}
      <div className="card table-wrap" aria-busy={loading}>
        <table>
          <thead><tr><th>Time</th><th>Event</th><th>Outcome</th><th>E-mail</th><th>IP</th><th>Details</th></tr></thead>
          <tbody>
            {loading && !data && <tr><td colSpan={6}><div className="spinner" /></td></tr>}
            {data?.items.map((l) => (
              <tr key={l.id}>
                <td>{fmtDate(l.created_at)}</td><td><code>{l.event_type}</code></td>
                <td><span className={`badge ${l.success ? "status-active" : "status-suspended"}`}>{l.success ? "success" : "failure"}</span></td>
                <td>{l.email ?? "—"}</td><td>{l.ip_address ?? "—"}</td>
                <td className="muted small">{l.details ? JSON.stringify(l.details) : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data && <Pager page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />}
    </>
  );
}
