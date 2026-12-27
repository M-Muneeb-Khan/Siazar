import { useEffect, useState } from 'react'
import { ArrowRight, Clock3, Plus, Trash2 } from 'lucide-react'
import { api } from './api'
import { Badge, ErrorNotice, Pager, fileLabel, formatDate, runLabel } from './shared'

export function History({ recent = false, busy, version, onOpen, onDelete, onNew, onHistory }) {
  const [page, setPage] = useState(1)
  const [retry, setRetry] = useState(0)
  const [result, setResult] = useState(null)
  const pageSize = recent ? 4 : 10
  const key = `${page}:${pageSize}:${version}:${retry}`
  const current = result?.key === key ? result : null

  useEffect(() => {
    const controller = new AbortController()
    api.history(page, pageSize, controller.signal)
      .then((data) => {
        if (page > 1 && !data.runs.length) setPage(page - 1)
        else setResult({ key, data })
      })
      .catch((error) => { if (!controller.signal.aborted) setResult({ key, error }) })
    return () => controller.abort()
  }, [key, page, pageSize])

  const runs = current?.data?.runs || []
  const state = !current ? <p className="muted history-state" role="status">Loading runs…</p>
    : current.error ? <div className="history-state"><ErrorNotice error={current.error} />
      <button type="button" className="button small" onClick={() => setRetry(retry + 1)}>Retry history</button></div>
      : !runs.length ? <p className="muted history-state">No saved runs yet.</p> : null

  if (recent) return <aside className="recent panel" aria-labelledby="recent-heading">
    <div className="panel-heading"><h2 id="recent-heading"><Clock3 size={17} /> Recent runs</h2></div>
    {state || <ul>{runs.map((run) => <li key={run.id}>
      <button type="button" className="recent-run" disabled={busy} onClick={() => onOpen(run.id)}>
        <span className="recent-label"><strong>{fileLabel(run)}</strong><small>{formatDate(run.created_at)}</small></span>
        <ArrowRight size={15} />
      </button>
    </li>)}</ul>}
    <button type="button" className="text-button" disabled={busy} onClick={onHistory}>View history <ArrowRight size={15} /></button>
  </aside>

  return <section className="panel history-panel" aria-label="Saved runs">
    <div className="results-heading"><h2>Saved runs</h2>
      <button type="button" className="button primary small" disabled={busy} onClick={onNew}><Plus size={16} /> New run</button>
    </div>
    {state || <div className="table-scroll" tabIndex={0} role="region" aria-label="Run history table">
      <table className="data-table">
        <thead><tr><th scope="col">Run</th><th scope="col">Created</th><th scope="col">Changed</th><th scope="col">Approved</th><th scope="col">Status</th><th scope="col">Actions</th></tr></thead>
        <tbody>{runs.map((run) => <tr key={run.id}>
          <th scope="row"><button type="button" className="run-link" disabled={busy} onClick={() => onOpen(run.id)}>{fileLabel(run)}</button>
            <small className="history-file muted">{(run.files.inventory && run.files.supplier?.display_name) || runLabel(run)}</small></th>
          <td>{formatDate(run.created_at)}</td><td>{run.counts.changed}</td><td>{run.approval_count}</td>
          <td><Badge value={run.status} /></td>
          <td><button type="button" className="button icon-only delete-button" disabled={busy}
            aria-label={`Delete ${runLabel(run)}`} onClick={() => onDelete(run)}><Trash2 size={16} /></button></td>
        </tr>)}</tbody>
      </table>
    </div>}
    {!!current?.data && <Pager page={page} pageSize={pageSize} total={current.data.total} busy={busy} onPage={setPage} />}
  </section>
}
