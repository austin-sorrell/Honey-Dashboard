import { useEffect, useRef, useState } from 'react'
import { GameLabel } from './GameLabel'
import { AccountPicture } from './AccountPicture'
import { stamp } from './model'
import { Settings2 } from 'lucide-react'
import { compact, duration, Data, Scope, Value } from './model'
type Row = [string, string]
const sessionLabel = 'Total Honey This Session'
const honey = <img className="honey" src="/honey.png" alt="honey" />
const secs = (v: Value | undefined) =>
  v == null ? '—' : v < 60 ? Math.round(v) + 's' : duration(v)
function Metric({value, scope}: {value: string; scope: Scope}) {
  const ref = useRef<HTMLSpanElement>(null)
  const previous = useRef({scope, value})
  useEffect(() => {
    const changed = previous.current.scope !== scope || previous.current.value !== value
    previous.current = {scope, value}
    if (!changed || matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const animation = ref.current?.animate([
      {opacity: .38, transform: 'translateY(2px)'},
      {opacity: 1, transform: 'none'}
    ], {duration: 120, easing: 'ease-out'})
    return () => animation?.cancel()
  }, [scope, value])
  return <span ref={ref} className="overview-metric">{value}</span>
}

const missing = (v: string) => ['—','0','0s','0m','0h 0m','0×'].includes(v)
export const gathering = (task: string | null) => /^gather(?:ing)?\b/i.test(task?.trim() ?? '')

function lastSeen(now: number, last: Value) {
  if (last == null) return '—'
  const age = Math.max(0, Math.floor(now - last))
  if (age < 60) return age + 's ago'
  if (age < 3600) return Math.floor(age / 60) + 'm ago'
  return duration(age) + ' ago'
}

function Lines({ rows, scope }: { rows: Row[]; scope?: Scope }) {
  return (
    <dl className="stat-lines">
      {rows.map(([k, v]) => (
        <div key={k} className={missing(v) ? "quiet-row" : undefined}>
          <dt><GameLabel text={k}/></dt>
          <dd>{scope ? <Metric value={v} scope={scope}/> : v}</dd>
        </div>
      ))}
    </dl>
  )
}
export function Overview({
  data,
  scope,
  select,
  manage,
  pending,
}: {
  data: Data
  scope: Scope
  select: (s: Scope) => void
  pending: boolean
  manage: () => void
}) {
  const o = data.overview,
    s = data.summary,
    empty = data.empty
  const val = (n: Value | undefined) => n ?? (empty ? 0 : null)
  function elapsed(reading: Value | undefined) {
    const seconds = val(reading)
    if (seconds == null) return '—'
    if (seconds > 0 && seconds < 60) return '<1m'
    return seconds < 3600 ? Math.floor(seconds / 60) + 'm' : duration(seconds)
  }
  const cards: { title: string; value: string; rows: Row[] }[] = [
    {
      title: 'Total Honey',
      value: compact(val(s.total ?? s.balance)),
      rows: [
        [sessionLabel, compact(s.session)],
        ['From Balloons', compact(val(o.balloon_honey))],
        [
          'Average Honey per Balloon',
          compact(
            o.balloons && o.balloon_honey != null ? o.balloon_honey / o.balloons : val(null),
          ),
        ],
        ['Balloons Converted', compact(val(o.balloons))],
      ],
    },
    {
      title: 'Time Macroed',
      value: elapsed(o.time ?? s.uptime),
      rows: [
        ['Gathering', elapsed(o.Gathering)],
        ['Converting', elapsed(o.Converting)],
        ['Planters', elapsed(o.planter_time)],
        ['Combat', elapsed(o.combat)],
        ['Travel / Other', elapsed(o.Other)],
      ],
    },
    {
      title: 'Sessions',
      value: compact(val(o.sessions)),
      rows: [
        [
          'Avg. Duration',
          secs(o.sessions && o.time != null ? o.time / o.sessions : val(null)),
        ],
        ['Sessions Ended', compact(val(o.ended))],
        ['Disconnects', compact(val(o.Disconnects))],
      ],
    },
    {
      title: 'Activity',
      value: compact(data.accounts
        .filter((a) => scope === 'all' || a.id === scope)
        .reduce((n, a) => n + a.events, 0)),
      rows: [
        ['Planters Harvested', compact(val(o['Total Planters']))],
        ['Quests Completed', compact(val(o['Quests Done']))],
        ['Bug Kills', compact(val(o['Total Bug Kills']))],
        ['Boss Kills', compact(val(o['Total Boss Kills']))],
      ],
    },
  ]
  return (
    <>
      {data.accounts.length > 0 && (
        <div className="account-tabs">
          {data.accounts.map((a) => (
            <button
              key={a.id}
              aria-pressed={scope === a.id}
              onClick={() => select(a.id)}
            >
              <AccountPicture slot={a.id} />{a.name}
              <i aria-label={a.health} className={'health-dot ' + a.health.toLowerCase()}/>
            </button>
          ))}
        </div>
      )}
      <div className="overview-grid" aria-busy={pending}>
        {cards.map((c) => (
          <section key={c.title} className="panel overview-card">
            <header>
              <span>{c.title}</span>
              <strong className={missing(c.value) ? 'quiet-row' : undefined}>
                <Metric scope={scope} value={c.value}/>{c.title === 'Total Honey' && honey}
              </strong>
            </header>
            <Lines scope={scope} rows={c.rows} />
          </section>
        ))}
      </div>
      <section className="panel status-card">
        <div className="panel-head">
          <div>
            <h2>Account Statuses</h2>
            <small>
              {data.accounts.filter((a) => a.health === 'Online').length} of{' '}
              {data.accounts.length} accounts reporting
            </small>
          </div>
          <button className="subtle-btn" onClick={manage}>
            <Settings2 size={14} />
            Manage
          </button>
        </div>
        <div className="table-scroll">
          <table>
            <thead><tr>
              <th>Account</th><th>Status</th><th>Field / Activity</th>
              <th>Honey / Hour</th><th>Last report</th>
            </tr></thead>
            <tbody>
              {data.accounts.map(a => {
                const online = a.health === 'Online'
                const activity = online && a.task?.trim().replace(/^gather(?:ing)?(?:\s+in)?[\s:–-]+/i, '')
                return <tr key={a.id}>
                  <td><button onClick={() => select(a.id)}><AccountPicture slot={a.id}/>{a.name}</button></td>
                  <td><span className={'health-badge ' + a.health.toLowerCase()}>
                    <i className={'health-dot ' + a.health.toLowerCase()}/>{a.health}
                  </span></td>
                  <td className={activity ? '' : 'quiet-row'}>{activity ? <GameLabel text={activity}/> : '—'}</td>
                  <td className={online && a.hph ? '' : 'quiet-row'}>{online ? compact(a.hph) : '—'}</td>
                  <td title={stamp(a.last)}>{lastSeen(data.now,a.last)}</td>
                </tr>
              })}
            </tbody>
          </table>
        </div>
        {!data.accounts.length && (
          <p className="table-empty">No macro accounts yet.</p>
        )}
      </section>
    </>
  )
}
const hourlyBuffs = [
  ['clock', 'Wealth Clock', 5],
  ['blessing', 'Balloon Blessing', null],
  ['bloat', 'Bubble Bloat', 6],
  ['tideblessing', 'Tide Blessing', 1.2],
  ['mondo', 'Mondo Chick', 10],
] as const

function BuffLevels({buffs}: {buffs: Data['effects'][number]['buffs']}) {
  return <div className="buff-levels">
    {hourlyBuffs.map(([id, label, max]) => {
      const value = buffs[id]
      const fraction = value > 0 ? (max ? Math.min(1, value / max) : 1) : 0
      const decimal = id === 'bloat' || id === 'tideblessing'
      const amount = value == null ? '—' : 'x' + (decimal && value ? value.toFixed(2) : value)
      const description = label + ': ' + (value == null ? 'No reading' : amount)
      return <div key={id} className="buff-tile" role="img" aria-label={description} title={description}
        style={{'--buff-fill': fraction * 100 + '%'} as React.CSSProperties}>
        <img src={'/effects/' + id + '.png'} alt=""/>
        <span>{amount}</span>
      </div>
    })}
  </div>
}

type LiveReading = {
  id: string
  session?: Value; balance?: Value; total?: Value; live_balance?: Value; hph?: Value; live_hph?: Value
  uptime?: Value; clock?: [number, boolean]; as_of?: number
}
type LiveSnapshot = {now: number; accounts: LiveReading[]; frames: Data['honey_frames']}

function AnalyticsHeader({ data, scope }: { data: Data; scope: Scope }) {
  const [snapshot, setSnapshot] = useState<LiveSnapshot | null>(null)
  const [activeSeconds, setActiveSeconds] = useState<number | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    let nextClockUpdate = 0
    let idle=false
    setSnapshot(null)
    setActiveSeconds(null)
    async function refresh() {
      try {
        const res = await fetch('/api/live-readings?account=' + scope, {cache:'no-store', signal:controller.signal})
        if (res.ok) {
          const result: LiveSnapshot = await res.json()
          if (controller.signal.aborted) return
          idle=!result.accounts.some(a=>a.clock?.[1])
          setSnapshot(result)
          // Share the HUD poll. Only recalculate the visible clock every ten seconds.
          if (idle || performance.now() >= nextClockUpdate) {
            nextClockUpdate = performance.now() + 10000
            const times = result.accounts.flatMap(a => {
              if (!a.clock || a.as_of == null) return a.uptime == null ? [] : [a.uptime]
              return [a.clock[0]]
            })
            setActiveSeconds(times.length ? Math.max(...times) : null)
          }
        }
      } catch { /* Keep the last received readings during a connection interruption. */ }
      if (!controller.signal.aborted) timer = setTimeout(refresh, idle ? 10000 : 2000)
    }
    refresh()
    return () => { controller.abort(); clearTimeout(timer) }
  }, [scope, data.demo])
  const frames = snapshot?.frames ?? data.honey_frames
  const readings = snapshot?.accounts ?? []
  function sum(select: (a: LiveReading) => Value | undefined) {
    const values = readings.map(select).filter((n): n is number => n != null)
    return values.length ? values.reduce((a,b) => a+b, 0) : null
  }
  const seconds = activeSeconds ?? data.summary.uptime ?? data.overview.time
  const elapsed = seconds == null ? '—' : [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, Math.floor(seconds) % 60]
    .map(n => String(n).padStart(2, '0')).join(':')
  return <>
      <section aria-label="Honey and pollen">
        {frames?.length ? frames.map(frame => {
          const account = data.accounts.find(a => a.id === frame.account)
          const running = readings.find(a => a.id === frame.account)?.clock?.[1] ?? account?.running
          const age = (snapshot?.now ?? data.now) - frame.received
          const stopped = running === false || account?.health === 'Stale' || age > 3900
          const inactive = stopped || age > 45
          const message = stopped ? 'Inactive' : 'Waiting for HUD'
          return <figure key={frame.account} className="honey-pollen-row">
            <div className="honey-pollen-capture" role="img" data-inactive={inactive}
              aria-label={'In-game honey and pollen for '+frame.account+(inactive ? ', inactive' : '')}>
              {['honey', 'pollen'].map(bar => <span key={bar} data-bar={bar}>
                <i className="hud-crop"><img src={'/api/honey-frame/'+frame.account+'?v='+frame.version} alt="" /></i>
                {inactive && <strong>{message}</strong>}
              </span>)}
            </div>
            {frames.length > 1 && <figcaption>{account?.name ?? frame.account}</figcaption>}
          </figure>
        }) : <small>{data.accounts.filter(a => scope==='all'||a.id===scope).some(a => a.running === false || a.health === 'Stale') ? 'Inactive' : 'Waiting for visible honey and pollen bars · Honey metrics use local logs'}</small>}
      </section>
      <div className="metric-strip">
        {[
          ['Honey', compact(sum(a => a.live_balance ?? a.balance ?? a.total) ?? data.summary.balance ?? data.summary.total)],
          ['Honey / Hour', compact(sum(a => a.live_hph ?? a.hph) ?? data.summary.hph)],
          ['Active Time', elapsed],
          ['Sessions', compact(data.overview.sessions)],
        ].map(([k, v], i) => (
          <div className="metric" key={k}>
            <div className="metric-label">
              {i < 2 && honey}
              {k}
            </div>
            <h2>{v}</h2>
          </div>
        ))}
        <div className="session-total">
          <div className="metric-label">{honey}{sessionLabel}</div>
          <h2>{compact(sum(a => a.session) ?? data.summary.session)}</h2>
        </div>
      </div>
    </>
}
function EventRow({event, account}: {event: Data['recent_activity'][number]; account: string}) {
  const text = event.summary.replace(/\s+/g, ' ').trim()
  const duration = text.match(/\bTime:\s*(\d+(?::\d{2}){1,2})\b/i)
  const balloon = /Balloon Refreshed/i.test(text)
  const label = balloon ? 'Balloon refreshed' : text.replace(/^Starting:\s*/i, '').replace(/\s*Time:\s*\d+(?::\d{2}){1,2}\s*$/i, '')
  const note = event.estimated ? 'Estimated session gain during conversion' :
    event.honey == null ? 'No reliable honey reading' : 'Reported balloon honey'
  return <li>
    <img src={balloon ? '/effects/blessing.png' : '/items/quest.png'} alt=""/>
    <div><b>{label}</b><small>{account} · {stamp(event.ts)}</small></div>
    {balloon && <div className="refresh-gain" title={note}>
      <strong aria-label={note + ': ' + compact(event.honey)}>{event.estimated && '≈ '}{compact(event.honey)}</strong>
      <small>Honey</small>
    </div>}
    {duration && <div className="refresh-time"><strong>{duration[1]}</strong><small>Duration</small></div>}
  </li>
}

export function Analytics({ data, scope }: { data: Data; scope: Scope }) {
  const o = data.overview, s = data.summary
  const groups = [['By Type', data.planters.by_type], ['By Field', data.planters.by_field]] as const
  const oldPlanters = data.incoming_planters?.filter(p => data.now - p.reported > 3900) ?? []
  const harvested = o['Total Planters'] ?? Math.max(...groups.map(([,counts]) =>
    Object.values(counts).reduce((sum, n) => sum + n, 0)))
  return (<>
      <AnalyticsHeader key={scope} data={data} scope={scope} />
      <div className="analytics-stats">
        <section className="panel summary-block">
          <h2>{honey} Honeymaking</h2>
          <Lines
            rows={[
              ['Timed balloon refreshes', compact(o.balloons)],
              ['24h average HPH', compact(s.avg)],
              ['Peak HPH', compact(s.peak)],
              ['Gathering', secs(o.Gathering)],
              ['Converting', secs(o.Converting)],
              ['Travel / Other', secs(o.Other)],
            ]}
          />
        </section>
      <section className="panel summary-block">
        <h2>Quests, kills and disconnects</h2>
        <Lines
          rows={[
            'Total Boss Kills',
            'Total Vic Kills',
            'Total Bug Kills',
            'Quests Done',
            'Disconnects',
          ].map((k) => [k, compact(o[k])])}
        />
      </section>
      <section className="panel summary-block hourly-buffs">
        <h2>Buffs at last hourly reading</h2>
        {data.effects.length ? data.effects.map(e => <div className="buff-account" key={e.account}>
          <small className="buff-caption">{data.accounts.find(a=>a.id===e.account)?.name} · {stamp(e.end)}</small>
          <BuffLevels buffs={e.buffs}/>
        </div>) : <small>No verified buff readings. Check Revolution’s hourly report.</small>}
      </section>
      </div>
      <div className="analytics-details">
        <div className="analytics-stack">
        <section className="panel summary-block nectar-card">
          <h2>Nectar</h2>
          {data.effects.map(e=><small key={e.account} className="snapshot-note">{data.accounts.find(a=>a.id===e.account)?.name} · {stamp(e.end)}{data.now-e.end>4500?' · Older reading':''}</small>)}
          <div className="nectar-rings">{Object.entries(data.nectars).map(([k, v]) => {
            const current = Math.min(100, Math.max(0, v ?? 0))
            const incoming = Math.min(100 - current, data.incoming_nectar?.[k] ?? 0)
            return <div className="nectar-reading" data-empty={current === 0} key={k}>
              <span className={'nectar-ring '+k.toLowerCase()} style={{'--percent': current + '%','--projected': (current+incoming)+'%'} as React.CSSProperties}>
                <img src={'/effects/' + k.toLowerCase() + '.png'} alt="" />
              </span>
              <small>{k}</small><b>{v == null ? '—' : Math.round(v) + '%'}</b>
              {incoming > 0 && <small>+{Math.round(incoming)}% incoming</small>}
            </div>
          })}</div>
          {oldPlanters.length > 0 && <small className="snapshot-note">Last reported · {stamp(Math.min(...oldPlanters.map(p => p.reported)))} · Harvest times may have changed.</small>}
          {!!data.incoming_planters?.length && <ul className="nectar-sources" aria-label="Incoming planter nectar">
            <li className="source-head" aria-hidden="true"><span>Planter</span><span>Field</span><span>Nectar</span><span>Harvest in</span></li>
            {data.incoming_planters.map((p, i) => {
              const minutes = Math.ceil((p.harvest - data.now) / 60)
              const when = data.now - p.reported > 3900 ? 'Outdated' : p.harvest <= 0 || p.harvest - p.reported > 360000 ? 'Time unknown'
                : minutes <= 0 ? 'Ready' : minutes < 60 ? minutes+'m' : secs(minutes * 60)
              const nectar=p.nectar.replace(/\s*nectar$/i,'').trim()
              const known=Object.keys(data.nectars).some(name=>name.toLowerCase()===nectar.toLowerCase())
              return <li key={p.account+'-'+i}>
                <span className="planter-name"><GameLabel text={p.name}/></span>
                <span className="planter-field"><GameLabel text={p.field.replace(/([a-z])([A-Z])/g,'$1 $2')}/></span>
                {known ? <img className="yield-icon" src={'/effects/'+nectar.toLowerCase()+'.png'} alt={nectar+' nectar'} title={nectar+' nectar'}/> : <span>—</span>}
                <span className="harvest-time">{when}</span>
              </li>
            })}
          </ul>}
        </section>
          <section className="panel summary-block planter-summary">
            <h2>Planters</h2>
            {harvested > 0 ? <>
              <Lines rows={[['Harvested', compact(harvested)]]}/>
              <div className="harvest-groups">
                {groups.map(([name, counts]) => Object.keys(counts).length > 0 &&
                  <div key={name}>
                    <h3>{name}</h3>
                    <Lines rows={Object.entries(counts).map(([k,v]) => [k,compact(v)])}/>
                  </div>)}
              </div>
            </> : <small>No planter harvests reported yet.</small>}
          </section>
        </div>
        <section className="panel summary-block recent-events">
          <h2>Recent quests and balloon refreshes</h2>
          {data.recent_activity.some(e=>e.estimated) && <small>≈ Estimated honey gained during conversion</small>}
          {data.recent_activity.length ? (
            <ul tabIndex={0} aria-label="Recent quests and balloon refreshes">
              {data.recent_activity.map((event,i) => <EventRow key={event.account + ':' + event.ts + ':' + i}
                event={event} account={data.accounts.find(a => a.id === event.account)?.name ?? event.account}/>)}
            </ul>
          ) : <small>No quest starts or timed balloon refreshes reported.</small>}
        </section>
      </div>
      {!data.collections.length && !data.cooldowns.length
        ? <div className="panel empty-notices">No collections or cooldown notices reported.</div>
        : (
      <div className="summary-pair analytics-notices">
        <section className="panel summary-block">
          <h2>Collections</h2>
          {data.collections.length ? <Lines rows={data.collections.map(c => [c.name, c.count + (c.count === 1 ? ' collection' : ' collections')])} /> : <small>No collection events reported.</small>}
        </section>
        <section className="panel summary-block">
          <h2>Cooldown notices</h2>
          {data.cooldowns.length ? data.cooldowns.map(c => <p key={c.account+c.summary}><GameLabel text={c.summary}/><small className="report-caption">{data.accounts.find(a=>a.id===c.account)?.name} · {stamp(c.ts)}</small></p>) : <small>No cooldown notices reported.</small>}
        </section>
      </div>
        )}
    </>
  )
}
