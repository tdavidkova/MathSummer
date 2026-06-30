import { useEffect, useState } from 'react'
import { api } from '../api'

export default function CategoriesView({ onChange }) {
  const [cs, setCs] = useState(null)
  const [counts, setCounts] = useState({})
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)

  const load = async () => {
    setMsg(null)
    try {
      const data = await api.getCategories()
      setCs(data)
      const problems = await api.problems()
      const c = {}
      for (const p of problems.problems) if (p.category_id) c[p.category_id] = (c[p.category_id] || 0) + 1
      setCounts(c)
    } catch (e) {
      setCs(null)
      setMsg({ type: 'info', text: 'Все още няма категории. Изпълни „Откриване на категории“ в стъпка 1.' })
    }
  }
  useEffect(() => { load() }, [])

  const update = (i, field, value) => {
    const next = { ...cs, categories: cs.categories.map((c, j) => j === i ? { ...c, [field]: value } : c) }
    setCs(next)
  }
  const remove = (i) => setCs({ ...cs, categories: cs.categories.filter((_, j) => j !== i) })

  const save = async () => {
    setBusy(true); setMsg(null)
    try {
      await api.putCategories(cs)
      setMsg({ type: 'ok', text: 'Категориите са запазени.' })
      onChange?.()
    } catch (e) {
      setMsg({ type: 'err', text: e.message })
    } finally { setBusy(false) }
  }

  if (!cs) return <>{msg && <div className={`msg ${msg.type}`}>{msg.text}</div>}</>

  return (
    <>
      <div className="card">
        <h2>Запазени категории ({cs.categories.length})</h2>
        <p className="hint">
          Това е наборът, който LLM използва при класификация и генериране. Може да го редактираш.
        </p>
      </div>

      {cs.categories.map((c, i) => (
        <div className="cat" key={c.id}>
          <span className="count badge ok">{counts[c.id] || 0} задачи</span>
          <h3>
            <input type="text" value={c.name} onChange={e => update(i, 'name', e.target.value)} />
          </h3>
          <label className="fld">
            <span>Описание</span>
            <textarea rows={2} value={c.description} onChange={e => update(i, 'description', e.target.value)} />
          </label>
          <div className="row">
            <code style={{ fontSize: 12, color: '#6b7280' }}>id: {c.id}</code>
            <span className="spacer" />
            <button className="btn secondary" onClick={() => remove(i)}>Премахни</button>
          </div>
        </div>
      ))}

      <div className="row">
        <button className="btn" disabled={busy} onClick={save}>
          {busy ? <span className="spin" /> : 'Запази промените'}
        </button>
        <button className="btn secondary" onClick={load}>Презареди</button>
      </div>
      {msg && <div className={`msg ${msg.type}`}>{msg.text}</div>}
    </>
  )
}
