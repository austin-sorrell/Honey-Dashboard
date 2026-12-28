'use client'
import { useEffect, useRef, useState } from 'react'
import { Account, compact, stamp } from './model'
import { useId, useMemo } from 'react'
type Point = [number, number, string]
type Feed = {
  now: number
  state: string
  metrics: { task?: string; balance?: number }
  frame: { version: number } | null
  series: Record<string, Point[]>
  logs: { id: number; ts: number; summary: string }[]
  report: { ts?: number; nectars?: Record<string, number> }
}
const effects = {
  boost: 'Boost',
  focus: 'Focus',
  haste: 'Haste',
  inspire: 'Inspire',
  bloat: 'Bubble Bloat',
  guiding: 'Guiding Star',
  balloonaura: 'Balloon Aura',
  festivemark: 'Festive Mark',
  pollenmark: 'Pollen Mark',
  honeymark: 'Honey Mark',
  melody: 'Melody',
  bear: 'Bear Morph',
  babylove: 'Baby Love',
  tideblessing: 'Tide Blessing',
  clock: 'Wealth Clock',
  blessing: 'Balloon Blessing',
  mondo: 'Mondo Chick',
  bombcombo: 'Bomb Combo',
}
const phases: Record<string, string> = {
  Gathering: '#97dc99',
  Converting: '#e5bc62',
  Travelling: '#84b7cf',
  Other: '#999aa4',
}
const fmt = (t: number) =>
  new Date(t * 1000).toLocaleTimeString('en-GB', { timeZone: 'Etc/GMT+5' })
function Token({
  id,
  name,
  value,
}: {
  id: string
  name: string
  value?: string
}) {
  const [spin, turn] = useState(false)
  return (
    <span
      onPointerEnter={() => turn(true)}
      onPointerLeave={e => turn(e.currentTarget.matches(":focus-visible"))}
      onFocus={() => turn(true)}
      onBlur={e=>turn(e.currentTarget.matches(":hover"))}
      className="lm-token"
      title={name + (value ? ' · ' + value : ' · No recent reading')}
      tabIndex={0}
      aria-label={name + ' ' + (value ?? 'unavailable')}
    >
      <span className="lm-coin">
        <img
          alt=""
          src={'/effects/' + id + '.png'}
          style={{ opacity: value || spin ? 1 : 0.55 }}
        />
        {spin && (
          <>
            <img alt="" src={'/effects/' + id + '.png'} />
            {Array.from({ length: 32 }, (_, i) => (
              <i
                key={i}
                style={{
                  transform:
                    'rotateZ(' +
                    i * 11.25 +
                    'deg) translateY(var(--radius)) rotateX(-90deg)',
                  background:
                    'linear-gradient(to bottom,#e4e5e7, hsl(213 9% ' +
                    (48 + 23 * Math.cos(i * 0.47)) +
                    '%), #b1b5be)',
                }}
              />
            ))}
          </>
        )}
      </span>
      {value && <strong>{value}</strong>}
    </span>
  )
}
function Plot({
  points = [],
  now,
  kind,
}: {
  points?: Point[]
  now: number
  kind: string
}) {
  const uid = useId().replaceAll(':', '')
  const [hover, set] = useState<number | null>(null)
  const large = kind === 'honey' || kind === 'pollen'
  const max = kind === 'pollen' ? 100 : Math.max(1, ...points.map((p) => p[1]))
  const x = (p: Point) => 1000 * (1 - (now - p[0]) / 3600),
    y = (p: Point) => 98 - (95 * p[1]) / max
  const nearest =
    hover == null
      ? null
      : points.reduce<Point | null>(
          (a, p) =>
            !a || Math.abs(x(p) - hover) < Math.abs(x(a) - hover) ? p : a,
          null,
        )
  const color = (p: Point) =>
    kind === 'honey'
      ? (phases[p[2]] ?? phases.Other)
      : kind === 'pollen'
        ? '#80d490'
        : '#84bbc6'
  const paths = useMemo(() => {
    const runs: {
      color: string
      path: string
      first: number
      last: number
      top: number
      single: boolean
    }[] = []
    points.forEach((p, i) => {
      const prev = points[i - 1],
        last = runs.at(-1)
      const join =
        prev &&
        p[0] - prev[0] <= 90 &&
        p[2] !== 'Hourly report' &&
        prev[2] !== 'Hourly report'
      if (join && last && last.color === color(p)) {
        last.path += ' L' + x(p) + ' ' + y(p)
        last.last = x(p)
        last.single = false
      } else {
        const first = join ? prev : p
        runs.push({
          color: color(p),
          path: 'M' + x(first) + ' ' + y(first) + ' L' + x(p) + ' ' + y(p),
          first: x(first),
          last: x(p),
          top: y(p),
          single: !join,
        })
      }
    })
    return runs.map((run, i) =>
      run.single ? (
        <line
          key={i}
          x1={run.first}
          x2={run.first}
          y1={run.top}
          y2={run.top + 0.1}
          stroke={run.color}
          strokeLinecap="round"
          strokeWidth="5"
          vectorEffect="non-scaling-stroke"
        />
      ) : (
        <g key={i}>
          <path
            fill={'url(#' + uid + run.color.slice(1) + ')'}
            d={run.path + ' V100 H' + run.first + ' Z'}
          />
          <path
            fill="none"
            d={run.path}
            stroke={run.color}
            strokeWidth="1.8"
            strokeLinejoin="round"
            vectorEffect="non-scaling-stroke"
          />
        </g>
      ),
    )
  }, [points, kind, now, max, uid])
  return (
    <div
      className={'lm-plot ' + (large ? 'lm-big' : '')}
      onPointerLeave={() => set(null)}
      onPointerMove={(e) => {
        const r = e.currentTarget.getBoundingClientRect()
        set(((e.clientX - r.left) * 1000) / r.width)
      }}
    >
      {large &&
        [0, 1, 2, 3, 4].map((i) => (
          <small key={i} style={{ top: i * 24 + '%' }}>
            {compact((max * (4 - i)) / 4, 1)}
          </small>
        ))}
      <svg
        viewBox="0 0 1000 100"
        preserveAspectRatio="none"
        aria-label={kind + ' over the last hour'}
      >
        <defs>
          {[...Object.values(phases), '#80d490', '#84bbc6'].map((c) => (
            <linearGradient
              key={c}
              gradientUnits="userSpaceOnUse"
              id={uid + c.slice(1)}
              x1="0"
              x2="0"
              y1="0"
              y2="100"
            >
              <stop stopColor={c} stopOpacity=".56" />
              <stop offset=".65" stopColor={c} stopOpacity=".22" />
              <stop offset="1" stopColor={c} stopOpacity=".035" />
            </linearGradient>
          ))}
        </defs>
        {paths}
      </svg>
      {large && (
        <footer>
          {[6, 5, 4, 3, 2, 1, 0].map((i) => (
            <span key={i}>{fmt(now - 600 * i).slice(0, 5)}</span>
          ))}
        </footer>
      )}
      {!points.length && large && <em>{kind === 'pollen' ? 'No pollen readings this hour. Keep the in-game meter visible.' : 'Waiting for honey samples'}</em>}
      {nearest && (
        <>
          <div className="lm-rule" style={{ left: x(nearest) / 10 + '%' }}>
            <i style={{ top: y(nearest) + '%', background: color(nearest) }} />
          </div>
          <output
            style={{
              left:
                'clamp(min(74px, 50%), ' +
                x(nearest) / 10 +
                '%, max(50%, 100% - 74px))',
              top: large ? (y(nearest) < 48 ? '75%' : '25%') : '50%',
            }}
          >
            <b>
              {nearest[2] === 'Meter estimate' && '≈'}
              {kind === 'honey' && Math.abs(nearest[1]) >= 1000
                ? compact(nearest[1])
                : nearest[1].toLocaleString('en-US', { maximumFractionDigits: 2 })}
              {kind === 'pollen' ? '%' : kind === 'honey' ? ' / s' : '×'}
            </b>
            <span>
              {fmt(nearest[0])} · {nearest[2]}
            </span>
          </output>
        </>
      )}
    </div>
  )
}
function Logs({ items }: { items: Feed['logs'] }) {
  const list = useRef<HTMLDivElement>(null),
    follow = useRef(true)
  useEffect(() => {
    const el = list.current
    if (el && follow.current) el.scrollTop = el.scrollHeight
  }, [items.at(-1)?.id])
  return (
    <aside>
      <b>Logs</b>
      <div
        ref={list}
        onScroll={(e) => {
          const el = e.currentTarget
          follow.current = el.scrollHeight - el.clientHeight - el.scrollTop < 32
        }}
      >
        {!items.length && <small>Waiting for activity</small>}
        {items.map((l) => (
          <p
            key={l.id}
            style={{
              borderLeftColor: /error|disconnect|died|failed/i.test(l.summary)
                ? '#e57575'
                : /collected|finished|completed|harvested/i.test(l.summary)
                  ? '#76d899'
                  : /gather|travel|plant|convert/i.test(l.summary)
                    ? '#77b8e9'
                    : 'var(--muted)',
            }}
          >
            [{fmt(l.ts)}] {l.summary}
          </p>
        ))}
      </div>
    </aside>
  )
}
export function Live({ account }: { account: Account }) {
  const [data, set] = useState<Feed>(),
    [error, fail] = useState(false)
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>,
      cancel = false
    const c = new AbortController()
    let idle=false
    async function poll() {
      try {
        if (!document.hidden) {
          const r = await fetch('/api/monitor/' + account, {
            cache: 'no-store',
            signal: c.signal,
          })
          if (!r.ok) throw Error()
          const result = await r.json()
          if (!cancel) {
            idle=result.state!=="Running"
            set(result)
            fail(false)
          }
        }
      } catch {
        if (!cancel) fail(true)
      }
      if (!cancel) timer = setTimeout(poll, idle ? 10000 : 2000)
    }
    poll()
    return () => {
      cancel = true
      c.abort()
      clearTimeout(timer)
    }
  }, [account])
  if (!data)
    return <p>{error ? 'Connection lost. Retrying…' : 'Connecting…'}</p>
  const { series, now, metrics, report, frame } = data
  const current = (id: string) => {
    const p = series[id]?.at(-1)
    if (id === 'pollen' && p?.[2] === 'Meter estimate') return undefined
    return p && now - p[0] <= 90 ? p[1] : undefined
  }
  const running = data.state === 'Running' && !error
  function row(id: string, name: string) {
    const val = current(id)
    return (
      <div className="lm-lane" key={id}>
        <Token
          id={id}
          name={name}
          value={val == null ? undefined : val + '×'}
        />
        {id === 'popstar' && <span>{name}</span>}
        <Plot now={now} points={series[id]} kind={id} />
      </div>
    )
  }
  return (
    <div className="lm">
      <section className="lm-status">
        <div>
          <b data-on={running}>{error ? 'Reconnecting' : data.state}</b>
          <span title={metrics.task}>{metrics.task}</span>
        </div>
        <div className="lm-bars">
          <div>
            <span>Honey</span>
            <strong>
              {compact(metrics.balance).replace(/\.00(?=[KMBTQ])/, '')}
            </strong>
          </div>
          <div>
            <span>Pollen</span>
            <strong
              style={{
                backgroundImage:
                  'linear-gradient(90deg, #389b55 ' +
                  (current('pollen') ?? 0) +
                  '%, transparent 0)',
              }}
            >
              {current('pollen') != null ? (
                current('pollen') + '%'
              ) : frame && running ? (
                <span className="lm-crop">
                  <img
                    alt="Pollen reading"
                    src={'/api/honey-frame/' + account + '?v=' + frame.version}
                  />
                </span>
              ) : (
                '—'
              )}
            </strong>
          </div>
        </div>
        <div>
          {[
            'Comforting',
            'Motivating',
            'Satisfying',
            'Refreshing',
            'Invigorating',
          ].map((n, i) => {
            const v = report.nectars?.[n]
            return (
              <span
                className="lm-ring"
                key={n}
                title={
                  n +
                  ' · ' +
                  (v == null
                    ? 'No report'
                    : v + '% · ' + stamp(report.ts ?? null))
                }
                style={{
                  background: `conic-gradient(${['#9acbe7', '#b396cd', '#daa3c2', '#96cb9e', '#cc8373'][i]} ${v ?? 0}%,var(--edge) 0)`,
                }}
              >
                <img
                  src={'/effects/' + n.toLowerCase() + '.png'}
                  alt={n + ' · ' + (v == null ? 'No report' : v + '%')}
                  style={{ opacity: v == null ? 0.55 : 1 }}
                />
              </span>
            )
          })}
          <small>
            {report.ts
              ? Math.floor((now - report.ts) / 60) + 'm ago'
              : 'No report'}
          </small>
        </div>
      </section>
      <div className="lm-grid">
        <div className="lm-charts">
          {['honey', 'pollen'].map((k) => (
            <section key={k}>
              <header>
                {k === 'honey' ? 'Honey / sec' : 'Pollen (%)'}
                {k === 'pollen' && series.pollen?.at(-1)?.[2] === 'Meter estimate' && <small>Estimated from meter</small>}
                {k === 'honey' && (
                  <div>
                    {Object.entries(phases).map(([n, c]) => (
                      <span key={n}>
                        <i style={{ background: c }} />
                        {n}
                      </span>
                    ))}
                  </div>
                )}
              </header>
              <div className="lm-lane">
                <Plot now={now} points={series[k]} kind={k} />
              </div>
            </section>
          ))}
          <section>
            <header>
              Buffs<small>Last hour · EST</small>
            </header>
            {Object.entries(effects).map(([id, name]) => row(id, name))}
          </section>
          <section>
            <header>Abilities</header>
            {row('popstar', 'Pop Star')}
          </section>
        </div>
        <Logs items={data.logs} />
      </div>
    </div>
  )
}
