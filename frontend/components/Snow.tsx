'use client'
import { useEffect, useRef } from 'react'

type Shelf = { el: Element; x: number; y: number; w: number; depth: number[] }
type Particle = {
  x: number
  y: number
  vx: number
  vy: number
  r: number
  life: number
}
type Ball = {
  x: number
  y: number
  r: number
  vx: number
  vy: number
  rest: Shelf | null
}
const clamp = (n: number, min: number, max: number) =>
  Math.min(max, Math.max(min, n))
const cell = 5

export function Snow() {
  const canvas = useRef<HTMLCanvasElement>(null),
    handle = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    const view = canvas.current!,
      grip = handle.current!,
      ctx = view.getContext('2d')
    if (!ctx) return
    const quiet = matchMedia('(prefers-reduced-motion: reduce)').matches
    let w = 0,
      h = 0,
      dirty = true,
      frame = 0,
      prev = 0,
      layout = 0,
      drag: number | null = null,
      ball: Ball | null = null
    let shelves: Shelf[] = [],
      flakes: Particle[] = [],
      spray: Particle[] = []
    const pack = new WeakMap<Element, number[]>()
    const flake = (initial = false): Particle => ({
      x: Math.random() * w,
      y: initial ? Math.random() * h : -5,
      vx: Math.random() * 12 - 6,
      vy: 28 + Math.random() * 53,
      r: 0.75 + Math.random() * 1.65,
      life: Math.random() * 6,
    })
    function resize() {
      w = innerWidth
      h = innerHeight
      const d = Math.min(devicePixelRatio, 1.5)
      view.width = w * d
      view.height = h * d
      ctx!.setTransform(d, 0, 0, d, 0, 0)
      flakes = Array.from(
        { length: quiet ? 0 : clamp(Math.round((w * h) / 8300), 45, 190) },
        () => flake(true),
      )
      dirty = true
    }
    function measure() {
      const next: Shelf[] = []
      document
        .querySelectorAll(
          '.workspace :is(.panel,.metric-strip,.lm-charts section,.lm-status,.lm aside,.honey-pollen-row,.profile-card)',
        )
        .forEach((el) => {
          const rect = el.getBoundingClientRect()
          if (rect.width < 50 || rect.top < 0 || rect.top > h + 15) return
          const x = rect.left + 11,
            y = rect.top + 1,
            width = rect.width - 22
          const n = Math.ceil(width / cell),
            depth = pack.get(el) ?? []
          while (depth.length < n) depth.push(1 + Math.random() * 2.3)
          depth.length = n
          pack.set(el, depth)
          const shelf = { el, x, y, w: width, depth }
          next.push(shelf)
          if (ball?.rest?.el === el) {
            ball.x += x - ball.rest.x
            ball.rest = shelf
            ball.y = y - ball.r
          }
        })
      if (ball?.rest && !next.includes(ball.rest)) ball = null
      shelves = next.sort((a, b) => a.y - b.y)
      dirty = false
    }
    function impact(
      x: number,
      from: number,
      to: number,
      r: number,
      skip?: Shelf,
    ) {
      return shelves.find(
        (s) =>
          s !== skip &&
          x >= s.x &&
          x <= s.x + s.w &&
          from + r <= s.y &&
          to + r >= s.y,
      )
    }
    function deposit(s: Shelf, x: number, amount: number) {
      const center = Math.floor((x - s.x) / cell)
      for (let j = -2; j <= 2; j++) {
        const i = center + j
        if (i >= 0 && i < s.depth.length)
          s.depth[i] = Math.min(
            11,
            s.depth[i] + amount * (1 - Math.abs(j) * 0.32),
          )
      }
    }
    function splat(b: Ball, s: Shelf) {
      const speed = clamp(Math.hypot(b.vx, b.vy) * 0.47, 75, 420)
      for (let i = 0; i < Math.min(65, b.r * 3); i++) {
        const theta = Math.random() * Math.PI,
          v = speed * (0.22 + Math.random() * 0.78)
        spray.push({
          x: b.x,
          y: s.y - 4,
          r: 0.7 + Math.random() * 2.6,
          vx: Math.cos(theta) * v + b.vx * 0.24,
          vy: -Math.sin(theta) * v,
          life: 0.32 + Math.random() * 0.64,
        })
      }
      spray = spray.slice(-140)
      for (let i = -b.r; i <= b.r; i += 3) deposit(s, b.x + i, 1.5)
      ball = null
    }
    let lastX = -1,
      lastY = -1,
      lastT = 0
    function move(e: PointerEvent) {
      const x = e.clientX,
        y = e.clientY
      if (ball && drag === e.pointerId) {
        const dt = Math.max(0.016, (e.timeStamp - lastT) / 1000)
        ball.vx = clamp((x - ball.x) / dt, -640, 640)
        ball.vy = clamp((y - ball.y) / dt, -560, 560)
        ball.x = x
        ball.y = y
      } else if (drag === null && (!ball || ball.rest)) {
        const s = shelves.find(
          (s) => x >= s.x && x < s.x + s.w && Math.abs(y - s.y + 4) < 12,
        )
        if (
          s &&
          (!ball || (ball.rest === s && Math.abs(ball.x - x) < ball.r + 35))
        ) {
          const from =
            Math.abs(lastY - y) < 20 && Math.abs(lastX - x) < 65 ? lastX : x
          const start = Math.max(
            0,
            Math.floor((Math.min(from, x) - s.x - 6) / cell),
          )
          const end = Math.min(
            s.depth.length - 1,
            Math.ceil((Math.max(from, x) - s.x + 6) / cell),
          )
          let area = 0
          for (let i = start; i <= end; i++) {
            area += s.depth[i] * cell
            s.depth[i] = 0
          }
          if (!ball && area > 4) ball = { x, y, r: 6, vx: 0, vy: 0, rest: s }
          if (ball) {
            ball.r = Math.min(29, Math.sqrt(ball.r ** 2 + area / Math.PI))
            ball.x = x
            ball.y = s.y - ball.r
          }
        }
      }
      lastX = x
      lastY = y
      lastT = e.timeStamp
    }
    function down(e: PointerEvent) {
      if (!ball || drag !== null || e.button !== 0) return
      e.preventDefault()
      grip.setPointerCapture(e.pointerId)
      drag = e.pointerId
      ball.rest = null
      lastT = e.timeStamp
    }
    function release(e: PointerEvent) {
      if (!ball || drag !== e.pointerId) return
      drag = null
      if (e.timeStamp - lastT > 70) ball.vx = ball.vy = 0
      ball.vy = Math.max(0, ball.vy * 0.4)
    }
    function dot(p: Particle) {
      ctx!.beginPath()
      ctx!.arc(p.x, p.y, p.r, 0, Math.PI * 2)
      ctx!.fill()
    }
    function animate(t: number) {
      frame = requestAnimationFrame(animate)
      if (t - prev < (quiet && !ball && !spray.length ? 150 : 22)) return
      const dt = Math.min(0.05, (t - prev) / 1000)
      prev = t
      if (dirty || t - layout > 400) {
        measure()
        layout = t
      }
      ctx!.clearRect(0, 0, w, h)
      ctx!.fillStyle = '#f2f8ff'
      for (const p of flakes) {
        const y = p.y
        p.y += dt * p.vy
        p.x += dt * (p.vx + 14 * Math.sin(t * 0.001 + p.life))
        const s = impact(p.x, y, p.y, p.r)
        if (s) deposit(s, p.x, 0.8 * p.r)
        if (s || p.y > h || p.x < 0 || p.x > w) {
          Object.assign(p, flake())
          continue
        }
        ctx!.globalAlpha = 0.2 + p.r * 0.24
        dot(p)
      }
      ctx!.globalAlpha = 0.94
      for (const s of shelves) {
        ctx!.beginPath()
        ctx!.moveTo(s.x, s.y)
        s.depth.forEach((v, i) => ctx!.lineTo(s.x + i * cell, s.y - v))
        ctx!.lineTo(s.x + s.w, s.y)
        ctx!.fill()
      }
      if (ball && !ball.rest && drag === null) {
        const b = ball,
          from = b.y
        b.vy += 1050 * dt
        b.y += b.vy * dt
        b.x += b.vx * dt
        const s = impact(b.x, from, b.y, b.r)
        if (s) splat(b, s)
        else if (b.y - b.r > h || b.x + b.r < 0 || b.x - b.r > w) ball = null
      }
      spray = spray.filter((p) => {
        const from = p.y
        p.vy += 900 * dt
        p.x += p.vx * dt
        p.y += p.vy * dt
        p.life -= dt
        const s = impact(p.x, from, p.y, p.r)
        if (s) deposit(s, p.x, p.r * 0.42)
        if (s || p.life <= 0 || p.y > h) return false
        ctx!.globalAlpha = Math.min(1, p.life * 4)
        dot(p)
        return true
      })
      grip.hidden = !ball
      if (ball) {
        grip.style.transform =
          'translate3d(' +
          (ball.x - ball.r) +
          'px,' +
          (ball.y - ball.r) +
          'px,0)'
        grip.style.width = grip.style.height = 2 * ball.r + 'px'
        grip.style.pointerEvents = ball.rest || drag !== null ? 'auto' : 'none'
      }
    }
    const drop = () => {
      if (ball?.rest) {
        ball.y -= 35
        ball.rest = null
      }
    }
    grip.addEventListener('snowdrop', drop)
    const invalidate = () => {
      dirty = true
    }
    resize()
    frame = requestAnimationFrame(animate)
    window.addEventListener('resize', resize)
    window.addEventListener('scroll', invalidate, true)
    window.addEventListener('pointermove', move, { passive: true })
    grip.addEventListener('pointerdown', down)
    grip.addEventListener('lostpointercapture', release)
    grip.addEventListener('pointerup', release)
    grip.addEventListener('pointercancel', release)
    return () => {
      cancelAnimationFrame(frame)
      grip.removeEventListener('snowdrop', drop)
      window.removeEventListener('resize', resize)
      window.removeEventListener('scroll', invalidate, true)
      window.removeEventListener('pointermove', move)
      grip.removeEventListener('pointerdown', down)
      grip.removeEventListener('lostpointercapture', release)
      grip.removeEventListener('pointerup', release)
      grip.removeEventListener('pointercancel', release)
    }
  }, [])
  return (
    <>
      <canvas className="beesmas-snow" aria-hidden ref={canvas} />
      <button
        type="button"
        hidden
        ref={handle}
        className="snowball"
        aria-label="Drop snowball"
        onClick={(e) => {
          if (e.detail === 0)
            handle.current?.dispatchEvent(new Event('snowdrop'))
        }}
      />
    </>
  )
}
