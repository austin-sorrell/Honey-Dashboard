'use client'
import { useEffect, useState } from 'react'
import {
  ChevronDown,
  Bug,
  FlaskConical,
  Cherry,
  Egg,
  Link2,
  Ticket,
  Hexagon,
  CircleFadingPlus,
  Clock3,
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
function Summary({ values }: { values: [string, string][] }) {
  return (
    <div className="gr-stats">
      {values.map(([label, value]) => (
        <div key={label}>
          <small>{label}</small>
          <b>{value}</b>
        </div>
      ))}
    </div>
  )
}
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
function ActivityGrid({ runs }: { runs: Run[] }) {
  const days = new Map<string, number[]>()
  for (const r of runs) {
    const day = dateText(r.start)
    const buckets = days.get(day) ?? Array<number>(24).fill(0)
    buckets[new Date((r.start - 18000) * 1000).getUTCHours()]++
    days.set(day, buckets)
  }
  const [message, inspect] = useState('')
  const max = Math.max(1, ...Array.from(days.values()).flat())
  if (!days.size) return null
  return (
    <section className="panel">
      <h2>Starts by hour</h2>
      <small>Each cell counts gathers that began in that hour, EST.</small>
      <div className="gr-grid">
        <div>
          <span />
          {Array.from({ length: 24 }, (_, h) => (
            <small key={h}>{h % 6 === 0 ? h : ''}</small>
          ))}
        </div>
        {Array.from(days.entries()).map(([day, counts]) => (
          <div key={day}>
            <small>{day}</small>
            {counts.map((n, h) => {
              const text =
                day +
                ' · ' +
                String(h).padStart(2, '0') +
                ':00 · ' +
                n +
                ' starts'
              return (
                <button
                  key={h}
                  aria-label={text}
                  title={text}
                  style={{ opacity: n ? 0.25 + (0.75 * n) / max : 0.07 }}
                  onFocus={() => inspect(text)}
                  onMouseEnter={() => inspect(text)}
                  onClick={() => inspect(text)}
                />
              )
            })}
          </div>
        ))}
      </div>
      <small aria-live="polite">
        {message || 'Select an hour for its count.'}
      </small>
    </section>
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
  const compare = new Map<
    string,
    { count: number; gain: number; seconds: number }
  >()
  for (const r of runs) {
    if (
      r.open ||
      !r.converted ||
      r.gain == null ||
      r.active < 60 ||
      r.flags.length
    )
      continue
    const k = r.profile + ' · ' + r.field + ' · ' + r.purpose
    const v = compare.get(k) ?? { count: 0, gain: 0, seconds: 0 }
    v.count++
    v.gain += r.gain
    v.seconds += r.active
    compare.set(k, v)
  }
  const total = [...compare.values()].reduce(
    (a, v) => ({ gain: a.gain + v.gain, seconds: a.seconds + v.seconds }),
    { gain: 0, seconds: 0 },
  )
  return (
    <>
      <section className="panel">
        <div className="gr-head">
          <h2>Gathering cycles</h2>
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
        <Summary
          values={[
            ['Runs', String(runs.length)],
            ['Time in field', elapsed(runs.reduce((n, r) => n + r.gather, 0))],
            [
              'Cycle honey / hr',
              compact(
                total.seconds ? (total.gain * 3600) / total.seconds : null,
              ),
            ],
            ['To review', String(runs.filter((r) => r.flags.length).length)],
          ]}
        />
        <small>
          Kettle is the default for unmarked honey runs. Recognized Polar Bear
          runs stay unclassified unless the log identifies a profile or you
          assign one.
        </small>
      </section>
      <div className="gr-columns">
        <section className="panel">
          <h2>
            <Route size={17} />
            Run history
          </h2>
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
        <div className="gr-stack">
          <section className="panel">
            <h2>
              <Clock3 size={17} />
              Profile comparison
            </h2>
            {Array.from(compare.entries())
              .sort(
                (a, b) => b[1].gain / b[1].seconds - a[1].gain / a[1].seconds,
              )
              .map(([key, v]) => (
                <div key={key} className="gr-line">
                  <div>
                    {key}
                    <small>
                      {v.count} cycles · {compact(v.gain)} honey
                    </small>
                  </div>
                  <b>{compact((v.gain * 3600) / v.seconds)}/hr</b>
                </div>
              ))}
            <p>
              Rates use active time and observed honey from gathering through
              conversion. Only closed cycles with recent honey readings at both
              ends, a conversion, at least one active minute and no warnings
              qualify.
            </p>
          </section>
          <ActivityGrid key={field + filter} runs={runs} />
          <section className="panel">
            <h2>Field checks</h2>
            <p>
              Review shows unexpected destinations, explicit drift messages,
              resets, stalls and disconnects. A routine field exit is normal.
            </p>
            <small>
              Position data is required to verify a boundary crossing. Kettle
              logs alone cannot establish it.
            </small>
          </section>
        </div>
      </div>
    </>
  )
}
const icons: Record<string, typeof Bug> = {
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
              {key === 'bugs' ? (
                <Bug color="#d98076" />
              ) : key === 'quests' ? (
                <img src="/items/quest.png" width={24} alt="" />
              ) : (
                <FlaskConical color="#c7acff" />
              )}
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
