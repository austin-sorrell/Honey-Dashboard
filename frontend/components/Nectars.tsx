'use client'
import { useState, useEffect, useMemo, useRef, type CSSProperties } from 'react'
import {
  ChevronLeft,
  ChevronRight,
  Trash2,
  SlidersHorizontal,
  Plus,
  RotateCcw,
} from 'lucide-react'
import {
  names,
  fields,
  pots,
  id,
  colors,
  nectar,
  track,
  conflict,
  schedule,
  forecast,
  recorded,
  type Track,
  type Snapshot,
} from './nectarPlan'
import { stamp, type Scope } from './model'
const duration = (m: number) =>
  Math.floor(m / 60) + 'h ' + String(Math.round(m) % 60).padStart(2, '0') + 'm'
const potIcon = (i: number) =>
  '/effects/' + id(pots[i]) + (i === 5 ? '' : 'planter') + '.png'
const icon = (i: number) => '/effects/' + names[i].toLowerCase() + '.png'
const empty: Snapshot = { now: 0, at: 0, levels: {}, active: [], projected: {} }
type Settings = {
  enabled: number[]
  levels: Record<string, number>
  manual?: Track[]
  anchor?: Snapshot
}
export default function Nectars({ account }: { account: Scope }) {
  const key = 'nectar-plan-v1-' + account
  const [cfg, set] = useState<Settings>(() => {
    try {
      return (
        JSON.parse(localStorage.getItem(key) || 'null') || {
          enabled: [0, 1, 2, 3, 4],
          levels: {},
        }
      )
    } catch {
      return { enabled: [0, 1, 2, 3, 4], levels: {} }
    }
  })
  const [live, load] = useState<Snapshot>(),
    [error, warn] = useState(false),
    [volatile, fail] = useState(false)
  const [time, seek] = useState(0),
    [span, zoom] = useState(720),
    [left, page] = useState(0),
    [settings, toggle] = useState(false)
  const [draft, edit] = useState<Track>(),
    [index, select] = useState(-1),
    [undo, remember] = useState<Settings>()
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (draft && !dialog.current?.open) dialog.current?.showModal()
  }, [draft])
  useEffect(() => {
    if (account === 'all') {
      load(empty)
      return
    }
    const ctl = new AbortController()
    async function refresh() {
      if (document.hidden) return
      try {
        const r = await fetch('/api/nectars?account=' + account, {
          signal: ctl.signal,
          cache: 'no-store',
        })
        if (!r.ok) throw Error()
        const next = await r.json()
        if (!ctl.signal.aborted) {
          load(next)
          warn(false)
        }
      } catch {
        if (!ctl.signal.aborted) warn(true)
      }
    }
    refresh()
    const timer = setInterval(refresh, 60000)
    document.addEventListener('visibilitychange', refresh)
    return () => {
      ctl.abort()
      clearInterval(timer)
      document.removeEventListener('visibilitychange', refresh)
    }
  }, [account])
  function update(next: Settings) {
    remember(cfg)
    set(next)
    try {
      localStorage.setItem(key, JSON.stringify(next))
      fail(false)
    } catch {
      fail(true)
    }
  }
  const s = cfg.anchor || live || empty
  const initial = useMemo(
    () =>
      names.map((n) => Math.round((cfg.levels[n] ?? s.levels[n] ?? 0) * 14.4)),
    [cfg, s],
  )
  const plan = useMemo(
    () => cfg.manual ?? schedule(initial, recorded(s), cfg.enabled),
    [cfg, initial, s],
  )
  const levels = forecast(initial, plan, time)
  const right = left + span
  function jump(m: number) {
    seek(m)
    if (m < left || m > right)
      page(Math.min(2880 - span, Math.floor(m / span) * span))
  }
  function manual(items: Track[]) {
    update({ ...cfg, manual: items, anchor: s })
  }
  function open(t: Track, i = -1) {
    select(i)
    edit({ ...t })
  }
  const invalid =
    draft &&
    (draft.end <= draft.start ||
      draft.start < 0 ||
      draft.start >= 2880 ||
      draft.end > 4320 ||
      draft.gain <= 0 ||
      draft.gain > 2880 ||
      plan.some((t, i) => i !== index && conflict(t, draft)))
  if (!live && !error) return <p>Loading nectar readings…</p>
  const missing = names.filter(
    (n) => cfg.levels[n] == null && s.levels[n] == null,
  )
  const next = plan
    .filter((t) => t.end > time && t.end <= 2880)
    .sort((a, b) => a.end - b.end)
  return (
    <div className="np">
      <section className="panel np-summary">
        <div className="np-toolbar">
          <h2>
            Nectar forecast <span>+{duration(time)}</span>
          </h2>
          <button onClick={() => toggle(!settings)} aria-expanded={settings}>
            <SlidersHorizontal size={15} />
            Plan settings
          </button>
        </div>
        <div className="np-rings">
          {names.map((name, i) => {
            const value = levels[i],
              future = next.find((t) => nectar(t.field) === i)
            return (
              <button
                key={name}
                onClick={() => future && jump(future.end)}
                disabled={!future}
                title={future ? 'Jump to next harvest' : 'No further harvest'}
              >
                <span
                  className={'nectar-ring ' + name.toLowerCase()}
                  style={{ '--percent': value / 14.4 + '%' } as CSSProperties}
                >
                  <img src={icon(i)} alt="" />
                </span>
                <span>{name}</span>
                <b>{(value / 14.4).toFixed(1)}%</b>
                <small>{duration(value)}</small>
              </button>
            )
          })}
        </div>
        <div className="np-caption">
          {s.at ? (
            <>
              Reading · {stamp(s.at)}{' '}
              {s.now - s.at > 4500 ? ' · Older reading' : ''}
            </>
          ) : (
            'No nectar reading'
          )}
          {Object.keys(cfg.levels).length > 0 ? ' · Custom levels' : ''}
          {missing.length > 0 ? ' · Missing levels start at 0%' : ''}
          {cfg.manual ? ' · Fixed plan' : ''}
        </div>
        {error && (
          <p role="alert">
            Readings unavailable. Using saved or estimated levels.
          </p>
        )}
        {volatile && (
          <p role="alert">
            Storage unavailable. Changes only last this session.
          </p>
        )}
        {settings && (
          <div className="np-settings">
            <h3>Starting nectar (%)</h3>
            <div>
              {names.map((n) => (
                <label key={n}>
                  {n}
                  <input
                    type="number"
                    min="0"
                    max="100"
                    placeholder={String(s.levels[n] ?? 0)}
                    value={cfg.levels[n] ?? ''}
                    onChange={(e) => {
                      const levels = { ...cfg.levels }
                      if (!e.target.value) delete levels[n]
                      else
                        levels[n] = Math.min(100, Math.max(0, +e.target.value))
                      update({ ...cfg, levels })
                    }}
                  />
                </label>
              ))}
            </div>
            <h3>Available for auto planning</h3>
            <div>
              {pots.map((p, i) => (
                <button
                  key={p}
                  aria-pressed={cfg.enabled.includes(i)}
                  onClick={() =>
                    update({
                      ...cfg,
                      enabled: cfg.enabled.includes(i)
                        ? cfg.enabled.filter((x) => x !== i)
                        : [...cfg.enabled, i],
                    })
                  }
                >
                  <img src={potIcon(i)} alt="" />
                  {p}
                </button>
              ))}
            </div>
            <p>
              Auto planning fills three slots using estimated growth and nectar
              bonuses. Recorded plantings take priority. A manual plan keeps its
              original reading. Turn auto planning on to rebuild from the latest
              reading.
            </p>
            <button
              onClick={() => update({ enabled: cfg.enabled, levels: {} })}
            >
              Use latest reading and replan
            </button>
          </div>
        )}
      </section>
      <section className="panel np-plan">
        <div className="np-toolbar">
          <button
            role="switch"
            aria-checked={!cfg.manual}
            onClick={() =>
              cfg.manual
                ? update({ levels: cfg.levels, enabled: cfg.enabled })
                : manual(plan)
            }
          >
            Auto Planters <i />
          </button>
          <button
            className="np-clear"
            onClick={() => manual([])}
            disabled={!plan.length}
          >
            <Trash2 size={14} />
            Clear schedule
          </button>
          {undo && (
            <button
              aria-label="Undo"
              onClick={() => {
                update(undo)
                remember(undefined)
              }}
            >
              <RotateCcw size={14} />
            </button>
          )}
          <div className="np-zoom">
            {[12, 24, 48].map((h) => (
              <button
                key={h}
                aria-pressed={span === h * 60}
                onClick={() => {
                  zoom(h * 60)
                  page(
                    Math.min(
                      2880 - h * 60,
                      Math.floor(time / (h * 60)) * h * 60,
                    ),
                  )
                }}
              >
                {h}h
              </button>
            ))}
          </div>
          <div className="np-nav">
            <button
              aria-label="Previous hours"
              disabled={!left}
              onClick={() => {
                page(left - span)
                seek(left - span)
              }}
            >
              <ChevronLeft size={16} />
            </button>
            {left / 60}h – {right / 60}h
            <button
              aria-label="Next hours"
              disabled={right === 2880}
              onClick={() => {
                page(right)
                seek(right)
              }}
            >
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
        <div
          className="np-grid"
          style={
            { '--pos': ((time - left) / span) * 100 + '%' } as CSSProperties
          }
        >
          <div className="np-axis">
            {Array.from({ length: 12 }, (_, i) => (
              <span key={i}>{(left + (i * span) / 12) / 60}h</span>
            ))}
          </div>
          {[0, 1, 2].map((row) => (
            <div key={row} className="np-lane">
              <button
                className="np-gap"
                aria-label={'Add planter to row ' + (row + 1)}
                onClick={(e) => {
                  const el = e.currentTarget.getBoundingClientRect()
                  const at = e.detail
                    ? left +
                      Math.floor(((e.clientX - el.left) / el.width) * span)
                    : time
                  open(track(row, 0, fields[0][0], Math.min(at, 2879)))
                }}
              >
                <Plus size={16} />
              </button>
              {plan.map((t, i) => {
                if (t.row !== row || t.start >= right || t.end <= left)
                  return null
                const a = Math.max(t.start, left),
                  b = Math.min(t.end, right),
                  n = nectar(t.field)
                const title =
                  pots[t.pot] +
                  ' · ' +
                  t.field +
                  ' · ' +
                  duration(t.start) +
                  ' – ' +
                  duration(t.end) +
                  ' · +' +
                  duration(t.gain) +
                  ' ' +
                  names[n]
                return (
                  <button
                    key={i}
                    className="np-block"
                    style={{
                      left: ((a - left) / span) * 100 + '%',
                      width: ((b - a) / span) * 100 + '%',
                      backgroundColor: colors[t.pot],
                      backgroundSize:
                        Math.max(0, Math.min(1, (time - a) / (b - a))) * 100 +
                        '% 100%',
                    }}
                    title={title}
                    aria-label={title}
                    onClick={() => open(t, i)}
                  >
                    <img src={icon(n)} alt="" />
                    <b>
                      {t.start < left ? '‹ ' : ''}
                      {pots[t.pot]}
                      {t.end > right ? ' ›' : ''}
                    </b>
                    <img src={potIcon(t.pot)} alt="" />
                    {t.reported && <i />}
                    <img src={'/fields/' + id(t.field) + '.png'} alt="" />
                  </button>
                )
              })}
            </div>
          ))}
          <div
            className="np-line"
            aria-hidden="true"
            onPointerDown={(e) =>
              e.currentTarget.setPointerCapture(e.pointerId)
            }
            onPointerMove={(e) => {
              if (!e.currentTarget.hasPointerCapture(e.pointerId)) return
              const box = e.currentTarget.parentElement!.getBoundingClientRect()
              seek(
                left +
                  Math.round(
                    span *
                      Math.min(
                        1,
                        Math.max(0, (e.clientX - box.left) / box.width),
                      ),
                  ),
              )
            }}
          />
          <input
            className="np-cursor"
            type="range"
            min={left}
            max={right}
            step={1}
            value={time}
            aria-label="Forecast cursor"
            aria-valuetext={duration(time)}
            onChange={(e) => seek(+e.target.value)}
          />
        </div>
        <div className="np-toolbar np-bottom">
          <button onClick={() => jump(0)}>Start</button>
          <input
            aria-label="Forecast time"
            type="range"
            min="0"
            max="2880"
            value={time}
            onChange={(e) => jump(+e.target.value)}
          />
          <b>48h</b>
        </div>
        <p>
          Drag the red marker or slider. Select a planter to edit it or an empty
          space to add one. Green dots mark recorded plantings.
        </p>
      </section>
      <section className="panel np-next">
        <h2>Upcoming harvests</h2>
        {next.slice(0, 5).map((t, i) => {
          const n = nectar(t.field)
          return (
            <button key={i} onClick={() => jump(t.end)}>
              <img src={potIcon(t.pot)} alt="" />
              <strong>{pots[t.pot]}</strong>
              <span>{t.field}</span>
              <img src={icon(n)} alt={names[n]} />
              <b>+{duration(t.gain)}</b>
              <span>in {duration(t.end - time)}</span>
              <ChevronRight size={15} />
            </button>
          )
        })}
        {!next.length && <p>No more harvests in this window.</p>}
        <p>
          Local simulation only. Nectar decreases during active play and is
          added at harvest, capped at 24h. Gains shown before the cap. Growth
          boosts, field degradation and delayed harvests can change the result.
          This does not change Revolution.
        </p>
      </section>
      {draft && (
        <dialog ref={dialog} onCancel={() => edit(undefined)}>
          <h2>{index < 0 ? 'Add planter' : 'Edit planter'}</h2>
          <label>
            Planter
            <select
              value={draft.pot}
              onChange={(e) =>
                edit(
                  track(draft.row, +e.target.value, draft.field, draft.start),
                )
              }
            >
              {pots.map((p, i) => (
                <option key={p} value={i}>
                  {p}
                </option>
              ))}
            </select>
          </label>
          <label>
            Field · {names[nectar(draft.field)]}
            <select
              value={draft.field}
              onChange={(e) =>
                edit(track(draft.row, draft.pot, e.target.value, draft.start))
              }
            >
              {fields.flat().map((f) => (
                <option key={f}>{f}</option>
              ))}
            </select>
          </label>
          {(['start', 'end', 'gain'] as const).map((k, i) => (
            <label key={k}>
              {['Start', 'Harvest', 'Nectar gain'][i]} · {duration(draft[k])}
              <input
                type="number"
                min="0"
                step="1"
                value={draft[k]}
                onChange={(e) => {
                  const value = Math.round(+e.target.value)
                  const next = { ...draft, [k]: value }
                  if (k === 'start') next.end += value - draft.start
                  if (k === 'end' && !draft.reported) {
                    const full = track(
                      draft.row,
                      draft.pot,
                      draft.field,
                      draft.start,
                    )
                    next.gain = Math.round(
                      full.gain *
                        Math.min(
                          1,
                          Math.max(
                            0,
                            (value - draft.start) / (full.end - draft.start),
                          ),
                        ),
                    )
                  }
                  edit(next)
                }}
              />
            </label>
          ))}
          <p>
            {invalid
              ? 'Check timing, nectar gain and overlapping rows, planters or fields.'
              : 'Enter minutes from the start and minutes of nectar gained. Saving switches to a manual plan.'}
          </p>
          <div className="np-toolbar">
            {index >= 0 && (
              <button
                className="np-clear"
                onClick={() => {
                  manual(plan.filter((_, i) => i !== index))
                  edit(undefined)
                }}
              >
                Remove
              </button>
            )}
            <button onClick={() => edit(undefined)}>Cancel</button>
            <button
              disabled={!!invalid}
              aria-pressed="true"
              onClick={() => {
                manual([
                  ...plan.filter((_, i) => i !== index),
                  { ...draft, reported: false },
                ])
                edit(undefined)
              }}
            >
              Save
            </button>
          </div>
        </dialog>
      )}
    </div>
  )
}
