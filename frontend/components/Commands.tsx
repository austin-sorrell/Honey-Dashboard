'use client'
import { useState, useEffect, useRef } from 'react'
import {
  Camera,
  ChartColumn,
  Flower2,
  Activity,
  Clock3,
  Leaf,
  Map,
  MapPinOff,
  Navigation,
  Route,
  Terminal,
  ChevronRight,
  ScrollText,
} from 'lucide-react'
import { Account, Scope, Data, Report, compact, duration, stamp } from './model'
import { ImageViewer } from './ImageViewer'

const tools = [
  ['shot', 'Take screenshot', 'Capture Roblox now', Camera],
  ['status', 'Session status', 'Task, uptime and honey', Activity],
  ['planters', 'Planter status', 'Fields, nectar and harvest times', Flower2],
  ['report', 'Hourly report', 'View the latest saved graph', ChartColumn],
  ['effects', 'Buffs & nectar', 'Last recorded values', Leaf],
  ['history', 'Planter history', 'Planting and harvest log', Clock3],
  ['runs', 'Gathering runs', 'Recent fields and gains', Route],
  ['logs', 'Recent events', 'Latest macro messages', ScrollText],
] as const
const keys = [
  ['picker-open', 'Open field picker', Map],
  ['picker-close', 'Close field picker', MapPinOff],
  ['move-1', 'Move Alt 1', Navigation],
  ['move-2', 'Move Alt 2', Navigation],
  ['move-3', 'Move Alt 3', Navigation],
  ['pattern', 'Execute pattern', Terminal],
] as const
type Row = [string, string]
type ImageInfo = Pick<Report, 'account' | 'original' | 'url' | 'ts' | 'kind'>
export default function Commands({ scope }: { scope: Scope }) {
  return scope === 'all' ? (
    <p>Select an account to run commands.</p>
  ) : (
    <Panel slot={scope} />
  )
}
function Panel({ slot }: { slot: Account }) {
  const [busy, setBusy] = useState(''),
    [message, say] = useState(''),
    [error, fail] = useState(false)
  const [rows, show] = useState<Row[]>([]),
    [image, view] = useState<ImageInfo | null>(null)
  const active = useRef<AbortController | null>(null)
  const pref = 'dashboard.keys.' + slot
  const [armed, arm] = useState(false)
  useEffect(() => {
    arm(localStorage.getItem(pref) === 'yes')
    return () => active.current?.abort()
  }, [pref])
  async function read(path: string, method = 'GET') {
    const res = await fetch('/api/' + path, {
      method,
      cache: 'no-store',
      signal: active.current?.signal,
      headers: { 'X-Dashboard-Command': '1' },
    })
    const value = await res.json()
    if (!res.ok)
      throw new Error(
        typeof value.detail === 'string' ? value.detail : 'Request failed.',
      )
    return value
  }
  async function run(id: string, label: string, key?: number) {
    if (busy) return
    const controller = new AbortController()
    active.current = controller
    setBusy(id)
    fail(false)
    show([])
    say(label + '…')
    try {
      if (key) {
        say(label + ' · Sending to ' + slot + '…')
        await read('commands/' + slot + '/' + id, 'POST')
        say(
          label +
            ' · Ctrl + Shift + ' +
            key +
            ' sent. Check Revolution for the result.',
        )
        return
      }
      if (id === 'shot') {
        const path = 'live/' + slot
        const request = await read(path, 'POST')
        for (let n = 0; n < 46; n++) {
          await new Promise((r) => setTimeout(r, 1000))
          const result = await read(path)
          if (result.latest?.id === request.id) {
            view({
              account: slot,
              kind: 'Screenshot',
              original: slot + '-screenshot.jpg',
              url: '/api/' + path + '/' + request.id,
              ts: result.latest.requested,
            })
            say('Saved to Screenshots')
            return
          }
          if (
            result.status?.id === request.id &&
            result.status.state === 'failed'
          )
            throw new Error(result.status.error || 'Capture failed.')
        }
        throw new Error(
          'Capture timed out. Check the selected Windows desktop.',
        )
      }
      if (id === 'report') {
        const latest: Report = (await read('reports?account=' + slot)).items[0]
        if (!latest) throw new Error('No saved hourly report for this account.')
        view(latest)
        say('Latest hourly report · ' + stamp(latest.ts))
        return
      }
      let result: Row[] = []
      if (id === 'history' || id === 'runs') {
        const data = await read('gathering/' + slot + '?period=24h')
        if (id === 'history')
          result = data.planters
            .slice(0, 20)
            .map((p: { text: string; ts: number }) => [p.text, stamp(p.ts)])
        else
          result = data.runs
            .slice(0, 15)
            .map((r: { field: string; start: number; gain: number | null }) => [
              r.field + ' · ' + stamp(r.start),
              compact(r.gain),
            ])
      } else {
        const data: Data = await read(
          'analytics?account=' +
            slot +
            '&range=24h' +
            (id === 'status' ? '&brief=true' : ''),
        )
        const a = data.accounts.find((x) => x.id === slot)
        if (id === 'status' && a)
          result = [
            ['Account', a.name],
            ['State', a.health],
            ['Last task', a.task || '—'],
            ['Active time', duration(a.uptime)],
            ['Session honey', compact(a.session)],
            ['Honey / hour', compact(a.hph)],
            ['Last update', stamp(a.last)],
          ]
        if (id === 'planters')
          result = (data.incoming_planters || [])
            .filter((p) => p.account === slot)
            .map((p) => [
              p.name + ' · ' + p.field,
              p.nectar +
                ' · ' +
                (data.now - p.reported > 3900
                  ? 'Outdated'
                  : p.harvest > 0
                    ? stamp(p.harvest)
                    : 'Time unknown'),
            ])
        if (id === 'planters' && !result.length) {
          const data = await read('gathering/' + slot + '?period=24h')
          const report = data.reports.find(
            (r: { planters?: Record<string, number> }) =>
              Object.keys(r.planters || {}).length,
          )
          if (report) {
            result.push(['Hourly reading', stamp(report.ts)])
            for (const [name, value] of Object.entries(report.planters))
              result.push([name, value + '%'])
          } else
            result = data.planters
              .slice(0, 6)
              .map((p: { text: string; ts: number }) => [p.text, stamp(p.ts)])
        }
        if (id === 'logs')
          result = data.events
            .filter((e) => e.account === slot)
            .slice(0, 20)
            .map((e) => [e.summary, stamp(e.ts)])
        if (id === 'effects') {
          const e = data.effects.find((x) => x.account === slot)
          if (e)
            result.push(
              ['Hourly reading', stamp(e.end)],
              ...Object.entries(e.buffs).map(([k, v]): Row => [k, v + '×']),
            )
          for (const [k, v] of Object.entries(data.nectars))
            if (v != null) result.push([k, v + '%'])
        }
      }
      show(result)
      say(
        result.length
          ? label
          : 'No recorded data for ' + label.toLowerCase() + '.',
      )
    } catch (e) {
      if (!controller.signal.aborted) {
        fail(true)
        say(e instanceof Error ? e.message : 'Could not reach Dashboard.')
      }
    } finally {
      setBusy('')
    }
  }
  return (
    <div className="cmd">
      <div className="cmd-grid">
        {tools.map(([id, title, detail, Icon]) => (
          <button
            className="cmd-action"
            key={id}
            disabled={!!busy}
            onClick={() => run(id, title)}
          >
            <Icon size={21} />
            <span>
              {title}
              <small>{busy === id ? 'Working…' : detail}</small>
            </span>
            <ChevronRight size={16} />
          </button>
        ))}
      </div>
      <div className="cmd-result" role="status" data-error={error}>
        {message || 'Choose a command for the selected account.'}
      </div>
      {rows.length > 0 && (
        <dl className="cmd-output">
          {rows.map(([k, v], i) => (
            <div key={i}>
              <dt>{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
      )}
      <section className="cmd-shortcuts">
        <h2>Revolution shortcuts</h2>
        <details open={!armed}>
          <summary>Set up this desktop</summary>
          <p>
            In Revolution, open Tools → RBC Gather → Hotkeys. Record the
            combinations below for the actions you use. Move Alt uses the field
            queued in the picker. Execute Pattern is under Settings → Macro →
            Hotkeys in Developer Mode.
          </p>
          <p>
            Keep Roblox or Revolution in front on that Windows desktop. Only use
            buttons you have bound. Windows can confirm delivery, but Revolution
            does not report completion.
          </p>
          <label>
            <input
              type="checkbox"
              checked={armed}
              onChange={(e) => {
                localStorage.setItem(pref, e.target.checked ? 'yes' : 'no')
                arm(e.target.checked)
              }}
            />{' '}
            Enable shortcuts for this account on this browser
          </label>
        </details>
        <div className="cmd-grid">
          {keys.map(([id, title, Icon], i) => (
            <button
              key={id}
              className="cmd-action"
              disabled={!armed || !!busy}
              onClick={() => run(id, title, i + 1)}
            >
              <Icon size={20} />
              <span>
                {title}
                <small>
                  {busy === id ? 'Sending…' : 'Ctrl + Shift + ' + (i + 1)}
                </small>
              </span>
            </button>
          ))}
        </div>
        <p>
          Planter Hold, Harvest and Smoke have no documented local shortcut.
          Dashboard can show planter readings and history.
        </p>
      </section>
      {image && (
        <ImageViewer image={image} images={[image]} close={() => view(null)} />
      )}
    </div>
  )
}
