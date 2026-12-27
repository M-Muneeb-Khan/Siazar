import { useEffect, useState } from 'react'
import { ArrowDownToLine, ArrowLeft, ArrowRight, CheckCheck, ChevronDown, FileSpreadsheet, Search } from 'lucide-react'
import { api } from './api'
import { Badge, ErrorNotice, Pager, ReviewSummary, classifications, fileKinds, formatCount } from './shared'

const PAGE_SIZE = 15
const empty = { items: [], total: 0 }

function Values({ item, field }) {
  const getValue = (row) => field === 'stock' ? row?.stock_text ?? row?.stock : row?.price
  const oldValue = getValue(item.inventory)
  const newValue = getValue(item.supplier)
  const changed = item.selectable && oldValue !== newValue
  return <span className={`values ${changed ? 'values-changed' : ''}`}>
    <span title={oldValue}><span className="visually-hidden">Current: </span>{oldValue ?? '—'}</span>
    <ArrowRight size={13} aria-hidden="true" />
    <span title={newValue}><span className="visually-hidden">Supplier: </span>{newValue ?? '—'}</span>
  </span>
}

function SourceDetails({ item }) {
  if (['changed', 'unchanged'].includes(item.classification)) return null

  return <details className="item-details">
    <summary>Source details</summary>
    <ul>{fileKinds.flatMap(([kind, title]) => item.sources[kind].map((row) => (
      <li key={`${kind}-${row.line_number}`}>{title}, line {row.line_number}
        {row.issues.length > 0 && ` · ${row.issues.map((issue) => issue.message).join(' ')}`}
      </li>
    )))}</ul>
  </details>
}

export function ReviewView({ run, busy, readOnly = false, onDecision, onBulk, onFinalize, onBack }) {
  const [filter, setFilter] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [response, setResponse] = useState(null)
  const [error, setError] = useState(null)
  const [retry, setRetry] = useState(0)
  const viewKey = JSON.stringify([run.id, filter, search, page])
  const queryKey = JSON.stringify([viewKey, run.revision, retry])
  const data = response?.viewKey === viewKey ? response.data : empty
  const activeError = error?.key === queryKey ? error.cause : null
  const loading = response?.key !== queryKey && !activeError

  useEffect(() => {
    const controller = new AbortController()
    const params = { page, page_size: PAGE_SIZE }
    if (filter) params.classification = filter
    if (search.trim()) params.search = search.trim()
    const timer = setTimeout(() => {
      api.items(run.id, params, controller.signal)
        .then((result) => setResponse({ key: queryKey, viewKey, data: result }))
        .catch((cause) => { if (!controller.signal.aborted) setError({ key: queryKey, cause }) })
    }, search ? 180 : 0)
    return () => { clearTimeout(timer); controller.abort() }
  }, [run.id, queryKey, viewKey, filter, search, page])

  return <>
    <ReviewSummary counts={run.counts} />
    <section className="panel results" aria-labelledby="results-heading">
      <div className={readOnly ? 'review-toolbar read-only' : 'review-toolbar'}>
        <div className="results-heading">
          <h2 id="results-heading">Comparison results</h2>
          {!readOnly && <button className="button primary" type="button"
            disabled={busy || run.approval_count === run.counts.changed} onClick={onBulk}>
            <CheckCheck size={16} /> Approve all {formatCount(run.counts.changed)} changes
          </button>}
        </div>
        <div className="filters">
          <label className="search"><Search size={16} /><input type="search" aria-label="Search by SKU"
            placeholder="Search by SKU" maxLength={255} value={search}
            onChange={(event) => { setSearch(event.target.value); setPage(1) }} /></label>
          <div className="select-control review-classification">
            <select value={filter} aria-label="Filter by classification" onChange={(event) => {
              setFilter(event.target.value); setPage(1)
            }}>
              <option value="">All classifications</option>
              {Object.entries(classifications).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
            <ChevronDown size={14} aria-hidden="true" />
          </div>
        </div>
      </div>
      {activeError && <div className="table-state">
        <ErrorNotice error={activeError} />
        <button type="button" className="button small" onClick={() => setRetry(retry + 1)}>Retry results</button>
      </div>}
      {!activeError && !data.items.length
        ? <p className="table-state muted" role="status">{loading ? 'Loading results…' : 'No matching rows.'}</p>
        : !activeError && <div className="table-scroll" tabIndex={0} role="region" aria-label="Comparison results table">
          <table className="data-table">
            <thead><tr>
              {!readOnly && <th scope="col" className="approval-column"><span className="visually-hidden">Approved</span></th>}
              <th scope="col">SKU</th><th scope="col">Price · {run.currency}</th><th scope="col">Stock</th><th scope="col">Status</th>
              {readOnly && <th scope="col">Approved</th>}
            </tr></thead>
            <tbody>{data.items.map((item) => {
              const approval = <td className="approval-column"><input type="checkbox" checked={item.decision === 'approve'}
                disabled={readOnly || !item.selectable}
                aria-disabled={busy || loading || undefined}
                aria-label={`Approve ${item.sku || 'missing SKU'}`}
                onChange={(event) => {
                  if (!busy && !loading) onDecision(item.id, event.target.checked ? 'approve' : 'skip')
                }} /></td>
              return <tr key={item.id}>
                {!readOnly && approval}
                <th scope="row" className="sku">{item.sku || 'Missing SKU'}</th>
                <td><Values item={item} field="price" /></td>
                <td><Values item={item} field="stock" /></td>
                <td><Badge value={item.classification} /><SourceDetails item={item} /></td>
                {readOnly && approval}
              </tr>
            })}</tbody>
          </table>
        </div>}
      <Pager page={page} pageSize={PAGE_SIZE} total={data.total} busy={busy || loading} onPage={setPage} />
    </section>
    {!readOnly && <div className="review-actions">
      <button className="button" type="button" disabled={busy} onClick={onBack}><ArrowLeft size={16} /> Edit mappings</button>
      <div><span className="muted" aria-live="polite">{formatCount(run.approval_count)} approved</span>
        <button className="button primary" type="button" disabled={busy} onClick={onFinalize}>Finalize run <ArrowRight size={16} /></button></div>
    </div>}
  </>
}

export function ExportView({ run, onHistory, onNew }) {
  return <>
    <div className="panel export-panel">
      <div><h2>Ready to download</h2><p className="muted">{formatCount(run.approval_count)} approved SKU {run.approval_count === 1 ? 'change' : 'changes'} applied to the inventory export.</p></div>
      <div className="download-list">
        {[['inventory', 'Updated inventory'], ['exceptions', 'Exceptions report']].map(([kind, label]) => (
          <a key={kind} className={`button ${kind === 'inventory' ? 'primary' : ''}`} download href={api.download(run.id, kind)}>
            <FileSpreadsheet size={17} /><span>{label}</span><ArrowDownToLine size={16} />
          </a>
        ))}
      </div>
    </div>
    <ReviewView run={run} busy={false} readOnly />
    <div className="form-actions">
      <button type="button" className="button" onClick={onHistory}>View run history</button>
      <button type="button" className="button primary" onClick={onNew}>Start a new run <ArrowRight size={16} /></button>
    </div>
  </>
}
