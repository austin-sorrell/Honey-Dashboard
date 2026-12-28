import type { ReactNode } from 'react'

let lastTick = -Infinity
export function selectionTick() {
  const now = performance.now()
  if (now - lastTick < 180 || !matchMedia('(pointer:coarse)').matches) return
  lastTick = now
  if (navigator.vibrate?.(18)) return

  // iOS WebKit has no Vibration API. Request its system switch feedback
  // synchronously during the tap, including inside the modal More sheet.
  const input = document.createElement('input')
  if (!('switch' in input)) return
  input.type = 'checkbox'
  input.setAttribute('switch', '')
  input.tabIndex = -1
  const label = document.createElement('label')
  label.setAttribute('aria-hidden', 'true')
  label.style.cssText = 'position:fixed;top:0;left:0;opacity:0;pointer-events:none'
  label.append(input)
  const parent = document.querySelector('dialog[open]') ?? document.body
  parent.append(label)
  label.click()
  label.remove()
}

export function PhoneDock({children}: {children: ReactNode}) {
  return <div className="phone-dock">
    <nav className="phone-tabs" aria-label="Quick navigation">
      {children}
    </nav>
  </div>
}
