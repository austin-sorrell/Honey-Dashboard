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
export function useReleaseFeed(locked: boolean) {
  const [data, setData] = useState<{
    items: Release[]
    installed?: string
    updateFile?: string
    outdated?: boolean
    cached?: boolean
  }>({ items: [] })
  const [busy, setBusy] = useState(true)
  const [err, setErr] = useState(false)
  const [epoch, setEpoch] = useState(0)
  useEffect(() => {
    if (locked) return
    const ctl = new AbortController()
    let pending = false
    async function check(refresh = false) {
      if (pending || document.hidden) return
      pending = true
      setBusy(true)
      try {
        const res = await fetch('/api/releases?refresh=' + refresh, {
          signal: ctl.signal,
          cache: 'no-store',
        })
        if (!res.ok) throw Error()
        const next = await res.json()
        if (!ctl.signal.aborted) {
          setData(next)
          setErr(false)
        }
      } catch {
        if (!ctl.signal.aborted) setErr(true)
      } finally {
        pending = false
        if (!ctl.signal.aborted) setBusy(false)
      }
    }
    const poll = () => void check()
    void check(epoch > 0)
    const timer = setInterval(poll, 300000)
    document.addEventListener('visibilitychange', poll)
    return () => {
      ctl.abort()
      clearInterval(timer)
      document.removeEventListener('visibilitychange', poll)
    }
  }, [epoch, locked])
  return {
    ...data,
    outdated: !err && data.outdated,
    busy,
    err,
    refresh: () => setEpoch((n) => n + 1),
  }
}
type ReleaseFeed = ReturnType<typeof useReleaseFeed>

export function Releases({ feed }: { feed: ReleaseFeed }) {
  const [macro, setMacro] = useState(true)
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
      {macro ? <MacroReleases feed={feed} /> : <DashboardHistory />}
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

function MacroReleases({ feed }: { feed: ReleaseFeed }) {
  const { items, busy, cached, err, refresh, installed, outdated } = feed
  const [query, setQuery] = useState(''),
    [sort, setSort] = useState('newest')
  useWarning(err, 'GitHub releases are unavailable. Use Refresh to retry.')
  const filtered = items.filter((r) =>
    (r.name + ' ' + r.tag_name).toLowerCase().includes(query.toLowerCase()),
  )
  if (sort === 'oldest') filtered.reverse()
  return (
    <>
      <div className="view-toolbar">
        <span>
          {installed
            ? 'Installed ' + installed
            : busy
              ? 'Checking version…'
              : 'Installed version unknown'}
          {outdated && ' · Update available'}
          {cached && ' · Saved releases'}
        </span>
        <button className="subtle-btn" disabled={busy} onClick={refresh}>
          <RefreshCw size={14} />
          {busy ? 'Loading…' : 'Refresh'}
        </button>
      </div>
      {err && (
        <p role="alert">GitHub is unavailable. Use Refresh to try again.</p>
      )}
      {items.length ? (
        <ReleaseCard key={items[0].tag_name} feed={feed} release={items[0]} />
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

type Update = {
  phase: string
  percent?: number
  message?: string
  version?: string
  name?: string
}
function WindowsUpdate({
  feed,
  version,
}: {
  feed: ReleaseFeed
  version: string
}) {
  const [job, setJob] = useState<Update>({ phase: 'idle' })
  const [failure, setFailure] = useState('')
  const [starting, setStarting] = useState(false)
  const running = job.phase === 'downloading' || job.phase === 'waiting'
  const file = feed.updateFile
  useEffect(() => {
    let disposed = false
    let timer: ReturnType<typeof setTimeout>
    async function poll() {
      try {
        const response = await fetch('/api/releases/update', {
          cache: 'no-store',
        })
        if (!response.ok) throw Error()
        const current: Update = await response.json()
        if (disposed) return
        setJob(current)
        if (current.phase === 'done' && current.version === version && file)
          feed.refresh()
        if (['waiting', 'downloading'].includes(current.phase))
          timer = setTimeout(poll, 1200)
      } catch {
        if (!disposed && running) timer = setTimeout(poll, 3000)
      }
    }
    if (!starting) void poll()
    return () => {
      disposed = true
      clearTimeout(timer)
    }
  }, [starting, running, version])
  async function update() {
    setFailure('')
    setStarting(true)
    try {
      const res = await fetch(
        '/api/releases/update?version=' + encodeURIComponent(version),
        { method: 'POST', headers: { 'X-Dashboard-Command': '1' } },
      )
      const result = await res.json()
      if (!res.ok) throw Error(result.detail || 'Refresh releases and retry.')
      setJob(result)
    } catch (e) {
      setFailure(e instanceof Error ? e.message : 'Update unavailable.')
    } finally {
      setStarting(false)
    }
  }
  if (running || starting)
    return (
      <div role="status" className="revo-progress">
        {starting
          ? 'Checking release…'
          : job.phase === 'waiting'
            ? 'Close Revolution to finish. Dashboard will retry for up to 10 minutes.'
            : 'Downloading and verifying · ' + job.percent + '%'}
        <progress value={job.percent || 0} max={100} />
      </div>
    )
  if (!file)
    return job.phase === 'done' &&
      job.version === version &&
      feed.installed === version ? (
      <p role="status">Updated {job.name}. Open Revolution as usual.</p>
    ) : null
  return (
    <>
      <button
        className="windows-download"
        disabled={feed.busy || feed.err}
        onClick={update}
      >
        <Download size={16} />
        Update Revolution Macro
      </button>
      <small className="revo-target">
        Updates {file} in place and keeps a backup. Close Revolution to finish.
      </small>
      {(failure || job.phase === 'error') && <p role="alert">{failure || job.message}</p>}
    </>
  )
}

function ReleaseCard({
  release: r,
  feed,
}: {
  release: Release
  feed: ReleaseFeed
}) {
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
        <WindowsUpdate feed={feed} version={r.tag_name} />
        <a
          className={feed.updateFile ? 'macro-guide' : 'windows-download'}
          href={win?.url || r.html_url}
          rel="noreferrer"
          target="_blank"
        >
          <Download size={16} />
          {feed.updateFile
            ? 'Download EXE only'
            : win
              ? 'Download for Windows'
              : 'View release on GitHub'}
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
