import type { ReactNode } from 'react'

let lastTick = -Infinity
export function selectionTick() {
  const now = performance.now()
  if (now - lastTick < 180 || !navigator.vibrate || !matchMedia('(pointer:coarse)').matches) return
  lastTick = now
  navigator.vibrate(8)
}

export function PhoneDock({children}: {children: ReactNode}) {
  return <div className="phone-dock">
    <nav className="phone-tabs" aria-label="Quick navigation">
      {children}
    </nav>
  </div>
}
