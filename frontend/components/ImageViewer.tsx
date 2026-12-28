'use client'
import { useLayoutEffect, useRef, useState } from 'react'
import type { MouseEvent } from 'react'
import { ChevronLeft, ChevronRight, Download, X } from 'lucide-react'
import { useAccountName } from './AccountNames'
import { clock, dateText, stamp, type Account } from './model'

type ImageDetails = {
  url: string
  original: string
  account: Account
  ts: number
  kind: string
}

export function ImageViewer({
  image: initial,
  images,
  close,
}: {
  image: ImageDetails
  images: ImageDetails[]
  close: () => void
}) {
  // Keep the order stable if a new capture arrives while browsing.
  const [gallery] = useState(() =>
    images.some((item) => item.url === initial.url)
      ? images
      : [initial, ...images],
  )
  const [index, setIndex] = useState(() =>
    gallery.findIndex((item) => item.url === initial.url),
  )
  const image = gallery[index]
  const pan = useRef<{
    id: number
    x: number
    y: number
    left: number
    top: number
  } | null>(null)
  const moved = useRef(false)
  function move(step: number) {
    if (index + step < 0 || index + step >= gallery.length) return
    before.current = null
    pan.current = null
    moved.current = false
    setZoomWidth(0)
    viewport.current?.scrollTo(0, 0)
    setIndex((i) => Math.max(0, Math.min(gallery.length - 1, i + step)))
  }
  const accountName = useAccountName()
  const dialog = useRef<HTMLDialogElement>(null)
  const viewport = useRef<HTMLDivElement>(null)
  const picture = useRef<HTMLImageElement>(null)
  const before = useRef<{ rect: DOMRect; x: number; y: number } | null>(null)
  const [zoomWidth, setZoomWidth] = useState(0)

  const placeholder = useRef<HTMLCanvasElement>(null)
  useLayoutEffect(() => {
    const element = dialog.current!
    element.showModal()
    return () => element.close()
  }, [])

  // The fitted report can be much narrower than its stage on wide screens.
  useLayoutEffect(() => {
    if (image.kind !== 'Hourly report') return
    const stage = viewport.current!
    const report = picture.current!
    const viewer = dialog.current!
    const measure = () => {
      const gap = stage.offsetLeft + Math.max(0, stage.clientWidth - report.offsetWidth) / 2
      viewer.style.setProperty('--report-left-center', gap / 2 + 'px')
    }
    const observer = new ResizeObserver(measure)
    observer.observe(stage)
    observer.observe(report)
    measure()
    return () => observer.disconnect()
  }, [image])

  // Reuse the decoded thumbnail on the first paint, even on a slow connection.
  useLayoutEffect(() => {
    const canvas = placeholder.current!,
      img = picture.current!
    canvas.hidden = true
    if (img.complete && img.naturalWidth) return
    const thumbnail = Array.from(document.images).find(
      (item) =>
        item.dataset.original === image.url &&
        item.complete &&
        item.naturalWidth,
    )
    if (!thumbnail) return
    canvas.width = thumbnail.naturalWidth
    canvas.height = thumbnail.naturalHeight
    canvas.getContext('2d')?.drawImage(thumbnail, 0, 0)
    canvas.hidden = false
  }, [image.url])

  function toggle(event: MouseEvent<HTMLButtonElement>) {
    if (moved.current && event.detail) {
      moved.current = false
      return
    }
    const img = picture.current!
    const rect = img.getBoundingClientRect()
    if (!rect.width || !img.naturalWidth) return
    before.current = {
      rect,
      x: event.detail ? event.clientX : rect.left + rect.width / 2,
      y: event.detail ? event.clientY : rect.top + rect.height / 2,
    }
    setZoomWidth(
      zoomWidth ? 0 : Math.max(img.naturalWidth, Math.round(rect.width * 2)),
    )
  }

  useLayoutEffect(() => {
    const from = before.current
    if (!from) return
    before.current = null
    const area = viewport.current!,
      img = picture.current!
    const bounds = img.getBoundingClientRect()
    if (zoomWidth) {
      area.scrollLeft +=
        bounds.left +
        ((from.x - from.rect.left) * bounds.width) / from.rect.width -
        from.x
      area.scrollTop +=
        bounds.top +
        ((from.y - from.rect.top) * bounds.height) / from.rect.height -
        from.y
    } else {
      area.scrollTo(0, 0)
    }
    const to = img.getBoundingClientRect()
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
      const transform =
        'translate(' +
        (from.rect.left - to.left) +
        'px,' +
        (from.rect.top - to.top) +
        'px) scale(' +
        from.rect.width / to.width +
        ')'
      const animation = img.animate([{ transform }, { transform: 'none' }], {
        duration: 210,
        easing: 'cubic-bezier(.2,.75,.25,1)',
      })
      return () => animation.cancel()
    }
  }, [zoomWidth])

  return (
    <dialog
      ref={dialog}
      className="image-viewer"
      aria-label={image.kind}
      onKeyDown={(event) => {
        if (
          gallery.length < 2 ||
          event.altKey ||
          event.ctrlKey ||
          event.metaKey
        )
          return
        if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
          event.preventDefault()
          move(event.key === 'ArrowLeft' ? -1 : 1)
        }
      }}
      onCancel={close}
      onClick={(e) => {
        if (e.target === dialog.current || e.target === viewport.current)
          close()
      }}
    >
      <div className="viewer-tools">
        <span aria-live="polite">
          {accountName(image.account)} · {stamp(image.ts)}
        </span>
        <a
          href={image.url}
          download={image.original}
          aria-label="Download image"
          title="Download image"
        >
          <Download size={19} />
        </a>
        <button
          autoFocus
          onClick={close}
          aria-label="Close viewer"
          title="Close viewer"
        >
          <X size={21} />
        </button>
      </div>
      <div ref={viewport} className="viewer-stage">
        <button
          className="viewer-image"
          data-zoomed={!!zoomWidth}
          onClick={toggle}
          onPointerDown={(e) => {
            moved.current = false
            if (!zoomWidth || !e.isPrimary || e.button !== 0) return
            const area = viewport.current!
            pan.current = {
              id: e.pointerId,
              x: e.clientX,
              y: e.clientY,
              left: area.scrollLeft,
              top: area.scrollTop,
            }
            e.currentTarget.setPointerCapture(e.pointerId)
          }}
          onPointerMove={(e) => {
            const start = pan.current
            if (!start || start.id !== e.pointerId) return
            const dx = e.clientX - start.x,
              dy = e.clientY - start.y
            if (!moved.current && Math.hypot(dx, dy) < 4) return
            moved.current = true
            viewport.current!.scrollTo(start.left - dx, start.top - dy)
          }}
          onLostPointerCapture={(e) => {
            if (pan.current?.id === e.pointerId) pan.current = null
          }}
          aria-label={zoomWidth ? 'Zoom out' : 'Zoom in'}
          aria-pressed={!!zoomWidth}
        >
          <canvas ref={placeholder} hidden aria-hidden="true" />
          {gallery.slice(Math.max(0, index - 1), index + 2).map((item) => {
            const current = item === image
            return (
              <img
                key={item.url}
                ref={current ? picture : undefined}
                src={item.url}
                hidden={!current}
                alt={current ? item.kind : ''}
                draggable={false}
                fetchPriority={current ? 'high' : 'low'}
                decoding="async"
                onLoad={(event) => {
                  if (
                    event.currentTarget === picture.current &&
                    placeholder.current
                  )
                    placeholder.current.hidden = true
                }}
                style={current && zoomWidth ? { width: zoomWidth } : undefined}
              />
            )
          })}
        </button>
      </div>
      {image.kind === 'Hourly report' && (
        <time className="viewer-report-time" dateTime={new Date(image.ts * 1000).toISOString()}>
          <strong>{clock(image.ts)}</strong>
          {dateText(image.ts)}
        </time>
      )}
      {gallery.length > 1 && (
        <>
          <button
            className="viewer-step previous"
            aria-disabled={index === 0}
            aria-label="Previous image"
            onClick={() => move(-1)}
          >
            <ChevronLeft />
          </button>
          <button
            className="viewer-step next"
            aria-disabled={index === gallery.length - 1}
            aria-label="Next image"
            onClick={() => move(1)}
          >
            <ChevronRight />
          </button>
        </>
      )}
    </dialog>
  )
}
