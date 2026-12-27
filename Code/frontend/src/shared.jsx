import { useEffect, useRef } from 'react'
import {
  ArrowLeftRight, ChevronLeft, ChevronRight, CircleAlert, Clock3, FileCheck2,
  GitCompareArrows, LayoutGrid, Package,
} from 'lucide-react'

export const fileKinds = [
  ['inventory', 'Current inventory'],
  ['supplier', 'Supplier update'],
]

export const fields = [['sku', 'SKU'], ['price', 'Price'], ['stock', 'Stock']]

export const classifications = {
  changed: 'Changed',
  unchanged: 'Unchanged',
  'inventory-only': 'Inventory only',
  'supplier-only': 'Supplier only',
  invalid: 'Invalid',
  duplicate: 'Duplicate',
}

const number = new Intl.NumberFormat()
const date = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

export const formatCount = (value) => number.format(value)
export const formatDate = (value) => date.format(new Date(value))
export const runLabel = (run) => `Run ${run.id.slice(0, 8).toUpperCase()}`
export const fileLabel = (run) => run.files.inventory?.display_name || run.files.supplier?.display_name || runLabel(run)

export function Badge({ value }) {
  const label = classifications[value] || { draft: 'Draft', compared: 'In review', finalized: 'Finalized' }[value]
  return <span className={`badge tone-${value}`}><span aria-hidden="true" />{label}</span>
}

export function ErrorNotice({ error, retry }) {
  if (!error) return null
  return <div className="error-notice" role="alert">
    <CircleAlert size={17} />
    <span>{error.message}</span>
    {retry && <button type="button" className="button small" onClick={retry}>Reload run</button>}
  </div>
}

export function Pager({ page, pageSize, total, onPage, busy }) {
  const last = Math.max(1, Math.ceil(total / pageSize))
  if (last === 1) return null
  return <nav className="pager" aria-label="Pagination">
    <span>Page {page} of {last}</span>
    <button type="button" className="button icon-only" aria-label="Previous page" disabled={busy || page <= 1} onClick={() => onPage(page - 1)}><ChevronLeft size={16} /></button>
    <button type="button" className="button icon-only" aria-label="Next page" disabled={busy || page >= last} onClick={() => onPage(page + 1)}><ChevronRight size={16} /></button>
  </nav>
}

export function ConfirmDialog({ title, children, action, danger, onCancel, onConfirm }) {
  const dialog = useRef(null)
  useEffect(() => { dialog.current.showModal() }, [])
  return <dialog ref={dialog} aria-labelledby="dialog-title" onCancel={(event) => {
    event.preventDefault()
    onCancel()
  }}>
    <h2 id="dialog-title">{title}</h2>
    <p>{children}</p>
    <div className="dialog-actions">
      <button type="button" className="button" onClick={onCancel} autoFocus>Cancel</button>
      <button type="button" className={`button ${danger ? 'danger' : 'primary'}`} onClick={onConfirm}>{action}</button>
    </div>
  </dialog>
}

export function Shell({ history, busy, onNew, onHistory, children }) {
  return <div className="shell">
    <a href="#workspace" className="skip-link">Skip to workspace</a>
    <aside className="sidebar">
      <div className="brand"><span className="brand-mark"><Package size={19} /></span>Siazar</div>
      <nav aria-label="Workspace">
        <button type="button" className="nav-link" aria-current={!history ? 'page' : undefined} disabled={busy} onClick={onNew}><LayoutGrid size={17} /> New run</button>
        <button type="button" className="nav-link" aria-current={history ? 'page' : undefined} disabled={busy} onClick={onHistory}><Clock3 size={17} /> History</button>
      </nav>
    </aside>
    <main id="workspace" className="workspace" tabIndex={-1}>
      <div className="topbar"><GitCompareArrows size={17} /><span>Inventory reconciliation</span></div>
      <div className="content">{children}</div>
    </main>
  </div>
}

export function Steps({ current }) {
  return <ol className="steps" aria-label="Reconciliation progress">
    {[['upload', 'Upload'], ['mapping', 'Map columns'], ['review', 'Review'], ['export', 'Export']].map(([step, label], index) => (
      <li key={step} aria-current={current === step ? 'step' : undefined}>
        <span className="step-index" aria-hidden="true">{index + 1}</span>{label}
      </li>
    ))}
  </ol>
}

export function Stats({ counts }) {
  const metrics = [
    ['Changed', counts.changed, ArrowLeftRight, 'blue'],
    ['Unchanged', counts.unchanged, FileCheck2, 'neutral'],
    ['Unmatched', counts['inventory-only'] + counts['supplier-only'], Package, 'purple'],
    ['Exceptions', counts.invalid + counts.duplicate, CircleAlert, 'amber'],
  ]
  return <dl className="stats">
    {metrics.map(([label, value, Icon, tone]) => <div key={label} className={`stat stat-${tone}`}>
      <dt><Icon size={16} />{label}</dt><dd>{formatCount(value)}</dd>
    </div>)}
  </dl>
}
