'use client'
import { useEffect, useState } from 'react'
import {
  ArrowUpRight,
  Bug,
  ChevronRight,
  Coffee,
  Gamepad2,
  LayoutGrid,
  Lock,
  Radio,
  Search,
  Server,
  Sprout,
  Users,
  Wind,
} from 'lucide-react'

const host = 'https://groups.beeswarm.live'
const boards = [
  ['Groups', Users, '/'],
  ['Hangouts', Coffee, '/hangouts'],
  ['Macro Servers', Server, '/servers'],
  ['Private Servers', Lock, '/private'],
] as const
const types = {
  'puff-run': ['Puff Runs', '/puffshrooms', Users, '#ecb55c'],
  'sprout-party': ['Sprouts', '/sprout-parties', Sprout, '#73d293'],
  'windy-bee': ['Windy Bee', '/windy-bee', Wind, '#9ed3f5'],
  stickbug: ['Stick Bug', '/stick-bug', Bug, '#cbad88'],
  'retro-swarm': ['Retro Swarm', '/retro-swarm', Gamepad2, '#c1a0ff'],
  chill: ['Hangout', '/hangouts', Coffee, '#e4c475'],
  'macro-server': ['Macro Server', '/servers', Server, '#7fb2ed'],
  'private-server': ['Private Server', '/private', Lock, '#abb3c4'],
} as const
type Kind = keyof typeof types
type Group = {
  id: string
  title: string
  type: Kind
  region: string
  players: number
  capacity: number
  full: boolean
  approval: boolean
  active: number
  level: number
  preferred: boolean
  slots: { field: string; filled: number; capacity: number }[]
}
type Feed = {
  groups: Group[]
  updated: number
  stale: boolean
  partial: boolean
}
const fields = new Set(
  'bamboo blue-flower cactus clover coconut dandelion mountain-top mushroom pepper pine-tree pineapple pumpkin rose spider strawberry stump sunflower'.split(
    ' ',
  ),
)
function age(t: number) {
  const s = Math.max(0, Math.floor(Date.now() / 1000) - t)
  return s < 60
    ? s + 's'
    : s < 3600
      ? Math.floor(s / 60) + 'm'
      : s < 86400
        ? Math.floor(s / 3600) + 'h'
        : Math.floor(s / 86400) + 'd'
}

function Listing({ g }: { g: Group }) {
  const [name, path, Icon, color] = types[g.type]
  return (
    <a
      className="gf-row"
      href={host + path + '?groupId=' + g.id}
      target="_blank"
      rel="noopener noreferrer"
    >
      <span className="gf-symbol" style={{ color }}>
        {g.type === 'puff-run' ? (
          <img width="26" height="26" src="/items/mushroom.png" alt="" />
        ) : (
          <Icon size={21} />
        )}
      </span>
      <div className="gf-info">
        <div>
          <strong>{g.title || name}</strong>
          {g.region && <small>{g.region}</small>}
        </div>
        <span>
          {name} · {age(g.active)}
          {g.level > 0 &&
            ' · Lv. ' + g.level + (g.preferred ? ' preferred' : '+')}
        </span>
      </div>
      <div className="gf-fields">
        {g.slots.map(({ field, filled, capacity }, i) => {
          const label =
            field.replaceAll('-', ' ') + ' · ' + filled + '/' + capacity
          return fields.has(field) ? (
            <img
              key={i}
              src={'/items/' + field + '.png'}
              width="26"
              height="26"
              alt={label}
              title={label}
              style={{ opacity: filled ? 1 : 0.42 }}
            />
          ) : (
            <span key={i}>{field}</span>
          )
        })}
      </div>
      <span className="gf-cap">
        {g.capacity <= 8 &&
          Array.from({ length: g.capacity }, (_, i) => (
            <i key={i} className={i < g.players ? 'taken' : ''} />
          ))}
        <span>
          {g.players}
          {g.capacity > 0 && '/' + g.capacity}
        </span>
      </span>
      <span
        className={
          'gf-status ' + (g.full ? 'full' : g.approval ? 'approval' : '')
        }
      >
        {g.full ? 'Full' : g.approval ? 'Approval' : 'Open'}
      </span>
      <ChevronRight size={16} />
    </a>
  )
}

export default function GroupFinder() {
  const [tab, setTab] = useState(0),
    [kind, setKind] = useState(''),
    [q, setQ] = useState('')
  const [region, setRegion] = useState(''),
    [hide, setHide] = useState(false),
    [limit, setLimit] = useState(60)
  const [feed, setFeed] = useState<Feed>(),
    [error, setError] = useState(false)
  const board = tab < 2 ? 'run' : tab === 2 ? 'macro-server' : 'private-server'
  useEffect(() => {
    const ctl = new AbortController()
    let busy = false
    async function poll() {
      if (document.hidden || busy) return
      busy = true
      try {
        const r = await fetch('/api/groups?board=' + board, {
          signal: ctl.signal,
          cache: 'no-store',
        })
        if (!r.ok) throw Error()
        const data: Feed = await r.json()
        if (!ctl.signal.aborted) {
          setFeed(data)
          setError(data.stale)
        }
      } catch {
        if (!ctl.signal.aborted) setError(true)
      } finally {
        busy = false
      }
    }
    poll()
    const id = setInterval(poll, board === 'run' ? 30000 : 100000)
    document.addEventListener('visibilitychange', poll)
    return () => {
      ctl.abort()
      clearInterval(id)
      document.removeEventListener('visibilitychange', poll)
    }
  }, [board])
  const rows = (feed?.groups || []).filter((g) => {
    if (tab === 1) return g.type === 'chill'
    if (tab !== 0) return g.type === board
    return g.type !== 'chill' && (!kind || g.type === kind)
  })
  const list = rows.filter(
    (g) =>
      (!hide || !g.full) &&
      (!region || region === g.region) &&
      [
        g.title,
        g.region,
        types[g.type][0],
        ...g.slots.map((s) => s.field.replaceAll('-', ' ')),
      ]
        .join(' ')
        .toLowerCase()
        .includes(q.trim().toLowerCase()),
  )
  const reset = () => {
    setKind('')
    setRegion('')
    setQ('')
    setHide(false)
    setLimit(60)
  }
  return (
    <div className="gf">
      <div className="gf-tabs">
        {boards.map(([name, Icon], i) => (
          <button
            key={name}
            aria-pressed={tab === i}
            onClick={() => {
              if (tab === i) return
              if (tab >= 2 || i >= 2) {
                setFeed(undefined)
                setError(false)
              }
              reset()
              setTab(i)
            }}
          >
            <Icon size={16} />
            {name}
          </button>
        ))}
        <a
          href={host + boards[tab][2]}
          target="_blank"
          rel="noopener noreferrer"
        >
          Public board <ArrowUpRight size={15} />
        </a>
      </div>
      {!tab && (
        <div className="gf-tabs gf-types">
          <button aria-pressed={!kind} onClick={() => setKind('')}>
            <LayoutGrid size={15} />
            All
          </button>
          {Object.entries(types)
            .slice(0, 5)
            .map(([id, [name, , Icon, color]]) => (
              <button
                key={id}
                aria-pressed={kind === id}
                onClick={() => setKind(id)}
              >
                {id === 'puff-run' ? (
                  <img
                    width="18"
                    height="18"
                    src="/items/mushroom.png"
                    alt=""
                  />
                ) : (
                  <Icon color={color} size={16} />
                )}
                {name}
              </button>
            ))}
        </div>
      )}
      <div className="gf-tools">
        <label>
          <Search size={16} />
          <input
            type="search"
            placeholder="Search groups or fields"
            aria-label="Search groups or fields"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </label>
        <select
          aria-label="Region"
          value={region}
          onChange={(e) => setRegion(e.target.value)}
        >
          <option value="">All regions</option>
          {Array.from(
            new Set([region, ...(feed?.groups || []).map((g) => g.region)]),
          )
            .filter(Boolean)
            .sort()
            .map((r) => (
              <option key={r}>{r}</option>
            ))}
        </select>
        <button aria-pressed={hide} onClick={() => setHide(!hide)}>
          Hide full
        </button>
      </div>
      <div className="gf-summary" role="status">
        <span>
          {feed
            ? list.length +
              ' ' +
              (tab < 2 ? 'groups' : 'servers') +
              (feed.partial ? ' · Partial list' : '')
            : error
              ? 'Board unavailable'
              : 'Loading groups…'}
        </span>
        <span>
          <Radio size={14} />
          {error
            ? 'Updates paused · Retrying…'
            : feed
              ? 'Updated ' + age(feed.updated) + ' ago'
              : 'beeswarm.live'}
        </span>
      </div>
      {list.slice(0, limit).map((g) => (
        <Listing key={g.id} g={g} />
      ))}
      {list.length > limit && (
        <button onClick={() => setLimit(limit + 60)}>Show more</button>
      )}
      {feed && !list.length && (
        <div className="panel gf-empty">
          No matching listings. <button onClick={reset}>Reset filters</button>
        </div>
      )}
      <small>
        Listings from beeswarm.live. Open a listing to check requirements and
        join on the public board.
      </small>
    </div>
  )
}
