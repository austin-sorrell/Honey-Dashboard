'use client'
import { useEffect, useState } from 'react'
import { Check, Copy, Download, RefreshCw } from 'lucide-react'
import { useWarning } from './Feedback'
import history from './history.json'
import { stamp } from './model'
type Release = {
  tag_name: string
  name: string
  html_url: string
  published_at: string
  notes?: string[]
  downloads?: Partial<
    Record<
      'exe' | 'dmg' | 'flatpak',
      { name: string; url: string; size: number; checksum?: string }
    >
  >
}
export function Releases() {
  const [macro, setMacro] = useState(false)
  return (
    <>
      <div className="account-tabs">
        <button aria-pressed={!macro} onClick={() => setMacro(false)}>
          Dashboard
        </button>
        <button aria-pressed={macro} onClick={() => setMacro(true)}>
          Revolution Macro
        </button>
      </div>
      {macro ? <MacroReleases /> : <DashboardHistory />}
    </>
  )
}

function DashboardHistory() {
  const [query, setQuery] = useState('')
  const [oldest, setOldest] = useState(false)
  const rows = history.filter(([version, note]) =>
    ('v' + version + ' ' + note)
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  )
  if (oldest) rows.reverse()
  return (
    <section className="panel release-table">
      <div className="panel-head">
        <h2>Dashboard history</h2>
        <small>
          <span className="web-version">Installed v{history[0][0]}</span>
          <span className="ios-version">iOS v1.0</span>
        </small>
      </div>
      <div className="release-filters">
        <input
          className="release-search"
          type="search"
          aria-label="Search dashboard versions"
          placeholder="Search versions…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <button className="subtle-btn" onClick={() => setOldest(!oldest)}>
          {oldest ? 'Oldest first' : 'Newest first'}
        </button>
      </div>
      <p>
        Source snapshots begin at v1.5.19. Earlier entries are from local
        records, with gaps where records are missing.
      </p>
      <dl className="build-history">
        {rows.map(([version, note]) => (
          <div key={version}>
            <dt>v{version}</dt>
            <dd>{note}</dd>
          </div>
        ))}
      </dl>
      {!rows.length && <p>No matching versions.</p>}
    </section>
  )
}

function MacroReleases() {
  const [items, setItems] = useState<Release[]>([]),
    [epoch, setEpoch] = useState(0),
    [busy, setBusy] = useState(true),
    [cached, setCached] = useState(false),
    [err, setErr] = useState(false),
    [query, setQuery] = useState(''),
    [sort, setSort] = useState('newest')
  useEffect(() => {
    const ctl = new AbortController()
    setBusy(true)
    fetch('/api/releases?refresh=' + (epoch > 0), { signal: ctl.signal })
      .then((r) => {
        if (!r.ok) throw Error()
        return r.json()
      })
      .then((d) => {
        setItems(d.items)
        setCached(Boolean(d.cached))
        setErr(false)
      })
      .catch(() => {
        if (!ctl.signal.aborted) setErr(true)
      })
      .finally(() => {
        if (!ctl.signal.aborted) setBusy(false)
      })
    return () => ctl.abort()
  }, [epoch])
  useWarning(err, 'GitHub releases are unavailable. Use Refresh to retry.')
  const filtered = items.filter((r) =>
    (r.name + ' ' + r.tag_name).toLowerCase().includes(query.toLowerCase()),
  )
  if (sort === 'oldest') filtered.reverse()
  return (
    <>
      <div className="view-toolbar">
        <span>
          {cached ? 'Saved GitHub releases' : 'nosyliam / revolution-macro'}
        </span>
        <button
          className="subtle-btn"
          disabled={busy}
          onClick={() => setEpoch(epoch + 1)}
        >
          <RefreshCw size={14} />
          {busy ? 'Loading…' : 'Refresh'}
        </button>
      </div>
      {err && (
        <p role="alert">GitHub is unavailable. Use Refresh to try again.</p>
      )}
      {items.length ? (
        <ReleaseCard key={items[0].tag_name} release={items[0]} />
      ) : (
        busy && <p role="status">Loading latest release…</p>
      )}
      <section className="panel release-table">
        <div className="panel-head">
          <h2>All releases</h2>
          <small>{items.length} releases</small>
        </div>
        <div className="release-filters">
          <input
            className="release-search"
            aria-label="Search releases"
            placeholder="Search version or title…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <select
            className="release-sort"
            aria-label="Sort releases"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
          </select>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                {['Version', 'Title', 'Published'].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => (
                <tr key={r.tag_name}>
                  <td>{r.tag_name}</td>
                  <td>
                    <a href={r.html_url} target="_blank" rel="noreferrer">
                      {r.name || r.tag_name}
                    </a>
                  </td>
                  <td>{stamp(Date.parse(r.published_at) / 1000)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!filtered.length && !busy && (
          <p className="table-empty">No matching releases.</p>
        )}
      </section>
    </>
  )
}

function ReleaseCard({ release: r }: { release: Release }) {
  const version = r.tag_name.replace(/^v/i, '')
  const date = new Date(r.published_at).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  })
  const win = r.downloads?.exe
  const [copied, mark] = useState(false)
  const [manual, show] = useState(false)
  useEffect(() => {
    if (copied) {
      const id = setTimeout(() => mark(false), 1800)
      return () => clearTimeout(id)
    }
  }, [copied])
  async function copy() {
    if (!win?.checksum) return
    try {
      await navigator.clipboard.writeText(win.checksum)
      mark(true)
      show(false)
    } catch {
      show(true)
    }
  }
  const size = (bytes: number) => (bytes / 1048576).toFixed(1) + ' MB'
  return (
    <section
      className="panel macro-release"
      aria-label="Latest Revolution Macro release"
    >
      <div className="macro-downloads">
        <header>
          <span>
            <img src="/revolution-logo.png" width="44" height="44" alt="" />
          </span>
          <div>
            <h2>Revolution Macro</h2>
            <time dateTime={r.published_at}>
              {version} · {date}
            </time>
          </div>
        </header>
        <a
          className="windows-download"
          href={win?.url || r.html_url}
          rel="noreferrer"
          target="_blank"
        >
          <Download size={16} />
          {win ? 'Download for Windows' : 'View release on GitHub'}
        </a>
        {win && (
          <div className="macro-check">
            <small>
              {win.name} · {size(win.size)}
            </small>
            {win.checksum && (
              <button
                onClick={copy}
                title="Copy SHA-256 checksum"
                aria-live="polite"
              >
                {copied ? <Check size={14} /> : <Copy size={14} />}
                {copied ? 'Copied' : 'Copy checksum'}
              </button>
            )}
            {manual && (
              <input
                aria-label="SHA-256 checksum"
                value={win.checksum}
                readOnly
                autoFocus
                onFocus={(e) => e.target.select()}
              />
            )}
          </div>
        )}
        {(['dmg', 'flatpak'] as const).map((ext) => {
          const file = r.downloads?.[ext]
          const os = ext === 'dmg' ? 'Mac' : 'Linux'
          return (
            file && (
              <div className="macro-other" key={ext}>
                <div>
                  <strong>{os}</strong>
                  <small>
                    {file.name} · {size(file.size)}
                  </small>
                </div>
                <a
                  href={file.url}
                  aria-label={'Download for ' + os}
                  target="_blank"
                  rel="noreferrer"
                >
                  Download
                </a>
              </div>
            )
          )
        })}
        <a
          className="macro-guide"
          href="https://revolutionmacro.com/docs/getting-started/install-windows/"
          target="_blank"
          rel="noreferrer"
        >
          Windows install guide
        </a>
      </div>
      <div className="macro-notes">
        <h3>What's new in {version}</h3>
        {r.notes?.length ? (
          <ul>
            {r.notes.map((line, i) => (
              <li key={i}>{line}</li>
            ))}
          </ul>
        ) : (
          <a href={r.html_url} target="_blank" rel="noreferrer">
            View release notes on GitHub
          </a>
        )}
      </div>
    </section>
  )
}
