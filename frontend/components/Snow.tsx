'use client'
import { useLayoutEffect, useRef } from 'react'

type Shelf = {
  el: Element
  x: number
  y: number
  w: number
  height: number
  depth: number[]
  limit: number[]
  surface: HTMLCanvasElement
}
type Particle = {
  x: number
  y: number
  vx: number
  vy: number
  r: number
  life: number
}
type Ball = Omit<Particle, 'life'> & {
  above?: Ball
  below?: Ball
  rest: Shelf | null
  button: HTMLButtonElement
}
const clamp = (v: number, min: number, max: number) =>
  Math.max(min, Math.min(max, v))
const cell = 4
const fillTime = 30_000
const targets =
  '.panel,.metric-strip,.lm-charts section,.lm-status,.lm aside,.honey-pollen-row,.profile-row,.profile-create,.cmd-action,.cmd-output,.cmd-shortcuts details,.report-grid,.resource-card'

export function Snow() {
  const canvas = useRef<HTMLCanvasElement>(null),
    pack = useRef<HTMLDivElement>(null),
    grips = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const view = canvas.current!,
      layer = pack.current!,
      controls = grips.current!,
      root = view.parentElement!
    const ctx = view.getContext('2d')!
    if (!ctx) return
    const quiet = matchMedia('(prefers-reduced-motion: reduce)').matches
    let w = 0,
      h = 0,
      dpr = 1,
      frame = 0,
      prev = 0,
      dirty = true,
      left = 0,
      top = 0
    const shelves = new Map<Element, Shelf>(),
      changed = new Set<Shelf>(),
      balls = new Set<Ball>()
    let flakes: Particle[] = [],
      spray: Particle[] = []
    let held: Ball | null = null,
      pointer = -1,
      lastT = 0,
      lastX = -100,
      lastY = -100
    const invalidate = () => {
      dirty = true
    }
    const observer = new ResizeObserver(invalidate)
    observer.observe(root)
    const mutations = new MutationObserver(invalidate)
    const main = root.querySelector('main')!
    mutations.observe(main, { childList: true, subtree: true })
    const flake = (initial = false): Particle => ({
      x: Math.random() * w,
      y: initial ? Math.random() * h : -3,
      vx: Math.random() * 5 - 2.5,
      vy: 19 + Math.random() * 31,
      r: 0.45 + Math.random() * 0.72,
      life: Math.random() * 6.28,
    })
    function resize() {
      w = innerWidth
      h = innerHeight
      dpr = Math.min(devicePixelRatio, 2)
      view.width = w * dpr
      view.height = h * dpr
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      flakes = Array.from(
        { length: quiet ? 0 : clamp(Math.round((w * h) / 6200), 44, 340) },
        () => flake(true),
      )
      shelves.forEach((s) => changed.add(s))
      dirty = true
    }
    function remove(b: Ball) {
      if (held === b) held = null
      balls.delete(b)
      b.button.remove()
    }
    // Coordinates of settled snow are local to the page, so scrolling moves it natively.
    function measure() {
      const rect = root.getBoundingClientRect()
      left = rect.left + scrollX
      top = rect.top + scrollY
      const current = new Set<Element>()
      main.querySelectorAll(targets).forEach((el) => {
        const box = el.getBoundingClientRect()
        if (box.width < 50 || box.height < 20) return
        current.add(el)
        const x = box.left - rect.left + 12,
          y = box.top - rect.top,
          width = box.width - 24
        let s = shelves.get(el)
        if (!s) {
          const surface = document.createElement('canvas')
          layer.appendChild(surface)
          s = { el, x, y, w: 0, height: box.height, depth: [], limit: [], surface }
          shelves.set(el, s)
          observer.observe(el)
        }
        const shelf = s
        if (width !== s.w) {
          const n = Math.ceil(width / cell)
          while (s.depth.length < n) {
            const limit = 6 + Math.random() * 4
            s.limit.push(limit)
            s.depth.push(limit * Math.min(1, (lastFall - started) / fillTime))
          }
          s.depth.length = s.limit.length = n
          changed.add(s)
        }
        for (const b of balls)
          if (b.rest === shelf && !b.below) {
            b.x = x + ((b.x - s.x) * width) / (s.w || width)
            b.y = y - b.r
            positionStack(b)
          }
        s.x = x
        s.y = y
        s.height = box.height
        s.w = width
        s.surface.style.transform = 'translate(' + x + 'px,' + (y - 11) + 'px)'
      })
      for (const [el, s] of shelves)
        if (!current.has(el)) {
          observer.unobserve(el)
          s.surface.remove()
          shelves.delete(el)
          changed.delete(s)
          for (const b of balls) if (b.rest === s) remove(b)
        }
      dirty = false
    }
    function paint(s: Shelf) {
      const c = s.surface
      if (
        c.width !== Math.ceil(s.w * dpr) ||
        c.height !== Math.ceil(11 * dpr)
      ) {
        c.width = Math.ceil(s.w * dpr)
        c.height = Math.ceil(11 * dpr)
        c.style.width = s.w + 'px'
        c.style.height = '11px'
      }
      const pen = c.getContext('2d')!
      pen.setTransform(dpr, 0, 0, dpr, 0, 0)
      pen.clearRect(0, 0, s.w + 1, 12)
      pen.beginPath()
      pen.moveTo(0, 11)
      s.depth.forEach((v, i) => pen.lineTo(i * cell, 11 - v))
      pen.lineTo(s.w, 11)
      pen.fillStyle = '#f2f8ffeb'
      pen.fill()
    }
    function impact(x: number, from: number, to: number) {
      for (const s of shelves.values())
        if (from <= s.y && to >= s.y && x >= s.x && x < s.x + s.w) return s
    }
    function deposit(s: Shelf, x: number, amount: number) {
      const k = Math.floor((x - s.x) / cell)
      for (let j = -2; j <= 2; j++) {
        const i = k + j
        if (i >= 0 && i < s.depth.length)
          s.depth[i] = Math.min(
            s.limit[i],
            s.depth[i] + amount * (1 - Math.abs(j) * 0.32),
          )
      }
      changed.add(s)
    }
    function position(b: Ball) {
      const el = b.button
      el.style.transform =
        'translate3d(' + (b.x - b.r) + 'px,' + (b.y - b.r) + 'px,0)'
      el.style.width = el.style.height = 2 * b.r + 'px'
      el.style.pointerEvents = b.rest || held === b ? 'auto' : 'none'
    }
    function positionStack(base: Ball) {
      position(base)
      while (base.above) {
        const next = base.above
        next.x = base.x
        next.y = base.y - base.r - next.r
        position(next)
        base = next
      }
    }
    function detach(b: Ball) {
      // Close the gap when a ball is taken out of the middle.
      if (b.below) b.below.above = b.above
      if (b.above) {
        b.above.below = b.below
        b.above.y = b.y + b.r - b.above.r
        positionStack(b.above)
      }
      b.above = b.below = undefined
      b.rest = null
      b.vx = b.vy = 0
    }
    function stack(b: Ball, from: number, floor?: Shelf) {
      let target: Ball | undefined
      for (const top of balls) {
        if (!top.rest || top.above || Math.abs(top.x - b.x) > top.r + b.r * .65) continue
        const edge = top.y - top.r
        if (edge > b.y + b.r || from > top.y + top.r || (floor && edge > floor.y)) continue
        if (!target || edge < target.y - target.r) target = top
      }
      if (!target) return false
      b.rest = target.rest
      b.below = target
      target.above = b
      b.vx = b.vy = 0
      positionStack(target)
      return true
    }
    function make(s: Shelf, x: number) {
      const button = document.createElement('button')
      button.type = 'button'
      button.className = 'snowball'
      button.setAttribute('aria-label', 'Drop snowball')
      const b: Ball = { button, rest: s, x, y: s.y - 6, r: 6, vx: 0, vy: 0 }
      balls.add(b)
      controls.appendChild(button)
      button.onpointerdown = (e) => {
        if (held || e.button !== 0 || !b.rest) return
        e.preventDefault()
        button.setPointerCapture(e.pointerId)
        pointer = e.pointerId
        held = b
        detach(b)
        lastT = e.timeStamp
      }
      button.onclick = (e) => {
        if (!e.detail && b.rest) {
          detach(b)
          b.y -= 35
          position(b)
        }
      }
      button.onlostpointercapture = release
      return b
    }
    function move(e: PointerEvent) {
      const x = e.pageX - left,
        y = e.pageY - top
      if (held && pointer === e.pointerId) {
        const dt = Math.max(0.016, (e.timeStamp - lastT) / 1000)
        held.vx = clamp((x - held.x) / dt, -640, 640)
        held.vy = clamp((y - held.y) / dt, -560, 560)
        held.x = x
        held.y = y
        position(held)
      } else if (
        !held &&
        e.pointerType === 'mouse' &&
        !e.buttons &&
        !document.querySelector('dialog[open]')
      ) {
        for (const s of shelves.values()) {
          if (x < s.x || x >= s.x + s.w || y < s.y - 11 || y > s.y + 2) continue
          const from =
            Math.abs(lastY - y) < 16 && Math.abs(lastX - x) < 65 ? lastX : x
          let ball: Ball | undefined
          for (const b of balls)
            if (b.rest === s && !b.below && !b.above && Math.abs(b.x - from) < b.r + 9) {
              ball = b
              break
            }
          const start = Math.max(
            0,
            Math.floor((Math.min(from, x) - s.x - 5) / cell),
          )
          const end = Math.min(
            s.depth.length - 1,
            Math.ceil((Math.max(from, x) - s.x + 5) / cell),
          )
          let area = 0
          for (let i = start; i <= end; i++) {
            area += s.depth[i] * cell
            s.depth[i] = 0
          }
          if (area > 0) changed.add(s)
          if (!ball && area > 4) ball = make(s, x)
          if (ball) {
            ball.r = Math.min(26, Math.sqrt(ball.r ** 2 + area / Math.PI))
            ball.x = x
            ball.y = s.y - ball.r
            position(ball)
          }
          break
        }
      }
      lastX = x
      lastY = y
      lastT = e.timeStamp
    }
    function release(e: PointerEvent) {
      if (!held || pointer !== e.pointerId) return
      const b = held
      held = null
      if (stack(b, b.y)) return
      if (e.timeStamp - lastT > 70) b.vx = b.vy = 0
      b.vy = Math.max(0, b.vy * 0.4)
      position(b)
    }
    function splat(b: Ball, s: Shelf) {
      const speed = clamp(Math.hypot(b.vx, b.vy) * 0.47, 75, 420)
      for (let i = 0; i < Math.min(65, b.r * 3); i++) {
        const a = Math.random() * Math.PI,
          v = speed * (0.22 + Math.random() * 0.78)
        spray.push({
          x: b.x,
          y: s.y - 3,
          r: 0.4 + Math.random() * 1.1,
          vx: Math.cos(a) * v + b.vx * 0.24,
          vy: -Math.sin(a) * v,
          life: 0.32 + Math.random() * 0.64,
        })
      }
      spray = spray.slice(-200)
      for (let i = -b.r; i <= b.r; i += 3) deposit(s, b.x + i, 1.5)
      remove(b)
    }
    // Grow every ledge evenly, including those shielded by higher cards.
    // Only repaint changing ledges. Swept patches refill at the same rate.
    const started = performance.now()
    let lastFall = started
    function accumulate(t: number) {
      if (t - lastFall < 100) return
      const fraction = (t - lastFall) / fillTime
      lastFall = t
      for (const s of shelves.values()) {
        for (let i = 0; i < s.depth.length; i++) {
          if (s.depth[i] >= s.limit[i]) continue
          s.depth[i] = Math.min(s.limit[i], s.depth[i] + fraction * s.limit[i])
          changed.add(s)
        }
      }
    }
    function animate(t: number) {
      frame = requestAnimationFrame(animate)
      if (dirty) measure()
      accumulate(t)
      const dt = Math.min(0.05, (t - prev) / 1000)
      prev = t
      const dx = left - scrollX,
        dy = top - scrollY
      ctx.clearRect(0, 0, w, h)
      ctx.save()
      ctx.beginPath()
      ctx.rect(dx, dy, w, h + Math.abs(dy))
      ctx.clip()
      ctx.fillStyle = '#f3f7ff'
      for (const p of flakes) {
        const from = p.y
        p.y += dt * p.vy
        p.x += dt * (p.vx + 4 * Math.sin(t * 0.001 + p.life))
        const s = impact(p.x - dx, from + p.r - dy, p.y + p.r - dy)
        if (s || p.y > h || p.x < 0 || p.x > w) {
          Object.assign(p, flake())
          continue
        }
        ctx.globalAlpha = 0.22 + p.r * 0.36
        ctx.beginPath()
        ctx.ellipse(p.x, p.y, p.r * 0.72, p.r * 1.12, p.life, 0, 2 * Math.PI)
        ctx.fill()
      }
      for (const b of balls) {
        if (b.rest || b === held) continue
        const from = b.y
        b.vy += 1050 * dt
        b.y += b.vy * dt
        b.x += b.vx * dt
        const s = impact(b.x, from + b.r, b.y + b.r)
        if (b.vy >= 0 && stack(b, from, s)) continue
        if (s) splat(b, s)
        else if (b.y + dy - b.r > h || b.x + b.r < 0 || b.x + dx - b.r > w)
          remove(b)
        else position(b)
      }
      spray = spray.filter((p) => {
        const from = p.y
        p.vy += 900 * dt
        p.x += p.vx * dt
        p.y += p.vy * dt
        p.life -= dt
        const s = impact(p.x, from, p.y)
        if (s) deposit(s, p.x, p.r * 0.4)
        if (s || p.life <= 0 || p.y + dy > h) return false
        ctx.globalAlpha = Math.min(1, p.life * 4)
        ctx.beginPath()
        ctx.arc(p.x + dx, p.y + dy, p.r, 0, Math.PI * 2)
        ctx.fill()
        return true
      })
      // Even translucent or disabled cards should mask the background particles.
      for (const s of shelves.values()) {
        const y = s.y + dy
        if (y < h && y + s.height > 0)
          ctx.clearRect(s.x + dx - 12, y, s.w + 24, s.height)
      }
      ctx.restore()
      for (const s of changed) paint(s)
      changed.clear()
    }
    resize()
    frame = requestAnimationFrame(animate)
    window.addEventListener('resize', resize)
    window.addEventListener('pointermove', move, { passive: true })
    window.addEventListener('pointerup', release)
    window.addEventListener('pointercancel', release)
    const scroll = (e: Event) => {
      if (e.target !== document) dirty = true
    }
    window.addEventListener('scroll', scroll, true)
    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
      mutations.disconnect()
      window.removeEventListener('resize', resize)
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', release)
      window.removeEventListener('pointercancel', release)
      window.removeEventListener('scroll', scroll, true)
      layer.replaceChildren()
      controls.replaceChildren()
    }
  }, [])
  return (
    <>
      <canvas ref={canvas} className="beesmas-snow" aria-hidden />
      <div ref={pack} className="snow-pack" aria-hidden />
      <div ref={grips} className="snow-grips" />
    </>
  )
}
