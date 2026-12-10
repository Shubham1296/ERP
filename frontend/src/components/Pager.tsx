export default function Pager({ page, pageSize, total, onChange }: { page: number; pageSize: number; total: number; onChange: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="pager">
      <span className="muted">{total.toLocaleString()} result{total === 1 ? "" : "s"}</span>
      <button className="btn ghost" disabled={page <= 1} onClick={() => onChange(page - 1)}>‹ Prev</button>
      <span>Page {page.toLocaleString()} of {pages.toLocaleString()}</span>
      <button className="btn ghost" disabled={page >= pages} onClick={() => onChange(page + 1)}>Next ›</button>
    </div>
  );
}
