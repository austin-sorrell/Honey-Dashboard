'use client'
import ReportConnection from './ReportConnection'
import { ImageViewer } from './ImageViewer'
import { GameLabel } from './GameLabel'
import { useEffect, useRef, useState } from 'react'
import {
  ArrowRight, Play, Pause, Square, Plus, Copy, Activity, Clock,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Droplet,
  FileImage,
  FlaskConical,
  Image as ImageIcon,
  Link2,
  Maximize2, MoreHorizontal,
  Radio,
  ScrollText,
  ChartNoAxesColumn, Pencil, Star, Trash2,
  UsersRound,
} from 'lucide-react'
import { Modal, notify, useWarning } from './Feedback'
import { CalendarFilter } from './CalendarFilter'
import { AccountPicture, PictureEditor } from './AccountPicture'
import type { Data, EventItem, Period, Report, Scope } from './model'
import { useAccountName } from './AccountNames'
import { accounts } from './model'
import { compact, clock, dateText, stamp } from './model'

export function AccountTag({ account }: { account: Scope }) {
  const accountName = useAccountName()
  return (
    <span className="account-tag">
      <AccountPicture slot={account} />
      {accountName(account)}
    </span>
  )
}
export function ReportsCard({
  data,
  onOpen,
  onGallery,
}: {
  data: Data
  onOpen: (r: Report) => void
  onGallery: () => void
}) {
  const report = data.reports[0]
  return (
    <section className="panel report-panel">
      <div className="panel-head">
        <div className="panel-heading">
          <span className="heading-icon">
            <ImageIcon size={17} />
          </span>
          <div>
            <h2>Latest hourly report</h2>
            <p>Measured honey gains</p>
          </div>
        </div>
        <button
          className="plain-icon"
          aria-label="View hourly graphs"
          onClick={onGallery}
        >
          <ArrowRight size={17} />
        </button>
      </div>
      {report ? (
        <>
          <button
            className="report-preview"
            onClick={() => onOpen(report)}
            aria-label="Expand latest hourly report"
          >
            <img
              src={report.url}
              alt="Hourly honey production and capacity report"
            />
            <span className="expand">
              <Maximize2 size={13} />
            </span>
          </button>
          <div className="report-caption">
            <AccountTag account={report.account} />
            <span>
              <Clock3 size={12} />
              {stamp(report.ts)}
            </span>
          </div>
        </>
      ) : (
        <div className="small-empty">
          <FileImage />
          <p>Awaiting an hourly report image.</p>
        </div>
      )}
    </section>
  )
}
const nectarColors = ['#e6b35d', '#a791d4', '#da929c', '#7aadd8', '#8abd96']
export function NectarCard({ data, scope }: { data: Data; scope: Scope }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div className="panel-heading">
          <span className="heading-icon">
            <FlaskConical size={17} />
          </span>
          <div>
            <h2>Nectar levels</h2>
            <p>
              {scope === 'all'
                ? 'Average across reporting accounts'
                : 'Latest reported percentages'}
            </p>
          </div>
        </div>
      </div>
      <div className="nectars">
        {Object.entries(data.nectars).map(([name, v], i) => (
          <div className="nectar" key={name}>
            <div className="nectar-label">
              <Droplet
                size={13}
                color={nectarColors[i]}
                fill={nectarColors[i]}
                fillOpacity={0.13}
              />
              {name}
            </div>
            <div className="nectar-track">
              <i
                style={{ width: (v || 0) + '%', background: nectarColors[i] }}
              />
            </div>
            <b>{v == null ? '—' : Math.round(v) + '%'}</b>
          </div>
        ))}
      </div>
    </section>
  )
}
export function AccountTable({
  data,
  scope,
  onAccount,
}: {
  data: Data
  scope: Scope
  onAccount: (s: Scope) => void
}) {
  const accountName = useAccountName()
  return (
    <section className="panel">
      <div className="panel-head">
        <div className="panel-heading">
          <span className="heading-icon">
            <UsersRound size={17} />
          </span>
          <div>
            <h2>Account performance</h2>
            <p>Latest readings from each macro instance</p>
          </div>
        </div>
        <span className="muted-pill">
          {scope === 'all'
            ? data.accounts.length + ' accounts'
            : accountName(scope)}
        </span>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {[
                'Account',
                'Current task',
                'Honey / hour',
                '24h average',
                'Session honey',
                'Last report',
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.accounts
              .filter((a) => scope === 'all' || a.id === scope)
              .map((a) => (
                <tr key={a.id}>
                  <td>
                    <button
                      className="account-link"
                      onClick={() => onAccount(a.id)}
                    >
                      <i className={'status-dot ' + a.health.toLowerCase()} />
                      {accountName(a.id)}
                    </button>
                  </td>
                  <td>{a.task || 'Awaiting telemetry'}</td>
                  <td className="numeric">{compact(a.hph)}</td>
                  <td className="numeric">{compact(a.avg)}</td>
                  <td className="numeric">{compact(a.session)}</td>
                  <td className="numeric secondary">
                    {a.last ? stamp(a.last) : '—'}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
export function MacroAccounts({
  data,
  refresh,
  analytics,
}: {
  data: Data
  refresh: () => void
  analytics: (s: Scope) => void
}) {
  const accountName = useAccountName()
  const [deleting, setDeleting] = useState<Data['accounts'][number] | null>(null)
  const [picture,setPicture]=useState<Data['accounts'][number] | null>(null)
  const [connection,connectReports]=useState<Data["accounts"][number] | null>(null)
  const [menu, setMenu] = useState<Scope | null>(null)
  const menuBox = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!menu) return
    const outside = (e:PointerEvent) => {if (!menuBox.current?.contains(e.target as Node)) setMenu(null)}
    const escape = (e:KeyboardEvent) => {if (e.key === 'Escape') setMenu(null)}
    document.addEventListener('pointerdown',outside)
    document.addEventListener('keydown',escape)
    return () => {document.removeEventListener('pointerdown',outside); document.removeEventListener('keydown',escape)}
  },[menu])
  const [editing, setEditing] = useState<Scope | null>(null),
    [name, setName] = useState(''),
    [busy, setBusy] = useState(false)
  async function save(method: string, slot?: Scope) {
    setBusy(true)
    try {
      const r = await fetch('/api/accounts' + (slot ? '/' + slot : ''), {
        method,
        headers: { 'Content-Type': 'application/json' },
        body:
          method === 'DELETE'
            ? undefined
            : JSON.stringify({ name: name.trim() }),
      })
      if (!r.ok) {
        const e = await r.json()
        throw Error(
          typeof e.detail === 'string' ? e.detail : 'Invalid account name',
        )
      }
      setEditing(null)
      setName('')
      refresh()
    } catch (e) {
      notify(e instanceof Error ? e.message : 'Could not save changes')
    } finally {
      setBusy(false)
    }
  }
  const full = !editing && data.accounts.length >= accounts.length
  return (
    <>
      <form className="profile-create" onSubmit={e=>{
        e.preventDefault()
        if(!full && !busy && name.trim())void save(editing?'PATCH':'POST',editing??undefined)
      }}>
        <label htmlFor="profile-name">{editing?'Rename '+accountName(editing):'Display Name'}</label>
        <input id="profile-name" required disabled={full||busy} maxLength={48} placeholder="e.g. fuzzy alt"
          value={name} onChange={e=>setName(e.target.value)}/>
        {full && <span role="status">Profile limit reached</span>}
        <button className="profile-submit" disabled={full||busy}>
          {editing?<><Check size={17}/>Save name</>:<><Plus size={17}/>Create account</>}
        </button>
        {editing && <button type="button" onClick={()=>{setEditing(null);setName('')}}>Cancel</button>}
      </form>
      <div className="profile-list">
        {data.accounts.map(a=>{
          return <section className="profile-row" key={a.id}>
            <div className="profile-top">
              <div className="profile-id">
                <button className="edit-avatar" title="Change picture" aria-label={'Change picture for '+a.name} onClick={()=>setPicture(a)}><AccountPicture slot={a.id}/></button>
                <h2>{accountName(a.id)}</h2>
                {a.primary && <span className="role-tag">Main account</span>}
                <span className="state-tag" data-health={a.health}><i/>{a.health}</span>
              </div>
              <div className="profile-tools">
                <button className="report-link" aria-label={"Discord for "+a.name} onClick={()=>connectReports(a)}><Link2 size={15}/>Discord</button>
                <button className="profile-analytics" onClick={()=>analytics(a.id)}><ChartNoAxesColumn size={16}/>View analytics</button>
                  <div className="action-menu" ref={menu===a.id ? menuBox : undefined}>
                    <button aria-label={'Actions for '+a.name} aria-expanded={menu===a.id} onClick={() => setMenu(menu===a.id ? null : a.id)}><MoreHorizontal size={16}/></button>
                    {menu===a.id && <div className="action-list">
                      <button onClick={()=>{setMenu(null);setPicture(a)}}><ImageIcon size={14}/>Change picture</button>
                      {!a.primary && <button onClick={async () => {
                        setMenu(null)
                        try {const r=await fetch('/api/accounts/'+a.id+'/main',{method:'PUT'}); if(!r.ok)throw Error();refresh()}
                        catch {notify('Could not change main account.')}
                      }}><Star size={14}/>Make main</button>}
                      <button onClick={() => {setMenu(null);setName(a.name);setEditing(a.id);requestAnimationFrame(()=>document.getElementById('profile-name')?.focus())}}><Pencil size={14}/>Rename</button>
                      <button data-sensitive disabled={busy} onClick={() => {setMenu(null);setDeleting(a)}}><Trash2 size={14}/>Delete</button>
                    </div>}
                  </div>
                </div>
            </div>
            <div className="profile-stats">
              <div><span><Clock size={14}/>Last heartbeat</span><time data-stale={a.health==='Stale'}>{stamp(a.last)}</time></div>
              <div><span><Activity size={14}/>Events</span><b>{a.events.toLocaleString()}</b></div>
              <div><span><Link2 size={14}/>Revolution · {a.id}</span>
                <b>{a.source || 'Run start.bat in this desktop'}</b>
              </div>
            </div>
          </section>
        })}
      </div>
      {connection && <ReportConnection account={connection} close={()=>connectReports(null)}/>}
      {picture && <PictureEditor account={picture} refresh={refresh} close={()=>setPicture(null)}/>}
      {deleting && <Modal title={'Delete '+deleting.name+'?'} close={() => setDeleting(null)}>
        <p>This deletes the account and its saved screenshots, reports and telemetry. This cannot be undone.</p>
        <footer><button autoFocus onClick={() => setDeleting(null)}>Cancel</button><button className="danger" onClick={() => {
          setDeleting(null);void save('DELETE',deleting.id)
        }}>Delete account</button></footer>
      </Modal>}
    </>
  )
}
function EventSummary({text}: {text:string}) {
  const lines = text.split(/\r?\n|\s+(?=(?:Current Honey|Session Honey|Honey\s*\/\s*Hour):\s*[+-]?\d)/i)
  return <span className="event-summary">{lines.map((line,i) => {
    const metric = line.match(/^\s*(Uptime|Current Honey|Session Honey|Honey\s*\/\s*Hour):\s*(.+)$/i)
    if (!metric) return <span className="event-line" key={i}><GameLabel text={line}/></span>
    const value = metric[2].replace(/^[+-]?\d+/, digits => digits.replace(/\B(?=(\d{3})+(?!\d))/g, ','))
    return <span key={i} className="event-stat"><span>{metric[1]}</span><b>{value}</b></span>
  })}</span>
}

function EventRow({ event }: { event: EventItem }) {
  // Legacy logs number reset attempts modulo ten. A zero is the tenth attempt.
  const critical = /^(error|disconnected|aborting):|^detected: roblox game frozen|^warning: disconnected during reconnect|^resetting: character (?:[5-9]\d*|0|[1-9]\d+)\b/i.test(event.summary)
  const payloadId = 'event-payload-' + event.id
  const [open, setOpen] = useState(false),
    [raw, setRaw] = useState(''),
    [err, setErr] = useState(false)
  useEffect(() => {
    if (!open || raw) return
    const ctl = new AbortController()
    setErr(false)
    fetch('/api/events/' + event.id, { signal: ctl.signal })
      .then((r) => {
        if (!r.ok) throw Error()
        return r.json()
      })
      .then((v) => setRaw(JSON.stringify(v, null, 2)))
      .catch(() => {
        if (!ctl.signal.aborted) setErr(true)
      })
    return () => ctl.abort()
  }, [open, raw, event.id])
  return (
    <>
      <tr className={critical ? 'event-row critical-event' : 'event-row'}
        onClick={() => setOpen(current => !current)}>
        <td className="numeric secondary">
          {critical && <strong className="critical-label">Critical</strong>}
          {clock(event.ts)} <small>{dateText(event.ts)}</small>
        </td>
        <td>
          <AccountTag account={event.account} />
        </td>
        <td>
          <EventSummary text={event.summary}/>
        </td>
        <td>
          <span className="kind">{event.kind}</span>
        </td>
        <td>
          <button
            className="plain-icon"
            aria-label={(open ? 'Collapse' : 'Expand') + ' event ' + event.id}
            aria-expanded={open}
            aria-controls={open ? payloadId : undefined}
          >
            {open ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
          </button>
        </td>
      </tr>
      {open && (
        <tr id={payloadId} className="event-payload">
          <td colSpan={5}>
            <pre aria-live="polite">
              {raw ||
                (err
                  ? 'Could not load payload. Close and reopen to retry.'
                  : 'Loading payload…')}
            </pre>
          </td>
        </tr>
      )}
    </>
  )
}
export function Events({
  events,
  title = 'Recent activity',
  extra,
}: {
  events: EventItem[]
  title?: string
  extra?: React.ReactNode
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div className="panel-heading">
          <span className="heading-icon">
            <ScrollText size={17} />
          </span>
          <h2>{title}</h2>
        </div>
        {extra}
      </div>
      {events.length ? (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                {['Time (EST)', 'Account', 'Event', 'Type', ''].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {events.map((e) => (
                <EventRow key={e.id} event={e} />
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="small-empty">
          <Radio />
          <p>No events for this account and time range.</p>
        </div>
      )}
    </section>
  )
}
function usePage<T>(url: string, offset: number, refresh: number, enabled=true) {
  const [page, setPage] = useState<{
      key: string
      sync?: string
      items: T[]
      more: boolean
    } | null>(null),
    [error, setError] = useState(false)
  const key = url + '&offset=' + offset
  useEffect(() => {
    if(!enabled)return
    const ctl = new AbortController()
    fetch(key, { signal: ctl.signal, cache: 'no-store' })
      .then((r) => {
        if (!r.ok) throw Error()
        return r.json()
      })
      .then((v) => {
        if (ctl.signal.aborted) return
        setPage({ ...v, key })
        setError(false)
      })
      .catch(() => {
        if (!ctl.signal.aborted) setError(true)
      })
    return () => ctl.abort()
  }, [key, refresh, enabled])
  useWarning(error,url.startsWith('/api/events')?'Event request failed. Retrying…':'Report request failed. Retrying…')
  return { page: page?.key === key ? page : null, previous: page, error }
}
function Pager({
  offset,
  more,
  next,
  step,
}: {
  offset: number
  more: boolean
  next: (n: number) => void
  step: number
}) {
  if (!offset && !more) return null
  return (
    <div className="pager">
      <button
        className="subtle-btn"
        disabled={!offset}
        onClick={() => next(Math.max(0, offset - step))}
      >
        <ChevronLeft size={14} />
        Previous
      </button>
      <span>Page {Math.floor(offset / step) + 1}</span>
      <button
        className="subtle-btn"
        disabled={!more}
        onClick={() => next(offset + step)}
      >
        Next
        <ChevronRight size={14} />
      </button>
    </div>
  )
}
export function EventLog({
  scope,
  period,
  refresh,
}: {
  scope: Scope
  period: Period
  refresh: number
}) {
  const [cursor, setCursor] = useState({ period, offset: 0 })
  if (cursor.period !== period) setCursor({ period, offset: 0 })
  const offset = cursor.period === period ? cursor.offset : 0
  const { page, previous, error } = usePage<EventItem>(
    '/api/events?account=' + scope + '&range=' + period,
    offset,
    refresh,
  )
  // The parent remounts this list on account changes only.
  const visible = page ?? previous
  return (
    <>
      {error && (
        <p role="alert" className="notice">
          Event request failed. Retrying on the next refresh.
        </p>
      )}
      {visible ? (
        <>
          <Events events={visible.items} title="Macro events" />
          {page && <Pager offset={offset} more={page.more} step={50} next={(offset) => setCursor({period, offset})} />}
        </>
      ) : (
        !error && <p className="loading">Loading events…</p>
      )}
    </>
  )
}
export function Gallery({
  scope,
  refresh,
}: {
  scope: Scope
  refresh: number
}) {
  const [selected, setSelected] = useState<Report|null>(null)
  const [date, setDate] = useState(''),
    [offset, setOffset] = useState(0)
  const [revision,setRevision]=useState(0)
  const [deleting,setDeleting]=useState<Report|null>(null)
  const [busy,setBusy]=useState(false)
  const [removed,setRemoved]=useState<number[]>([])
  const [deleteError,setDeleteError]=useState('')
  const endpoint='/api/reports?account='+scope
  const first = !date && offset===0
  const {page:latestPage,error:latestError}=usePage<Report>(endpoint,0,refresh+revision)
  const filtered=usePage<Report>(endpoint+'&date='+date,offset,refresh+revision,!first)
  const page=first?latestPage:filtered.page
  const error=latestError || (!first && filtered.error)
  const latest=latestPage?.items.find(r=>!removed.includes(r.id))

  async function deleteReport(){
    if(!deleting||busy)return
    setBusy(true)
    setDeleteError('')
    try{
      const response=await fetch('/api/reports/'+deleting.id,{method:'DELETE'})
      if(!response.ok)throw Error((await response.json()).detail || 'Could not delete the report.')
      setRemoved(previous=>[...previous,deleting.id])
      setOffset(0)
      setRevision(value=>value+1)
      setDeleting(null)
    }catch(error){
      setDeleteError(error instanceof Error?error.message:'Could not delete the report.')
    }finally{setBusy(false)}
  }

  const older = page?.items.filter(r=>r.id!==latest?.id&&!removed.includes(r.id)) ?? []
  const day = (ts:number) => Math.floor((ts - 5*3600) / 86400) // Dashboard reports use fixed EST.
  const today = day(Date.now()/1000)
  function remove(report:Report, featured=false) {
    if (report.url.startsWith('/api/sample-report')) return null
    return <button data-sensitive className="graph-delete" title="Delete report"
      aria-label={'Delete report from '+stamp(report.ts)}
      onClick={()=>{setDeleteError('');setDeleting(report)}}>
      <Trash2 size={15}/>{featured && 'Delete report'}
    </button>
  }
  function preview(report:Report, featured=false) {
    return <button className="graph-preview" onClick={()=>setSelected(report)}
      aria-label={'Open report from '+stamp(report.ts)}>
      <img data-original={report.url} src={!featured && report.url.startsWith('/uploads/') ? report.url+'?thumb=true' : report.url}
        alt="Hourly report" loading={featured?'eager':'lazy'} decoding="async" fetchPriority={featured?'high':'low'}/>
    </button>
  }
  return <>
    <div className="graphs-layout">
      <section className="panel graph-latest">
        <header><h2>Latest hourly report</h2>{latest && remove(latest,true)}</header>
        {latestPage?.sync && <small className="report-caption">Revolution Macro · Discord sync · {latestPage.sync}</small>}
        {latest ? preview(latest,true) : <p className="table-empty">{!latestPage?'Loading latest report…':latestPage.sync==='Not connected'?'Connect this account’s Revolution hourly report channel under Macro Accounts → Discord.':'Waiting for a Revolution hourly graph. Check the hourly report webhook for this account.' }</p>}
      </section>
      <section className="panel graph-history">
        <header>
          <h2>Report gallery</h2>
          <CalendarFilter value={date} change={value=>{setDate(value);setOffset(0)}}/>
        </header>
        {error&&<p role="alert" className="notice">Report request failed. Retrying on the next refresh.</p>}
        {older.length ? <div className="graph-list" key={offset+date}>{older.map(report=>
          <article key={report.id}>
            {preview(report)}
            <footer>
              <time dateTime={new Date(report.ts*1000).toISOString()} title={stamp(report.ts)}>
                {(date || day(report.ts)!==today) && dateText(report.ts)+' · '}{clock(report.ts)}
              </time>
              {remove(report)}
            </footer>
          </article>)}</div>
          :page&&<p className="table-empty">No earlier hourly reports match this filter.</p>}
        {page&&<Pager offset={offset} more={page.more} step={24} next={setOffset}/>}
      </section>
    </div>
    {selected && <ImageViewer image={selected} close={()=>setSelected(null)}
      images={latest && (!date || page?.items.some(r=>r.id===latest.id) || selected.id===latest.id) ? [latest,...older] : older}/>}
    {deleting&&<Modal title="Delete hourly report?" close={()=>{if(!busy)setDeleting(null)}}>
      <p>Remove the graph from {stamp(deleting.ts)}?</p>
      {deleteError&&<p role="alert">{deleteError}</p>}
      <footer>
        <button autoFocus disabled={busy} onClick={()=>setDeleting(null)}>Cancel</button>
        <button className="danger" disabled={busy} onClick={()=>void deleteReport()}>Delete report</button>
      </footer>
    </Modal>}
  </>
}
