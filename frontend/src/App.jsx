import { useEffect, useState } from 'react'
import { api } from './api'
import IngestView from './views/IngestView.jsx'
import CategoriesView from './views/CategoriesView.jsx'
import GenerateView from './views/GenerateView.jsx'

const TABS = [
  { id: 'ingest', label: '1 · Анализ на данните' },
  { id: 'categories', label: '2 · Категории' },
  { id: 'generate', label: '3 · Генериране' },
]

export default function App() {
  const [tab, setTab] = useState('ingest')
  const [status, setStatus] = useState(null)

  const refresh = async () => {
    try { setStatus(await api.status()) } catch { /* ignore */ }
  }
  useEffect(() => { refresh() }, [])

  return (
    <div className="app">
      <header className="app-head">
        <h1>MathSummer</h1>
        <span className="sub">генератор на математически задачи (2. клас)</span>
      </header>

      {status && (
        <div className="row" style={{ fontSize: 14, color: '#6b7280' }}>
          <span className="stat">
            Azure:{' '}
            {status.configured
              ? <span className="badge ok">свързан · {status.deployment}</span>
              : <span className="badge warn">не е конфигуриран</span>}
          </span>
          <span className="stat">Задачи: <b>{status.problem_count}</b></span>
          <span className="stat">Класифицирани: <b>{status.classified_count}</b></span>
          <span className="stat">Категории: <b>{status.category_count}</b></span>
        </div>
      )}

      <nav className="tabs">
        {TABS.map(t => (
          <button key={t.id} className={tab === t.id ? 'active' : ''} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>

      {tab === 'ingest' && <IngestView status={status} onChange={refresh} />}
      {tab === 'categories' && <CategoriesView onChange={refresh} />}
      {tab === 'generate' && <GenerateView onChange={refresh} />}
    </div>
  )
}
