'use client'
import { createPortal } from 'react-dom'
import { Snow } from './Snow'
import { useEffect, useRef, useState } from 'react'

const christmas = Date.parse('2026-12-25T00:00:00-05:00')

export function Beesmas() {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const outside = (event: PointerEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [open])
  const [now, setNow] = useState(0)
  useEffect(() => {
    if (!open) return
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [open])
  const [snow, toggle] = useState(false)
  const seconds = Math.max(0, Math.floor((christmas - now) / 1000))
  return (
    <div
      ref={box}
      className="notifications"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false)
      }}
      onKeyDown={(event) => {
        if (event.key === 'Escape') setOpen(false)
      }}
    >
      <button
        type="button"
        className="plain-icon"
        aria-label="Beesmas countdown"
        aria-expanded={open}
        aria-pressed={snow}
        title={snow ? 'Turn snow off' : 'Turn snow on'}
        onClick={() => {
          setNow(Date.now())
          setOpen(!snow)
          toggle(!snow)
        }}
      >
        <img
          key={Number(snow)}
          className={snow ? 'gift-shake' : undefined}
          src="/items/present.png"
          width={22}
          height={22}
          alt=""
        />
      </button>
      {snow && createPortal(<Snow />, document.body)}
      {open && (
        <section className="notice-history beesmas-countdown">
          <strong>Beesmas countdown</strong>
          <small>December 25, 2026 at midnight EST</small>
          <p>
            {now >= christmas
              ? 'Merry Christmas!'
              : `${Math.floor(seconds / 86400)}d ${Math.floor(seconds / 3600) % 24}h ${Math.floor(seconds / 60) % 60}m ${seconds % 60}s`}
          </p>
        </section>
      )}
    </div>
  )
}
