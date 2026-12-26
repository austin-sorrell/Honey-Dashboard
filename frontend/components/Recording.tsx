import { useEffect, useMemo, useState } from 'react'
import { Pause, Play, Upload } from 'lucide-react'
type Frame = {
  t: number
  x: number
  y: number
  token?: string
  action?: string
  score?: number
  buffs?: Record<string, number>
}
type Bounds = { left: number; right: number; top: number; bottom: number }
type Recording = { frames: Frame[]; bounds?: Bounds }
async function read(file: File): Promise<Recording> {
  const limit = 16 * 1024 * 1024
  if (file.size > limit) throw Error()
  const stream = file.name.endsWith('.gz')
    ? file.stream().pipeThrough(new DecompressionStream('gzip'))
    : file.stream()
  const reader = stream.getReader()
  let text = '',
    total = 0
  const decoder = new TextDecoder()
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    total += value.length
    if (total > limit) {
      await reader.cancel()
      throw Error()
    }
    text += decoder.decode(value, { stream: true })
  }
  const raw = JSON.parse(text + decoder.decode())
  const frames: Frame[] = Array.isArray(raw) ? raw : raw.frames
  const valid = (n: number) => Number.isFinite(n) && Math.abs(n) <= 1e8
  if (
    !Array.isArray(frames) ||
    frames.length < 2 ||
    frames.length > 50000 ||
    frames.some(
      (f, i) =>
        !valid(f.x) ||
        !valid(f.y) ||
        !valid(f.t) ||
        f.t < 0 ||
        (i && f.t < frames[i - 1].t) ||
        [f.token, f.action].some((k) => k != null && typeof k !== 'string') ||
        (f.score != null && !valid(f.score)) ||
        (f.buffs && Object.values(f.buffs).some((v) => !valid(v))),
    )
  )
    throw Error()
  const b = raw.bounds
  if (b && (![b.left, b.right, b.top, b.bottom].every(valid) || b.left >= b.right || b.bottom <= b.top))
    throw Error()
  return { frames, bounds: b }
}
export default function Recording() {
  const [record, set] = useState<Recording | null>(null),
    [idx, go] = useState(0),
    [playing, play] = useState(false),
    [error, warn] = useState(''),
    [busy, load] = useState(false)
  const map = useMemo(() => {
    if (!record) return null
    const { frames, bounds: b } = record
    let l = b?.left ?? Infinity,
      r = b?.right ?? -Infinity,
      t = b?.top ?? Infinity,
      d = b?.bottom ?? -Infinity
    const tokens = new Map<string, number>()
    let exits = 0,
      prev = false
    for (const f of frames) {
      l = Math.min(l, f.x)
      r = Math.max(r, f.x)
      t = Math.min(t, f.y)
      d = Math.max(d, f.y)
      if (f.token && f.action?.toLowerCase() === 'collect')
        tokens.set(f.token, (tokens.get(f.token) || 0) + 1)
      const out = !!b && (f.x < b.left || f.x > b.right || f.y < b.top || f.y > b.bottom)
      if (out && !prev) exits++
      prev = out
    }
    const scale = Math.min(550 / Math.max(0.01, r - l), 310 / Math.max(0.01, d - t))
    const x = (n: number) => 300 + scale * (n - (l + r) / 2),
      y = (n: number) => 180 + scale * (n - (t + d) / 2)
    const cells = new Map<number, number>()
    for (const f of frames) {
      const cell = Math.floor(x(f.x) / 15) + 40 * Math.floor(y(f.y) / 15)
      cells.set(cell, (cells.get(cell) || 0) + 1)
    }
    return {
      x,
      y,
      exits,
      tokens: [...tokens].sort((a, b) => b[1] - a[1]),
      cells: [...cells],
      max: Math.max(...cells.values()),
    }
  }, [record])
  useEffect(() => {
    if (!playing || !record) return
    const timer = setInterval(() => go((i) => Math.min(i + 1, record.frames.length - 1)), 120)
    return () => clearInterval(timer)
  }, [playing, record])
  useEffect(() => {
    if (record && idx === record.frames.length - 1) play(false)
  }, [idx, record])
  const f = record?.frames[idx],
    b = record?.bounds
  return (
    <section className="panel">
      <div className="gr-head">
        <h2>Position replay</h2>
        <label className="subtle-btn gr-file">
          <Upload size={15} />
          {busy ? 'Reading…' : 'Open recording'}
          <input
            disabled={busy}
            type="file"
            accept=".json,.airec,.gz"
            onChange={async (e) => {
              const file = e.target.files?.[0]
              if (!file) return
              e.target.value = ''
              play(false)
              load(true)
              warn('')
              set(null)
              go(0)
              try {
                set(await read(file))
              } catch {
                warn('This file is not compatible. Open native recordings in Revolution’s Test Bench.')
              } finally {
                load(false)
              }
            }}
          />
        </label>
      </div>
      <p>
        Explore position samples from a compatible JSON file. Plain Kettle logs have no coordinates.
        Files stay on this device.
      </p>
      {error && <p role="alert">{error}</p>}
      {record && map && f && (
        <div className="gr-columns">
          <div>
            <svg
              viewBox="0 0 600 360"
              role="img"
              aria-label="Position density, recent path and current location"
            >
              {map.cells.map(([k, v]) => (
                <rect
                  key={k}
                  x={(k % 40) * 15}
                  y={Math.floor(k / 40) * 15}
                  width="14"
                  height="14"
                  rx="3"
                  fill="#6db6ac"
                  opacity={0.18 + 0.74 * Math.sqrt(v / map.max)}
                />
              ))}
              {b && (
                <rect
                  x={map.x(b.left)}
                  y={map.y(b.top)}
                  width={map.x(b.right) - map.x(b.left)}
                  height={map.y(b.bottom) - map.y(b.top)}
                  stroke="currentColor"
                  fill="none"
                  strokeDasharray="6 4"
                />
              )}
              <polyline
                points={record.frames
                  .slice(Math.max(0, idx - 100), idx + 1)
                  .map((v) => map.x(v.x) + ',' + map.y(v.y))
                  .join(' ')}
                stroke="currentColor"
                strokeWidth="2"
                fill="none"
              />
              <circle cx={map.x(f.x)} cy={map.y(f.y)} r="7" fill="#fff" stroke="#222" strokeWidth="3" />
            </svg>
            <div className="gr-row">
              <button
                aria-label={playing ? 'Pause' : 'Play'}
                onClick={() => {
                  if (idx === record.frames.length - 1) go(0)
                  play(!playing)
                }}
              >
                {playing ? <Pause /> : <Play />}
              </button>
              <input
                type="range"
                aria-label="Frame"
                max={record.frames.length - 1}
                value={idx}
                onChange={(e) => {
                  play(false)
                  go(+e.target.value)
                }}
              />
              <b>{f.t.toFixed(1)}s</b>
            </div>
            <small>Brighter cells contain more samples. Playback advances one frame at a time.</small>
          </div>
          <div>
            <h3>{record.frames.length.toLocaleString()} samples</h3>
            <p>
              {b ? map.exits + ' excursions outside the supplied bounds' : 'No field bounds supplied'}
            </p>
            <div className="gr-line">
              <span>Decision</span>
              <b>
                {f.action || '—'} {f.token}
              </b>
            </div>
            <div className="gr-line">
              <span>Score</span>
              <b>{f.score ?? '—'}</b>
            </div>
            {Object.entries(f.buffs || {}).map(([k, v]) => (
              <div key={k} className="gr-line">
                <span>{k}</span>
                <b>{v}×</b>
              </div>
            ))}
            <h3>Collected tokens</h3>
            {map.tokens.length ? (
              map.tokens.map(([k, v]) => (
                <div key={k} className="gr-line">
                  <span>{k}</span>
                  <b>{v}</b>
                </div>
              ))
            ) : (
              <small>No collection events.</small>
            )}
          </div>
        </div>
      )}
      <details>
        <summary>Supported data</summary>
        <p>
          JSON or gzip JSON up to 16 MiB. Supply 2–50,000 frames in time order with seconds, x and y.
          Bounds, actions, tokens, scores and buffs are optional. Native .airec compatibility is
          unverified.
        </p>
        <code>
          {
            '{"bounds":{"left":0,"right":10,"top":0,"bottom":10},"frames":[{"t":0,"x":3,"y":2},{"t":1,"x":4,"y":1,"action":"collect","token":"Melody","score":12}]}'
          }
        </code>
      </details>
    </section>
  )
}
