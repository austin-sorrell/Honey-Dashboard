'use client'
import { useState, useEffect, useMemo, useRef, type CSSProperties } from 'react'
import { ChevronLeft, ChevronRight, Monitor, RefreshCw, X } from 'lucide-react'
import {
  names,
  colors,
  pots,
  displayName,
  history,
  potIcon,
  fieldIcon,
  type Planter,
  type Snapshot,
} from './nectarPlan'
import { stamp, clock, type Scope } from './model'

const hour = 3600
const duration = (value: number) => {
  const min = Math.round(value * 14.4)
  return Math.floor(min / 60) + 'h ' + String(min % 60).padStart(2, '0') + 'm'
}

function Studio({ account }: { account: Scope }) {
  const [view, setView] = useState<{ url: string; ts: number }>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(
    () => () => {
      if (view) URL.revokeObjectURL(view.url)
    },
    [view],
  )
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])
  async function capture() {
    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setError('')
    try {
      const res = await fetch('/api/commands/' + account + '/planter-view', {
        method: 'POST',
        headers: { 'X-Dashboard-Command': '1' },
        signal: controller.signal,
      })
      if (!res.ok) throw Error((await res.json()).detail)
      if (!res.headers.get('content-type')?.startsWith('image/png'))
        throw Error()
      const blob = await res.blob()
      if (!controller.signal.aborted)
        setView({ url: URL.createObjectURL(blob), ts: Date.now() / 1000 })
    } catch (e) {
      setError(
        e instanceof Error && e.message
          ? e.message
          : 'Could not read Planters. Check the linked desktop.',
      )
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="panel np-studio">
      <div className="np-toolbar">
        <div>
          <h2>
            <Monitor size={17} />
            Revolution schedule
          </h2>
          <p>
            {view
              ? 'Planters snapshot · ' + stamp(view.ts)
              : 'Open Planters in Revolution on the linked desktop to capture its visible schedule, cursor and rings.'}
          </p>
        </div>
        <div className="np-tools">
          <button className="np-primary" onClick={capture} disabled={busy}>
            <RefreshCw size={14} />
            {busy
              ? 'Reading…'
              : view
                ? 'Refresh snapshot'
                : 'Read Planters tab'}
          </button>
          {view && (
            <button
              aria-label="Close snapshot"
              onClick={() => setView(undefined)}
            >
              <X size={16} />
            </button>
          )}
        </div>
      </div>
      {error && (
        <p role="alert">
          {error}
          {view ? ' Showing the previous snapshot.' : ''}
        </p>
      )}
      {view && (
        <div className="np-frame">
          <img src={view.url} alt="Revolution Planters tab at capture time" />
        </div>
      )}
    </section>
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
  seek,
}: {
  data: Snapshot
  at: number
  seek: (ts: number | null) => void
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
  const ticks = Array.from({ length: 6 }, (_, i) => left + (span * i) / 6)
  const rows = lanes
    .map((row) =>
      row.filter((run) => run[0].ts <= right && run[run.length - 1].ts >= left),
    )
    .filter((row) => row.length)
  return (
    <section className="panel np-plan">
      <div className="np-toolbar">
        <h2>Recorded history</h2>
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
          <button
            aria-label="Later hours"
            disabled={!offset}
            onClick={() => page(offset - hours)}
          >
            <ChevronRight size={15} />
          </button>
        </div>
      </div>
      <div className="np-range">
        <small>{stamp(left)}</small>
        <strong>{at === data.now ? 'Latest' : stamp(at)}</strong>
        <small>{stamp(right)}</small>
      </div>
      <div className="np-grid">
        <div className="np-axis">
          {ticks.map((t) => (
            <span key={t}>{clock(t)}</span>
          ))}
        </div>
        <div className="np-lane np-samples">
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
          {!readings.some(visible) && (
            <span>No nectar readings in this interval</span>
          )}
        </div>
        {rows.map((row) => {
          const pot = row[0][0],
            color = colors[pots.indexOf(displayName(pot))] || '#44546a'
          return (
            <div key={pot.name} className="np-lane">
              <span className="np-pot" title={displayName(pot)}>
                {potIcon(pot) && <img src={potIcon(pot)} alt="" />}
                {displayName(pot)}
              </span>
              {row.map((run, i) => {
                const first = run[0],
                  last = run[run.length - 1]
                const begin = Math.max(left, first.ts),
                  end = Math.min(right, last.ts)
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
                        {end - begin > span * 0.14 && (
                          <b>{last.field || displayName(last)}</b>
                        )}
                      </div>
                    )}
                    {run
                      .filter((e) => visible(e.ts))
                      .map((e, j) => (
                        <button
                          className={'np-pin ' + e.action}
                          key={j}
                          aria-label={details(e)}
                          title={details(e)}
                          style={{ left: mark(e.ts) }}
                          onClick={() => jump(e.ts)}
                        />
                      ))}
                  </div>
                )
              })}
            </div>
          )
        })}
        {!rows.length && (
          <div className="np-lane np-samples">
            <span>No planter events in this interval</span>
          </div>
        )}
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
    </section>
  )
}
export default function Nectars({ account }: { account: Scope }) {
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
  const samples = data.samples.filter((s) => s.ts <= at)
  const events = data.events.filter((e) => e.ts <= at).reverse()
  return (
    <div className="np">
      <section className="panel np-summary">
        <div className="np-toolbar">
          <h2>Nectar readings</h2>
          <small>
            {at === data.now ? 'Last checked' : 'Through'} · {stamp(at)}
          </small>
        </div>
        {error && (
          <p role="alert">Refresh failed. Showing the last successful check.</p>
        )}
        <div className="np-rings">
          {names.map((name) => {
            const sample = samples.findLast((s) => s.name === name)
            const old = sample && at - sample.ts > 4500
            return (
              <div
                key={name}
                title={
                  sample
                    ? sample.source + ' · ' + stamp(sample.ts)
                    : 'No reading'
                }
                className={sample ? '' : 'np-missing'}
              >
                <span
                  className={'nectar-ring ' + name.toLowerCase()}
                  style={
                    { '--percent': (sample?.value ?? 0) + '%' } as CSSProperties
                  }
                >
                  <img src={'/effects/' + name.toLowerCase() + '.png'} alt="" />
                </span>
                <span>{name}</span>
                <b>{sample ? sample.value + '%' : '—'}</b>
                <small>{sample ? duration(sample.value) : 'No reading'}</small>
                {sample && (
                  <small className={old ? 'np-old' : ''}>
                    {stamp(sample.ts)}
                  </small>
                )}
              </div>
            )
          })}
        </div>
        <div className="np-caption">
          {samples.length
            ? 'Drag the marker to replay readings. Durations use the 24h nectar cap.'
            : data.samples.length
              ? 'Move the marker forward to see later readings.'
              : 'No nectar percentages in the last 48 hours. Check hourly reports for this account in Macro Accounts.'}
        </div>
      </section>
      <Studio account={account} />
      <Timeline data={data} at={at} seek={seek} />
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
