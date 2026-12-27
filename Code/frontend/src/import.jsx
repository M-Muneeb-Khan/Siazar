import { useId, useState } from 'react'
import { ArrowLeft, ArrowRight, ChevronDown, FileSpreadsheet, FlaskConical, Upload } from 'lucide-react'
import { fields, fileKinds, formatCount } from './shared'

const publicDemo = import.meta.env.VITE_SIAZAR_PUBLIC_DEMO === 'true'

const sizeLabel = (bytes) => new Intl.NumberFormat(undefined, {
  style: 'unit', unit: bytes < 1024 * 1024 ? 'kilobyte' : 'megabyte', maximumFractionDigits: 1,
}).format(bytes / (bytes < 1024 * 1024 ? 1024 : 1024 * 1024))

function UploadCard({ title, file, bytes, onFile, busy }) {
  const id = useId()
  const [dragging, setDragging] = useState(false)
  return <section className="panel upload-card" aria-labelledby={id}>
    <h2 id={id}><FileSpreadsheet size={17} />{title}</h2>
    <label className={`drop-area ${dragging ? 'dragging' : ''}`}
      onDragOver={(event) => {
        event.preventDefault()
        if (!busy) setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault()
        setDragging(false)
        if (!busy && event.dataTransfer.files[0]) onFile(event.dataTransfer.files[0])
      }}>
      <input
        className="visually-hidden" type="file" accept=".csv,text/csv" disabled={busy}
        aria-label={`Choose ${title.toLowerCase()} CSV`}
        onChange={(event) => {
          const [selected] = event.target.files
          if (selected) onFile(selected)
          event.target.value = ''
        }}
      />
      <strong className="file-name">{file?.display_name || 'Drop a CSV here'}</strong>
      <span className="muted">{file
        ? [`${formatCount(file.row_count)} rows`, bytes !== undefined && sizeLabel(bytes)].filter(Boolean).join(' · ')
        : 'Choose a file or drag it here'}</span>
      <span className="button small"><Upload size={15} />{file ? 'Replace file' : 'Choose CSV'}</span>
    </label>
  </section>
}

export function UploadView({ files, sizes, busy, onUpload, onSample, onContinue }) {
  return <>
    {publicDemo ? <section className="panel upload-card"><h2>Explore with fictional inventory</h2><p>Use sample files to test reconciliation. Your demo history is private and expires within an hour. Real file uploads are disabled.</p></section> : <div className="upload-grid">
      {fileKinds.map(([kind, label]) => <UploadCard key={kind} title={label}
        file={files[kind]} bytes={sizes[kind]} busy={busy} onFile={(file) => onUpload(kind, file)} />)}
    </div>}
    <div className="form-actions">
      <button className="button" type="button" disabled={busy} onClick={onSample}><FlaskConical size={16} /> Try sample data</button>
      <button className="button primary" type="button" disabled={busy || !files.inventory || !files.supplier}
        onClick={onContinue}>Map columns <ArrowRight size={16} /></button>
    </div>
  </>
}

export function initialMappings(files) {
  return Object.fromEntries(fileKinds.map(([kind]) => [
    kind, files[kind]?.mapping || files[kind]?.suggested_mapping || {},
  ]))
}

function MappingCard({ title, file, mapping, onChange, busy }) {
  const id = useId()
  return <section className="panel mapping-card" aria-labelledby={id}>
    <div className="panel-heading">
      <h2 id={id}>{title}</h2>
      <p className="muted file-name">{file.display_name}</p>
    </div>
    <div className="mapping-fields">
      {fields.map(([field, label]) => <label key={field}>
        <span>{label}</span>
        <span className="select-control">
          <select value={mapping[field] || ''} disabled={busy} onChange={(event) => onChange(field, event.target.value)}>
            <option value="">Choose a column</option>
            {file.headers.map((header) => <option key={header} value={header}>{header}</option>)}
          </select>
          <ChevronDown size={14} aria-hidden="true" />
        </span>
      </label>)}
    </div>
    <div className="preview">
      <h3>File preview</h3>
      {!!file.preview_rows?.length ? <div className="table-scroll" tabIndex={0} role="region" aria-label={`${title} CSV preview`}>
        <table>
          <thead><tr>{file.headers.map((header) => <th key={header} scope="col">{header}</th>)}</tr></thead>
          <tbody>{file.preview_rows.map((row) => <tr key={row.line_number}>
            {row.values.map((value, index) => <td key={file.headers[index]} title={value}>{value}</td>)}
          </tr>)}</tbody>
        </table>
      </div> : <p className="muted">No data rows.</p>}
    </div>
  </section>
}

export function MappingView({ files, mappings, busy, onChange, onBack, onCompare }) {
  const columns = fileKinds.map(([kind]) => fields.map(([field]) => mappings[kind][field]))
  const complete = columns.every((values) => values.every(Boolean))
  const distinct = columns.every((values) => new Set(values).size === fields.length)
  return <form onSubmit={(event) => { event.preventDefault(); if (complete && distinct && !busy) onCompare() }}>
    <div className="upload-grid">
      {fileKinds.map(([kind, label]) => <MappingCard key={kind} title={label}
        file={files[kind]} mapping={mappings[kind]} busy={busy}
        onChange={(field, value) => onChange(kind, field, value)} />)}
    </div>
    {complete && !distinct && <p className="field-error" role="alert">Choose a different column for each field in a file.</p>}
    <div className="form-actions">
      <button className="button" type="button" disabled={busy} onClick={onBack}><ArrowLeft size={16} /> Back to uploads</button>
      <button className="button primary" type="submit" disabled={busy || !complete || !distinct}>Compare files <ArrowRight size={16} /></button>
    </div>
  </form>
}
