'use client'
import { useState, useEffect, useMemo, type CSSProperties } from 'react'
import { ChevronLeft, ChevronRight, Sprout } from 'lucide-react'
import {
  names,
  colors,
  pots,
  displayName,
  history,
  potIcon,
  fieldIcon,
  nectarIcon,
  type Planter,
  type Snapshot,
} from './nectarPlan'
import { stamp, clock, type Scope } from './model'

const hour = 3600
const duration = (value: number) => {
  const min = Math.round(value * 14.4)
  return Math.floor(min / 60) + 'h ' + String(min % 60).padStart(2, '0') + 'm'
}

type Schedule = {
  version: string
  seen: number
  recent: boolean
  timeline: string
  meters: string
}

function useSchedule(account: Scope) {
  const [view, setView] = useState<Schedule>()
  useEffect(() => {
    if (account === 'all') return
    const ctl = new AbortController()
    let version = '',
      busy = false
    async function refresh() {
      if (document.hidden || busy) return
      busy = true
      try {
        const response = await fetch(
          '/api/nectars/' + account + '/schedule?version=' + version,
          { signal: ctl.signal, cache: 'no-store' },
        )
        if (response.status === 401 || response.status === 403) {
          version = ''
          setView(undefined)
          return
        }
        if (!response.ok) throw Error()
        const next = await response.json()
        if (ctl.signal.aborted) return
        version = next?.version ?? ''
        setView((old) => (next ? { ...old, ...next } : undefined))
      } catch {
        if (!ctl.signal.aborted)
          setView((old) => old && { ...old, recent: false })
      } finally {
        busy = false
      }
    }
    refresh()
    const timer = setInterval(refresh, 10000)
    document.addEventListener('visibilitychange', refresh)
    return () => {
      ctl.abort()
      clearInterval(timer)
      document.removeEventListener('visibilitychange', refresh)
    }
  }, [account])
  return view
}
const png = (value: string) => 'data:image/png;base64,' + value

function Meters({
  data,
  at,
  view,
}: {
  data: Snapshot
  at: number
  view?: Schedule
}) {
  const levels = names.map((name) =>
    data.samples.findLast((s) => s.ts <= at && s.name === name),
  )
  return (
    <aside className="np-meters">
      {view ? (
        <img
          className="np-native-rings"
          src={png(view.meters)}
          alt="Revolution clock and nectar rings"
        />
      ) : (
        <div className="np-rings">
          {[0, 1, 3, 2, 4].map((i) => {
            const name = names[i],
              value = levels[i]?.value
            return (
              <span
                key={name}
                className={
                  'nectar-ring ' +
                  name.toLowerCase() +
                  (value == null ? ' np-missing' : '')
                }
                style={{ '--percent': (value ?? 0) + '%' } as CSSProperties}
                title={
                  name + (value == null ? ' · No reading' : ' · ' + value + '%')
                }
              >
                <img
                  src={'/effects/' + name.toLowerCase() + '.png'}
                  alt={name}
                />
              </span>
            )
          })}
        </div>
      )}
      <div className="np-levels">
        <small>
          {view
            ? 'Latest reports'
            : at === data.now
              ? 'Latest readings'
              : 'Readings through ' + clock(at)}
        </small>
        {names.map((name, i) => {
          const sample = levels[i]
          return (
            <div
              key={name}
              className="np-level"
              title={
                sample ? sample.source + ' · ' + stamp(sample.ts) : 'No reading'
              }
            >
              <img src={'/effects/' + name.toLowerCase() + '.png'} alt="" />
              <span>
                {name}
                <small
                  className={sample && at - sample.ts > 4500 ? 'np-old' : ''}
                >
                  {sample ? stamp(sample.ts) : 'No reading'}
                </small>
              </span>
              <b>
                {sample ? sample.value + '%' : '—'}
                {sample && <small>{duration(sample.value)}</small>}
              </b>
            </div>
          )
        })}
      </div>
    </aside>
  )
}

function details(p: Planter) {
  return [
    displayName(p),
    p.field,
    p.progress != null ? p.progress + '% growth' : p.action,
    stamp(p.ts),
  ]
    .filter(Boolean)
    .join(' · ')
}
function Timeline({
  data,
  at,
  seek: setTime,
  view,
  choose,
  showHistory,
}: {
  data: Snapshot
  at: number
  seek: (ts: number | null) => void
  view?: Schedule
  choose: (history: boolean) => void
  showHistory: boolean
}) {
  const [hours, zoom] = useState(12)
  const [pageOffset, move] = useState(0)
  const ageHours = (data.now - at) / hour
  const offset =
    ageHours < pageOffset || ageHours > pageOffset + hours
      ? Math.min(48 - hours, Math.floor(ageHours / hours) * hours)
      : pageOffset
  const span = hours * hour
  const right = data.now - offset * hour
  const left = right - span
  const mark = (t: number) => ((t - left) / span) * 100 + '%'
  const visible = (t: number) => t >= left && t <= right
  const lanes = useMemo(() => history(data.events), [data.events])
  const readings = useMemo(
    () => [...new Set(data.samples.map((s) => s.ts))],
    [data.samples],
  )
  const times = useMemo(
    () =>
      [...new Set([...readings, ...data.events.map((e) => e.ts)])].sort(
        (a, b) => a - b,
      ),
    [data, readings],
  )
  function seek(t: number | null) {
    choose(true)
    setTime(t)
  }
  function jump(t: number | null, h = hours) {
    seek(t)
    const age = t === null ? 0 : (data.now - t) / hour
    move(Math.min(48 - h, Math.max(0, (Math.ceil(age / h) - 1) * h)))
  }
  function page(next: number) {
    move(next)
    seek(next === 0 ? null : data.now - next * hour)
  }
  const prev = times.filter((t) => t < at).at(-1)
  const next = times.find((t) => t > at)
  const ticks = Array.from({ length: 12 }, (_, i) => left + (span * i) / 12)
  const rows = lanes
    .map((row) =>
      row.filter((run) => run[0].ts <= right && run[run.length - 1].ts >= left),
    )
    .filter((row, i) => i < 3 || row.length)
  return (
    <section className="panel np-plan">
      <div className="np-toolbar">
        <h2>
          <Sprout size={17} />
          Planters
        </h2>
        {view ? (
          <div className="np-switch">
            <button
              aria-pressed={!showHistory}
              onClick={() => {
                setTime(null)
                choose(false)
              }}
            >
              Schedule
            </button>
            <button aria-pressed={showHistory} onClick={() => choose(true)}>
              History
            </button>
          </div>
        ) : (
          <small>Recorded history</small>
        )}
        {showHistory ? (
          <>
            <div className="np-tools">
              {[12, 24, 48].map((h) => (
                <button
                  key={h}
                  aria-pressed={hours === h}
                  onClick={() => {
                    zoom(h)
                    jump(at === data.now ? null : at, h)
                  }}
                >
                  {h}h
                </button>
              ))}
              <button
                aria-label="Earlier hours"
                disabled={offset + hours >= 48}
                onClick={() => page(offset + hours)}
              >
                <ChevronLeft size={15} />
              </button>
              <small className="np-hours">
                {offset + hours}h – {offset ? offset + 'h' : 'now'}
              </small>
              <button
                aria-label="Later hours"
                disabled={!offset}
                onClick={() => page(offset - hours)}
              >
                <ChevronRight size={15} />
              </button>
            </div>
          </>
        ) : (
          view && (
            <small className={'np-sync' + (view.recent ? ' recent' : '')}>
              {view.recent ? 'Synced' : 'Last seen'} · {stamp(view.seen)}
            </small>
          )
        )}
      </div>
      <div className="np-body">
        <div className="np-chart">
          {!showHistory && view ? (
            <img
              src={png(view.timeline)}
              className="np-native"
              alt="Revolution planter schedule and cursor"
            />
          ) : (
            <>
              <div className="np-range">
                <small>{stamp(left)}</small>
                <strong>{at === data.now ? 'Latest' : stamp(at)}</strong>
                <small>{stamp(right)}</small>
              </div>
              <div className="np-grid">
                <div className="np-axis">
                  {ticks.map((t) => (
                    <span key={t} title={stamp(t)}>
                      −{(data.now - t) / hour}h
                    </span>
                  ))}
                </div>
                {rows.map((row, lane) => (
                  <div key={lane} className="np-lane">
                    {!lane && !rows.some((r) => r.length) && (
                      <div className="np-empty">
                        No planter events in this interval
                      </div>
                    )}
                    {row.map((run, i) => {
                      const first = run[0],
                        last = run[run.length - 1]
                      const begin = Math.max(left, first.ts),
                        end = Math.min(right, last.ts)
                      const pot = displayName(first)
                      const color = colors[pots.indexOf(pot)] || '#44546a'
                      const field = last.field || first.field
                      const nectar = nectarIcon(field)
                      return (
                        <div key={i}>
                          {end > begin && (
                            <div
                              className="np-block"
                              style={{
                                left: mark(begin),
                                width: ((end - begin) / span) * 100 + '%',
                                backgroundColor: color,
                              }}
                            >
                              <b>
                                {first.ts < left ? '‹ ' : ''}
                                {pot}
                                {last.ts > right ? ' ›' : ''}
                              </b>
                              {potIcon(first) && (
                                <img
                                  src={potIcon(first)}
                                  className="np-pot-icon"
                                  alt=""
                                />
                              )}
                              {fieldIcon(field) && (
                                <img
                                  src={fieldIcon(field)}
                                  className="np-field-icon"
                                  alt={field}
                                />
                              )}
                              {nectar && (
                                <img
                                  className="np-effect"
                                  src={nectar}
                                  alt=""
                                />
                              )}
                              {first.action === 'Planted' && <i />}
                            </div>
                          )}
                          {run
                            .filter((e) => visible(e.ts))
                            .map((e, j) => (
                              <button
                                className={
                                  'np-pin ' +
                                  e.action +
                                  (run.length === 1 ? ' single' : '')
                                }
                                key={j}
                                aria-label={details(e)}
                                title={details(e)}
                                style={{ left: mark(e.ts) }}
                                onClick={() => jump(e.ts)}
                              >
                                {run.length === 1 && potIcon(e) && (
                                  <img src={potIcon(e)} alt="" />
                                )}
                              </button>
                            ))}
                        </div>
                      )
                    })}
                  </div>
                ))}
                <div className="np-samples">
                  {readings.filter(visible).map((t) => (
                    <button
                      className="np-dot"
                      title={'Nectar reading · ' + stamp(t)}
                      key={t}
                      style={{ left: mark(t) }}
                      onClick={() => jump(t)}
                      aria-label={'Nectar reading ' + stamp(t)}
                    />
                  ))}
                </div>
                {visible(at) && (
                  <div
                    className="np-line"
                    style={{ '--pos': mark(at) } as CSSProperties}
                  />
                )}
                <input
                  className="np-cursor"
                  aria-label="History marker"
                  type="range"
                  min={left}
                  max={right}
                  value={at}
                  aria-valuetext={stamp(at)}
                  onChange={(e) =>
                    seek(+e.target.value === right ? null : +e.target.value)
                  }
                />
              </div>
              <div className="np-bottom">
                <button
                  aria-label="Previous observation"
                  disabled={prev == null}
                  onClick={() => prev != null && jump(prev)}
                >
                  <ChevronLeft size={14} />
                </button>
                <input
                  aria-label="48 hour history"
                  type="range"
                  min={data.now - 48 * hour}
                  max={data.now}
                  value={at}
                  aria-valuetext={stamp(at)}
                  onChange={(e) =>
                    jump(+e.target.value === data.now ? null : +e.target.value)
                  }
                />
                <button
                  aria-label="Next observation"
                  disabled={at === data.now}
                  onClick={() => jump(next ?? null)}
                >
                  <ChevronRight size={14} />
                </button>
                <button onClick={() => jump(null)} disabled={at === data.now}>
                  Latest
                </button>
              </div>
              <p className="np-key">
                <span>Reading</span>
                <span>Planted</span>
                <span>Growth or report</span>
                <span>Harvested</span>
              </p>
            </>
          )}
        </div>
        <Meters data={data} at={at} view={showHistory ? undefined : view} />
      </div>
    </section>
  )
}
export default function Nectars({ account }: { account: Scope }) {
  const view = useSchedule(account)
  const [historyMode, choose] = useState(false)
  const showHistory = historyMode || !view
  const [data, load] = useState<Snapshot>()
  const [error, warn] = useState(false)
  const [time, seek] = useState<number | null>(null)
  useEffect(() => {
    if (account === 'all') return
    const ctl = new AbortController()
    let busy = false
    async function refresh() {
      if (document.hidden || busy) return
      busy = true
      try {
        const r = await fetch('/api/nectars?account=' + account, {
          signal: ctl.signal,
          cache: 'no-store',
        })
        if (!r.ok) throw Error()
        const s = await r.json()
        if (!Array.isArray(s.samples) || !Array.isArray(s.events)) throw Error()
        if (!ctl.signal.aborted) {
          load(s)
          warn(false)
        }
      } catch {
        if (!ctl.signal.aborted) warn(true)
      } finally {
        busy = false
      }
    }
    refresh()
    const timer = setInterval(refresh, 30000)
    document.addEventListener('visibilitychange', refresh)
    return () => {
      ctl.abort()
      clearInterval(timer)
      document.removeEventListener('visibilitychange', refresh)
    }
  }, [account])
  if (account === 'all')
    return (
      <div className="panel">Choose a macro account to see its nectars.</div>
    )
  if (!data)
    return (
      <div className="panel">
        {error
          ? 'Could not load readings. Retrying…'
          : 'Loading nectar readings…'}
      </div>
    )
  const at =
    time == null
      ? data.now
      : Math.min(data.now, Math.max(data.now - hour * 48, time))
  const events = data.events.filter((e) => e.ts <= at).reverse()
  return (
    <div className="np">
      {error && (
        <p role="alert">Refresh failed. Showing the last successful check.</p>
      )}
      <Timeline
        data={data}
        at={at}
        seek={seek}
        view={view}
        showHistory={showHistory}
        choose={choose}
      />
      <section className="panel np-next">
        <div className="np-toolbar">
          <h2>Planter activity</h2>
          <small>Through {stamp(at)}</small>
        </div>
        {!events.length && (
          <p>No plantings, growth checks or harvests recorded by this time.</p>
        )}
        {events.slice(0, 12).map((e, i) => (
          <div key={i} className="np-event">
            <strong>
              {potIcon(e) && <img src={potIcon(e)} alt="" />}
              {displayName(e)}
            </strong>
            <span>
              {fieldIcon(e.field) && <img src={fieldIcon(e.field)} alt="" />}
              {e.field || 'Field unknown'}
            </span>
            <span>
              {e.progress != null ? e.progress + '% growth' : e.action}
              {e.harvest ? ' · Scheduled for ' + stamp(e.harvest) : ''}
            </span>
            <small>{stamp(e.ts)}</small>
          </div>
        ))}
      </section>
    </div>
  )
}
