'use client'
import { useEffect, useState } from 'react'
import {
  ChevronDown,
  FlaskConical,
  Cherry,
  Egg,
  Link2,
  Ticket,
  Hexagon,
  CircleFadingPlus,
  Route,
  TriangleAlert,
  Check,
} from 'lucide-react'
import {
  Scope,
  Account,
  AccountState,
  Period,
  clock,
  compact,
  stamp,
  dateText,
} from './model'
import { GameLabel } from './GameLabel'

import { RangePicker } from './Charts'

type Event = { text: string; ts: number }
type Run = {
  owner: Account
  ownerName: string
  id: number
  profile: string
  field: string
  purpose: string
  origin: string
  start: number
  active: number
  gather: number
  gain: number | null
  flags: string[]
  steps: Event[]
  live: boolean
  open: boolean
  converted: boolean
  gathering: boolean
}
type Groups = Record<string, Record<string, number>>
type Result = {
  runs: Run[]
  limited: boolean
  activity: Record<'bugs' | 'fields' | 'tokens' | 'quests', Groups>
}
const elapsed = (n: number) =>
  [Math.floor(n / 3600), Math.floor(n / 60) % 60, n % 60]
    .map((v) => String(v).padStart(2, '0'))
    .join(':')
function Timeline({ events }: { events: Event[] }) {
  return (
    <ol className="gr-events">
      {events.map((e, i) => (
        <li key={i}>
          <time title={stamp(e.ts)}>{clock(e.ts)}</time>
          <span>
            <GameLabel text={e.text} />
          </span>
        </li>
      ))}
    </ol>
  )
}
function RunDetail({
  run,
  account,
  reload,
}: {
  run: Run
  account: Account
  reload: () => void
}) {
  const [profile, set] = useState(run.origin === 'Edited' ? run.profile : '')
  const [state, msg] = useState('')
  async function save() {
    msg('Saving…')
    try {
      const r = await fetch('/api/gathering/' + account + '/' + run.id, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ profile }),
      })
      if (!r.ok) throw Error()
      reload()
      msg('Saved')
    } catch {
      msg('Could not save. Use letters, numbers, spaces or a hyphen.')
    }
  }
  return (
    <div className="gr-detail">
      <small>
        {stamp(run.start)} · {run.purpose} ·{' '}
        {run.origin === 'Default'
          ? 'Pattern unconfirmed'
          : run.origin === 'Log'
            ? 'From Revolution'
            : 'Manually labeled'}
      </small>
      <Timeline events={run.steps} />
      {run.converted && !run.open && run.gain == null && (
        <p>
          Missing fresh balance readings at one or both ends. Excluded from rate
          calculations.
        </p>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          void save()
        }}
      >
        <label>
          Profile for this run
          <input
            value={profile}
            placeholder="Use automatic label"
            maxLength={48}
            list="gr-profiles"
            onChange={(e) => {
              set(e.target.value)
              msg('')
            }}
          />
        </label>
        <datalist id="gr-profiles">
          {['Kettle', 'AI - Polar Bear', 'AI - Red hive'].map((n) => (
            <option key={n}>{n}</option>
          ))}
        </datalist>
        <button className="subtle-btn" disabled={state === 'Saving…'}>
          Save
        </button>
      </form>
      <small role="status">
        {state ||
          'Labels only affect Dashboard. Clear the name to restore automatic labeling.'}
      </small>
    </div>
  )
}
function Runs({ d, reload }: { d: Result; reload: () => void }) {
  const [filter, setFilter] = useState('All runs'),
    [field, choose] = useState('All fields'),
    [limit, more] = useState(10)
  const runs = d.runs.filter(
    (r) =>
      (field === 'All fields' || field === r.field) &&
      (filter === 'All runs' ||
        (filter === 'Review'
          ? r.flags.length > 0
          : filter === 'Polar Bear'
            ? r.purpose === filter
            : r.profile === filter)),
  )
  return (
    <section className="panel">
      <div className="gr-head">
        <h2>
          <Route size={17} />
          Run history
        </h2>
        <div className="gr-row">
          <select
            aria-label="Filter runs"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            {Array.from(
              new Set([
                'All runs',
                'Review',
                'Polar Bear',
                ...d.runs.map((r) => r.profile),
                filter,
              ]),
            ).map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
          <select
            aria-label="Filter fields"
            value={field}
            onChange={(e) => choose(e.target.value)}
          >
            {Array.from(
              new Set(['All fields', ...d.runs.map((r) => r.field), field]),
            ).map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </div>
      </div>
      {!runs.length && (
        <p>
          {d.runs.length
            ? 'No runs match these filters.'
            : 'Waiting for a Gathering entry from Revolution. Start a normal gather to see it here.'}
        </p>
      )}
      {runs.slice(0, limit).map((r) => (
        <details className="gr-run" key={r.id}>
          <summary>
            <div>
              <b>
                <GameLabel text={r.field} />
              </b>
              <small>
                {r.live ? 'Live · ' : ''}
                {r.ownerName} · {dateText(r.start)} · {clock(r.start)} ·{' '}
                {r.profile}
                {r.origin === 'Default' && r.profile === 'Kettle'
                  ? ' (default)'
                  : ''}
                {r.purpose === 'Polar Bear' ? ' · Polar Bear' : ''}
              </small>
              {!!r.flags.length && (
                <span className="gr-alert">
                  <TriangleAlert size={13} />
                  {r.flags.join(' · ')}
                </span>
              )}
            </div>
            <div>
              <b>{compact(r.gain)}</b>
              <small>{elapsed(r.gather)} in field</small>
            </div>
            <ChevronDown size={16} />
          </summary>
          <RunDetail account={r.owner} run={r} reload={reload} />
        </details>
      ))}
      {runs.length > limit && (
        <button className="subtle-btn" onClick={() => more(limit + 20)}>
          Show older runs
        </button>
      )}
      {d.limited && (
        <small>
          Recent history is limited to 300 cycles and 20,000 events.
        </small>
      )}
    </section>
  )
}
const icons: Record<string, typeof FlaskConical> = {
  Buffs: CircleFadingPlus,
  Fruits: Cherry,
  Consumables: FlaskConical,
  Eggs: Egg,
  'Token link': Link2,
  Waxes: Hexagon,
  Tickets: Ticket,
}
const sum = (g: Record<string, number>) =>
  Object.values(g).reduce((a, b) => a + b, 0)
function Rows({ groups }: { groups: Groups }) {
  return (
    <div>
      {Object.entries(groups)
        .sort((a, b) => sum(b[1]) - sum(a[1]))
        .map(([key, items]) => {
          const Icon = icons[key]
          return (
            <details className="break-row" key={key}>
              <summary>
                <ChevronDown size={14} />
                {Icon && <Icon size={17} />}
                <span>
                  <GameLabel text={key} />
                </span>
                <b>{sum(items)}</b>
              </summary>
              {Object.entries(items).map(([name, value]) => (
                <div key={name}>
                  <span>
                    <GameLabel text={name} />
                  </span>
                  <b>{value}</b>
                </div>
              ))}
            </details>
          )
        })}
    </div>
  )
}
function Breakdown({ activity: a }: { activity: Result['activity'] }) {
  return (
    <>
      {(['bugs', 'quests', 'tokens'] as const).map((key) => {
        const count = Object.values(a[key]).reduce((n, row) => n + sum(row), 0)
        return (
          <details className="panel break-card" key={key} open={count > 0}>
            <summary>
              <ChevronDown size={16} />
              <img
                width={26}
                height={26}
                style={{ objectFit: 'contain' }}
                alt=""
                src={
                  '/items/' +
                  {
                    bugs: 'ladybug',
                    quests: 'polar-bear',
                    tokens: 'honey-token',
                  }[key] +
                  '.webp'
                }
              />
              <span>
                <small>{key === 'bugs' ? 'Kills' : key}</small>
                <strong>{count.toLocaleString()}</strong>
              </span>
            </summary>
            {!count ? (
              <small>
                No {key === 'bugs' ? 'kills' : key} reported in this period.
              </small>
            ) : key === 'bugs' ? (
              <div className="break-cols">
                <div>
                  <small>By bug</small>
                  <Rows groups={a.bugs} />
                </div>
                <div>
                  <small>By field</small>
                  <Rows groups={a.fields} />
                </div>
              </div>
            ) : (
              <Rows groups={a[key]} />
            )}
          </details>
        )
      })}
    </>
  )
}
export default function AnalyticsRuns({
  scope,
  accounts,
  tick,
  period,
  setPeriod,
}: {
  scope: Scope
  accounts: AccountState[]
  tick: number
  period: Period
  setPeriod: (v: Period) => void
}) {
  const [data, set] = useState<Result | null>(null),
    [err, error] = useState(false),
    [v, refresh] = useState(0)
  const selection = JSON.stringify(
    accounts
      .filter((a) => scope === 'all' || scope === a.id)
      .map((a) => [a.id, a.name]),
  )
  useEffect(() => {
    const c = new AbortController()
    const slots: [Account, string][] = JSON.parse(selection)
    Promise.all(
      slots.map(async ([id, name]) => {
        const res = await fetch('/api/gathering/' + id + '?period=' + period, {
          signal: c.signal,
          cache: 'no-store',
        })
        if (!res.ok) throw Error()
        const part: Result = await res.json()
        part.runs.forEach((r) => {
          r.owner = id
          r.ownerName = name
        })
        return part
      }),
    )
      .then((parts) => {
        if (c.signal.aborted) return
        const activity: Result['activity'] = {
          bugs: Object.create(null),
          fields: Object.create(null),
          tokens: Object.create(null),
          quests: Object.create(null),
        }
        for (const part of parts)
          for (const k of Object.keys(activity) as (keyof typeof activity)[])
            for (const [name, items] of Object.entries(part.activity[k])) {
              const group = (activity[k][name] ??= Object.create(null))
              for (const [label, n] of Object.entries(items))
                group[label] = (group[label] || 0) + n
            }
        set({
          runs: parts.flatMap((p) => p.runs).sort((a, b) => b.start - a.start),
          limited: parts.some((p) => p.limited),
          activity,
        })
        error(false)
      })
      .catch(() => {
        if (!c.signal.aborted) error(true)
      })
    return () => c.abort()
  }, [selection, period, tick, v])
  return (
    <div className="gr">
      <div className="gr-head">
        <h2>Runs & activity</h2>
        <RangePicker
          period={period}
          onChange={(p) => {
            if (period !== p) {
              set(null)
              setPeriod(p)
            }
          }}
        />
      </div>
      {err && (
        <p role="alert">
          Could not refresh run history.{' '}
          <button onClick={() => refresh((x) => x + 1)}>Retry</button>
        </p>
      )}
      {data && (
        <>
          {data.limited && (
            <small>
              Showing up to 300 runs and 20,000 recent events per account.
            </small>
          )}
          <Breakdown activity={data.activity} />
          <Runs d={data} reload={() => refresh((x) => x + 1)} />
        </>
      )}
    </div>
  )
}
