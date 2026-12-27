import { useEffect, useRef, useState } from 'react'
import { api, getUnapprovedChanges } from './api'
import { History } from './history'
import { initialMappings, MappingView, UploadView } from './import'
import { ExportView, ReviewView } from './review'
import { ConfirmDialog, ErrorNotice, Shell, Steps, fileKinds, runLabel } from './shared'

const screens = {
  upload: ['New reconciliation', 'Compare prices and stock from two CSV files.'],
  mapping: ['Map columns', 'Identify the SKU, price and stock columns in both files.'],
  review: ['Review changes', 'Approve the changes you want to apply to your inventory.'],
  export: ['Reconciliation finalized', 'Download the updated inventory and review the exceptions.'],
  history: ['Run history', 'Reopen a saved run to review its results or download its exports.'],
}
const MAX_BYTES = 5 * 1024 * 1024

export default function App() {
  const [view, setView] = useState('upload')
  const [run, setRun] = useState(null)
  const [files, setFiles] = useState({})
  const [sizes, setSizes] = useState({})
  const [mappings, setMappings] = useState(() => initialMappings({}))
  const [busy, setBusy] = useState('')
  const [error, setError] = useState(null)
  const [confirm, setConfirm] = useState(null)
  const [historyVersion, setHistoryVersion] = useState(0)
  const inFlight = useRef(false)
  const heading = useRef(null)

  useEffect(() => {
    heading.current.focus()
  }, [view])

  async function perform(label, action) {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(label)
    setError(null)
    try {
      await action()
    } catch (cause) {
      setError(cause)
    } finally {
      inFlight.current = false
      setBusy('')
    }
  }

  function openNew() {
    setError(null)
    setRun(null)
    setFiles({})
    setSizes({})
    setMappings(initialMappings({}))
    setView('upload')
  }

  function openHistory() {
    setError(null)
    setView('history')
  }

  function loadRun(id) {
    return perform('Opening run…', async () => {
      const loaded = await api.get(id)
      setRun(loaded)
      setFiles(loaded.files)
      setSizes({})
      setMappings(initialMappings(loaded.files))
      const hasFiles = fileKinds.every(([kind]) => loaded.files[kind])
      setView({ draft: hasFiles ? 'mapping' : 'upload', compared: 'review', finalized: 'export' }[loaded.status])
    })
  }

  function upload(kind, file) {
    return perform(`Uploading ${kind}…`, async () => {
      if (file.size > MAX_BYTES) throw new Error('Choose a CSV no larger than 5 MiB.')
      const draft = run || await api.create()
      setRun(draft)
      const uploaded = await api.upload(draft.id, kind, file, draft.revision)
      setRun({ ...draft, status: 'draft', revision: uploaded.revision })
      setFiles({ ...files, [kind]: uploaded })
      setSizes({ ...sizes, [kind]: file.size })
      setMappings({ ...mappings, [kind]: uploaded.suggested_mapping })
      setHistoryVersion((version) => version + 1)
    })
  }

  function sample() {
    return perform('Loading sample files…', async () => {
      const sampleRun = await api.create(true)
      const loaded = await api.get(sampleRun.id)
      setRun(loaded)
      setFiles(loaded.files)
      setSizes({})
      setMappings(initialMappings(loaded.files))
      setView('mapping')
    })
  }

  function compare() {
    return perform('Comparing files…', async () => {
      const mapped = await api.mapping(run.id, run.revision, mappings)
      setRun(mapped)
      const compared = await api.compare(run.id, mapped.revision)
      setRun(compared)
      setView('review')
    })
  }

  function saveDecision(itemId, decision) {
    return perform('Saving review…', async () => {
      setRun(await api.decisions(run.id, run.revision, [{ item_id: itemId, decision }]))
    })
  }

  function approveAll() {
    return perform('Approving changes…', async () => {
      const decisions = await getUnapprovedChanges(run.id)
      if (decisions.length) setRun(await api.decisions(run.id, run.revision, decisions))
    })
  }

  function finalize() {
    setConfirm(null)
    return perform('Finalizing run…', async () => {
      setRun(await api.finalize(run.id, run.revision))
      setView('export')
    })
  }

  function remove(id) {
    setConfirm(null)
    return perform('Deleting run…', async () => {
      await api.remove(id)
      setHistoryVersion((version) => version + 1)
    })
  }

  const [title, description] = screens[view]
  const history = { busy: !!busy, version: historyVersion, onOpen: loadRun, onHistory: openHistory, onNew: openNew }

  return <Shell history={view === 'history'} busy={!!busy} onNew={openNew} onHistory={openHistory}>
    <div className="page-heading">
      <div><h1 ref={heading} tabIndex={-1}>{title}</h1><p>{description}</p></div>
      {run && view !== 'history' && <span className="run-reference">{runLabel(run)}</span>}
    </div>
    {view !== 'history' && view !== 'review' && <Steps current={view} />}
    <ErrorNotice error={error} retry={error?.status === 409 && run ? () => loadRun(run.id) : undefined} />
    <div className="operation-status" role="status">{busy}</div>
    {view === 'upload' && <div className="upload-layout">
      <div>
        <UploadView files={files} sizes={sizes} busy={!!busy} onUpload={upload}
          onSample={sample} onContinue={() => { setError(null); setView('mapping') }} />
        <p className="file-limits">{import.meta.env.VITE_SIAZAR_PUBLIC_DEMO === 'true' ? 'Public demonstration · Fictional data only' : 'UTF-8 CSV · Up to 5 MiB and 5,000 rows per file'}</p>
      </div>
      <History key="recent" recent {...history} />
    </div>}
    {view === 'mapping' && <MappingView files={files} mappings={mappings} busy={!!busy}
      onChange={(kind, field, value) => setMappings({ ...mappings, [kind]: { ...mappings[kind], [field]: value } })}
      onBack={() => { setError(null); setView('upload') }} onCompare={compare} />}
    {view === 'review' && <ReviewView key={run.id} run={run} busy={!!busy} onDecision={saveDecision}
      onBulk={approveAll} onFinalize={() => setConfirm({ kind: 'finalize' })}
      onBack={() => { setError(null); setView('mapping') }} />}
    {view === 'export' && <ExportView run={run} onHistory={openHistory} onNew={openNew} />}
    {view === 'history' && <History key="history" {...history} onDelete={(entry) => setConfirm({ kind: 'delete', entry })} />}
    {confirm?.kind === 'finalize' && <ConfirmDialog title="Finalize this run?" action="Finalize run"
      onCancel={() => setConfirm(null)} onConfirm={finalize}>
      {run.approval_count} approved {run.approval_count === 1 ? 'change will' : 'changes will'} be applied to the inventory export. The run becomes read-only.
    </ConfirmDialog>}
    {confirm?.kind === 'delete' && <ConfirmDialog title={`Delete ${runLabel(confirm.entry)}?`} action="Delete run"
      danger onCancel={() => setConfirm(null)} onConfirm={() => remove(confirm.entry.id)}>
      This permanently removes the saved files, comparison and review decisions.
    </ConfirmDialog>}
  </Shell>
}
