import { useEffect, useState } from 'react'
import { api } from '../api'

export default function GenerateView() {
  const [cs, setCs] = useState(null)
  const [counts, setCounts] = useState({})        // category_id -> count
  const [title, setTitle] = useState('Математически задачи')
  const [withAnswers, setWithAnswers] = useState(true)
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState('')
  const [preview, setPreview] = useState(null)              // current kept problems
  const [removedCounts, setRemovedCounts] = useState({})    // category_id -> removed count

  useEffect(() => {
    api.getCategories()
      .then(setCs)
      .catch(() => setMsg({ type: 'info', text: 'Няма категории. Първо изпълни анализа (стъпка 1-2).' }))
  }, [])

  const assigned = Object.values(counts).reduce((a, b) => a + (Number(b) || 0), 0)
  const removedTotal = Object.values(removedCounts).reduce((a, b) => a + (Number(b) || 0), 0)

  const setCount = (id, v) => setCounts({ ...counts, [id]: v === '' ? '' : Math.max(0, parseInt(v) || 0) })

  const buildReq = () => ({
    total: assigned,
    per_category: Object.entries(counts)
      .filter(([, v]) => Number(v) > 0)
      .map(([category_id, v]) => ({ category_id, count: Number(v) })),
    title,
    include_answer_key: withAnswers,
  })

  const doPreview = async () => {
    if (assigned < 1) { setMsg({ type: 'err', text: 'Задай поне една задача в някоя категория.' }); return }
    setBusy('preview'); setMsg(null); setPreview(null); setRemovedCounts({})
    try {
      const res = await api.generate(buildReq())
      setPreview(res.problems)
      setMsg({ type: 'ok', text: `Генерирани ${res.problems.length} задачи.` })
    } catch (e) { setMsg({ type: 'err', text: e.message }) }
    finally { setBusy('') }
  }

  const removeAt = (idx) => {
    if (!preview) return
    const p = preview[idx]
    setPreview(preview.filter((_, i) => i !== idx))
    setRemovedCounts(rc => ({ ...rc, [p.category_id]: (rc[p.category_id] || 0) + 1 }))
  }

  const regenerateRemoved = async () => {
    if (removedTotal < 1) return
    const per_category = Object.entries(removedCounts)
      .filter(([, v]) => Number(v) > 0)
      .map(([category_id, v]) => ({ category_id, count: Number(v) }))
    setBusy('regen'); setMsg(null)
    try {
      const res = await api.generate({
        total: removedTotal,
        per_category,
        title,
        include_answer_key: withAnswers,
      })
      setPreview([...(preview || []), ...res.problems])
      setRemovedCounts({})
      setMsg({ type: 'ok', text: `Регенерирани ${res.problems.length} задачи.` })
    } catch (e) { setMsg({ type: 'err', text: e.message }) }
    finally { setBusy('') }
  }

  const triggerDownload = (blob) => {
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${title || 'worksheet'}.docx`
    document.body.appendChild(a); a.click(); a.remove()
    URL.revokeObjectURL(url)
  }

  const doDocx = async () => {
    // If the user has an active preview, export exactly what they see.
    if (preview && preview.length > 0) {
      setBusy('docx'); setMsg(null)
      try {
        const blob = await api.generateDocxFrom({
          problems: preview,
          title,
          include_answer_key: withAnswers,
        })
        triggerDownload(blob)
        setMsg({ type: 'ok', text: 'Word файлът е изтеглен.' })
      } catch (e) { setMsg({ type: 'err', text: e.message }) }
      finally { setBusy('') }
      return
    }
    // Otherwise generate from scratch using the quotas.
    if (assigned < 1) { setMsg({ type: 'err', text: 'Задай поне една задача в някоя категория.' }); return }
    setBusy('docx'); setMsg(null)
    try {
      const blob = await api.generateDocx(buildReq())
      triggerDownload(blob)
      setMsg({ type: 'ok', text: 'Word файлът е изтеглен.' })
    } catch (e) { setMsg({ type: 'err', text: e.message }) }
    finally { setBusy('') }
  }

  if (!cs) return <>{msg && <div className={`msg ${msg.type}`}>{msg.text}</div>}</>

  const catName = (id) => cs.categories.find(c => c.id === id)?.name || id

  return (
    <>
      <div className="card">
        <h2>Параметри на работния лист</h2>
        <label className="fld">
          <span>Заглавие</span>
          <input type="text" value={title} onChange={e => setTitle(e.target.value)} />
        </label>
        <label className="row" style={{ gap: 8 }}>
          <input type="checkbox" checked={withAnswers} onChange={e => setWithAnswers(e.target.checked)} />
          <span>Добави лист с отговори</span>
        </label>
      </div>

      <div className="card">
        <h2>Разпределение по категории</h2>
        <p className="hint">
          Задай по колко задачи искаш от всяка категория. Общо: <b>{assigned}</b> задачи.
        </p>
        {cs.categories.map(c => (
          <div className="quota-row" key={c.id}>
            <span>{c.name}</span>
            <input type="number" min={0} value={counts[c.id] ?? ''} placeholder="0"
              onChange={e => setCount(c.id, e.target.value)} />
          </div>
        ))}
      </div>

      <div className="row">
        <button className="btn secondary" disabled={!!busy} onClick={doPreview}>
          {busy === 'preview' ? <span className="spin" /> : 'Преглед'}
        </button>
        <button className="btn" disabled={!!busy} onClick={doDocx}>
          {busy === 'docx' ? <span className="spin" /> : '⬇ Изтегли Word'}
        </button>
      </div>

      {msg && <div className={`msg ${msg.type}`}>{msg.text}</div>}

      {preview && (
        <div className="card" style={{ marginTop: 16 }}>
          <div className="row" style={{ marginBottom: 8 }}>
            <h2 style={{ margin: 0 }}>Преглед</h2>
            <span className="spacer" />
            {removedTotal > 0 && (
              <button className="btn secondary" disabled={!!busy} onClick={regenerateRemoved}>
                {busy === 'regen'
                  ? <span className="spin" />
                  : `↻ Регенерирай премахнатите (${removedTotal})`}
              </button>
            )}
          </div>
          {preview.length === 0 && (
            <p className="hint">Всички задачи са премахнати. Натисни „Регенерирай премахнатите“ или „Преглед“.</p>
          )}
          {preview.map((p, i) => (
            <div className="problem" key={i}>
              <div className="row" style={{ alignItems: 'flex-start', gap: 8 }}>
                <div style={{ flex: 1 }}>
                  <div className="text"><b>{i + 1}.</b> {p.text}</div>
                  <div className="src">
                    {catName(p.category_id)}{p.answer ? ` · отговор: ${p.answer}` : ''}
                  </div>
                </div>
                <button
                  className="btn-remove"
                  title="Премахни тази задача"
                  aria-label="Премахни задачата"
                  disabled={!!busy}
                  onClick={() => removeAt(i)}
                >×</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  )
}
