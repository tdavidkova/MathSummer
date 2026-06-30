import { useState } from 'react'
import { api } from '../api'

export default function IngestView({ status, onChange }) {
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState(null)
  const [ingestResult, setIngestResult] = useState(null)

  const run = async (kind, fn) => {
    setBusy(kind); setMsg(null)
    try {
      const res = await fn()
      return res
    } catch (e) {
      setMsg({ type: 'err', text: e.message })
      return null
    } finally {
      setBusy(''); onChange?.()
    }
  }

  const doIngest = async () => {
    const res = await run('ingest', api.ingest)
    if (res) {
      setIngestResult(res)
      setMsg({ type: 'ok', text: `Извлечени ${res.extracted_count} задачи от ${res.files_processed} файла.` })
    }
  }

  const doDiscover = async () => {
    const res = await run('discover', () => api.discover(false))
    if (res) setMsg({ type: res.created ? 'ok' : 'info', text: res.created
      ? `Открити ${res.category_set.categories.length} категории и записани в конфигурацията.`
      : `Вече има запазени ${res.category_set.categories.length} категории (използват се повторно).` })
  }

  const doRediscover = async () => {
    if (!confirm('Това ще презапише съществуващите категории. Продължаване?')) return
    const res = await run('discover', () => api.discover(true))
    if (res) setMsg({ type: 'ok', text: `Преоткрити ${res.category_set.categories.length} категории.` })
  }

  const doClassify = async () => {
    const res = await run('classify', api.classify)
    if (res) setMsg({ type: 'ok', text: `Класифицирани ${res.classified_count} задачи.` })
  }

  const B = ({ id, children, ...p }) => (
    <button className="btn" disabled={!!busy} {...p}>
      {busy === id ? <span className="spin" /> : children}
    </button>
  )

  return (
    <>
      {!status?.configured && (
        <div className="msg err">
          Azure OpenAI не е конфигуриран. Попълни <code>backend/.env</code> (виж <code>.env.example</code>).
        </div>
      )}

      <div className="card">
        <h2>Стъпка 1 — Извличане на задачи</h2>
        <p className="hint">
          Прочита всички файлове в папка <code>data/</code> (снимки, PDF, Word) и извлича
          отделните задачи чрез Azure OpenAI (vision за снимки/сканирани страници).
        </p>
        <B id="ingest" onClick={doIngest}>Анализирай данните</B>
        {ingestResult?.files_skipped?.length > 0 && (
          <ul className="skips">
            {ingestResult.files_skipped.map((s, i) => <li key={i}>{s}</li>)}
          </ul>
        )}
      </div>

      <div className="card">
        <h2>Стъпка 2 — Откриване на категории</h2>
        <p className="hint">
          При първо изпълнение LLM анализира задачите и предлага набор от категории,
          който се <b>записва в конфигурацията</b>. При следващи изпълнения се ползва същият набор.
        </p>
        <div className="row">
          <B id="discover" onClick={doDiscover}>Открий / зареди категории</B>
          <button className="btn secondary" disabled={!!busy} onClick={doRediscover}>
            Преоткрий наново
          </button>
        </div>
      </div>

      <div className="card">
        <h2>Стъпка 3 — Класификация</h2>
        <p className="hint">
          Класифицира всяка извлечена задача според запазения набор от категории.
        </p>
        <B id="classify" onClick={doClassify}>Класифицирай задачите</B>
      </div>

      {msg && <div className={`msg ${msg.type}`}>{msg.text}</div>}
    </>
  )
}
