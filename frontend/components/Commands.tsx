'use client'
import { useEffect, useState } from 'react'
import {
  Play,
  Pause,
  Square,
  Camera,
  ChartColumn,
  BookOpen,
  Copy,
  Check,
  Search,
  ArrowUpRight,
  Keyboard,
  Flower2,
  Terminal,
} from 'lucide-react'
import { Scope } from './model'

type Arg = {
  name: string
  required: boolean
  description: string
  choices: string[]
}
type Command = { name: string; description: string; args?: Arg[] }
type Catalog = { commands: Command[]; channel: string | null; status: string }
const primary = [
  ['start', 'Start or resume the active account.', 'F1'],
  ['pause', 'Pause the current task.', 'F2'],
  ['stop', 'End the current macro session.', 'F3'],
  ['screenshot', 'Request a screenshot from Revolution.'],
  ['report', 'Request a macro report.'],
  ['help', 'List commands supported by this bot.'],
]
const symbols = [Play, Pause, Square, Camera, ChartColumn, BookOpen]
const tools = [
  'Move Alt 1',
  'Move Alt 2',
  'Move Alt 3',
  'Open Field Picker',
  'Close Field Picker',
  'Execute Pattern',
]
const planter = ['Status image', 'Hold', 'Harvest', 'Smoke', 'Screenshot']
const docs = 'https://revolutionmacro.com/docs/'
export default function Commands({ scope }: { scope: Scope }) {
  const [catalog, set] = useState<Catalog>({
    commands: [],
    channel: null,
    status: scope === 'all' ? 'Guide' : 'Connecting…',
  })
  const [query, search] = useState(''),
    [prefix, change] = useState('/'),
    [copied, mark] = useState(''),
    [fallback, manual] = useState('')
  useEffect(() => {
    if (scope === 'all') return
    const controller = new AbortController()
    fetch('/api/commands/' + scope, {
      signal: controller.signal,
      cache: 'no-store',
    })
      .then((r) => {
        if (!r.ok) throw Error()
        return r.json()
      })
      .then((v) => {
        if (!controller.signal.aborted) set(v)
      })
      .catch(() => {
        if (!controller.signal.aborted)
          set((c) => ({ ...c, status: 'Bot unavailable' }))
      })
    return () => controller.abort()
  }, [scope])
  useEffect(() => {
    if (!copied) return
    const id = setTimeout(() => mark(''), 1500)
    return () => clearTimeout(id)
  }, [copied])
  async function copy(name: string) {
    manual('')
    try {
      await navigator.clipboard.writeText(name)
      mark(name)
    } catch {
      manual(name)
    }
  }
  const q = query.trim().toLowerCase().replace(/^[/!]/, '')
  const match = (...v: string[]) => v.join(' ').toLowerCase().includes(q)
  const linked = catalog.commands.length > 0
  const list = linked
    ? catalog.commands
    : primary.map(([name, description]) => ({ name, description }))
  const rows = list
    .filter((c) =>
      match(
        c.name,
        c.description,
        primary.find((p) => p[0] === c.name)?.[2] || '',
      ),
    )
    .sort((a, b) => rank(a.name) - rank(b.name) || a.name.localeCompare(b.name))
  function rank(name: string) {
    const i = primary.findIndex((p) => p[0] === name)
    return i < 0 ? 100 : i
  }
  const extra = tools.filter((t) =>
    match(t, 'hotkeys', t === 'Execute Pattern' ? 'Developer' : 'RBC Gather'),
  )
  const plans = planter.filter((t) => match(t, 'planter'))
  function tile(c: Command) {
    const i = rank(c.name),
      Icon = symbols[i] ?? Terminal,
      code = prefix + c.name
    return (
      <article className="panel cmd-tile" key={code}>
        <header>
          <Icon size={18} />
          <code>{code}</code>
          {primary[i]?.[2] && (
            <kbd title="Default Windows hotkey">{primary[i][2]}</kbd>
          )}
        </header>
        <p>{c.description}</p>
        {!!c.args?.length && (
          <details>
            <summary>Options ({c.args.length})</summary>
            {c.args.map((a) => (
              <p key={a.name}>
                <b>
                  {a.name}
                  {a.required ? ' · required' : ''}
                </b>{' '}
                {a.description} {a.choices.join(' · ')}
              </p>
            ))}
          </details>
        )}
        <button onClick={() => copy(code)} aria-label={'Copy ' + code}>
          {copied === code ? (
            <>
              <Check size={15} />
              Copied
            </>
          ) : (
            <>
              <Copy size={15} />
              Copy command
            </>
          )}
        </button>
      </article>
    )
  }
  return (
    <div className="cmd">
      <div className="cmd-tools">
        <label>
          <Search size={17} />
          <input
            type="search"
            value={query}
            onChange={(e) => search(e.target.value)}
            placeholder="Search commands or hotkeys"
            aria-label="Search commands"
          />
        </label>
        <select
          aria-label="Command format"
          value={prefix}
          onChange={(e) => change(e.target.value)}
        >
          <option value="/">Slash /</option>
          <option value="!">Prefix !</option>
        </select>
        <a
          href={catalog.channel || 'https://discord.com/channels/@me'}
          target="_blank"
          rel="noreferrer"
        >
          {catalog.channel ? 'Open bot channel' : 'Open Discord'}{' '}
          <ArrowUpRight size={16} />
        </a>
      </div>
      <div className="cmd-head">
        <h2>{linked ? 'Bot commands' : 'Quick commands'}</h2>
        <small>
          {catalog.status}
          {linked ? ' · ' + list.length : ''}
        </small>
      </div>
      <p>
        Copy a command and submit it in the Revolution bot channel.{' '}
        {prefix === '/'
          ? 'Select the matching slash command in Discord.'
          : 'Use this format only if the bot uses the default ! prefix.'}
      </p>
      {fallback && (
        <input
          className="cmd-manual"
          readOnly
          aria-label="Select and copy manually"
          value={fallback}
          onFocus={(e) => e.target.select()}
          autoFocus
        />
      )}
      {rows.length > 0 && <div className="cmd-grid">{rows.map(tile)}</div>}
      {!linked && plans.length > 0 && (
        <section className="panel cmd-block">
          <h2>
            <Flower2 size={18} />
            Planters
          </h2>
          <p>
            Run {prefix}help for the exact commands supported by your version.
          </p>
          <div>
            {plans.map((t) => (
              <span key={t}>{t}</span>
            ))}
          </div>
        </section>
      )}
      {extra.length > 0 && (
        <section className="panel cmd-block">
          <h2>
            <Keyboard size={18} />
            Local hotkeys
          </h2>
          <p>
            F1–F3 are defaults. Check Settings → Macro → Hotkeys for your
            bindings.
          </p>
          {extra.map((t) => (
            <div className="cmd-key" key={t}>
              <b>{t}</b>
              <small>
                {t === 'Execute Pattern'
                  ? 'Developer Mode · Macro → Hotkeys'
                  : 'Tools → RBC Gather → Hotkeys'}
              </small>
            </div>
          ))}
        </section>
      )}
      {!rows.length && !extra.length && (linked || !plans.length) && (
        <p>
          No matching commands.{' '}
          <button onClick={() => search('')}>Clear search</button>
        </p>
      )}
      <details className="panel cmd-block">
        <summary>Connect your Revolution bot</summary>
        <p>
          In Revolution, choose Status → Webhook → Bot. Enable Slash Commands
          and restrict access to your Discord user ID. For the complete
          registered list, set REVO_COMMAND_TOKEN, REVO_SERVER_ID and
          REVO_COMMAND_CHANNEL_{scope === 'all' ? 'MAIN' : scope.toUpperCase()}{' '}
          in the host’s private backend/.env and restart Dashboard. Keep the
          token private. Dashboard only reads command definitions.
        </p>
        <a
          target="_blank"
          rel="noreferrer"
          href={docs + 'settings/discord-webhook-and-bot/'}
        >
          Bot setup ↗
        </a>{' '}
        ·{' '}
        <a target="_blank" rel="noreferrer" href={docs + 'settings/hotkeys/'}>
          Hotkeys ↗
        </a>
      </details>
    </div>
  )
}
