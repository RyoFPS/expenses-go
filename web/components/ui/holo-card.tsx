"use client"

import { RotateCw, Wifi } from "lucide-react"
import * as React from "react"

import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

type HoloCardProps = {
  name: string
  motion?: boolean
  maxTilt?: number
  foil?: number
  className?: string
}

type OrientationConstructor = { requestPermission?: () => Promise<string> }

function subscribeMotionAvailability(callback: () => void) {
  const touch = window.matchMedia("(hover: none)")
  touch.addEventListener("change", callback)
  return () => touch.removeEventListener("change", callback)
}

function getMotionAvailability() {
  return window.matchMedia("(hover: none)").matches && "DeviceOrientationEvent" in window
}

export function HoloCard({ name, motion = true, maxTilt = 14, foil = 1, className }: HoloCardProps) {
  const stageRef = React.useRef<HTMLDivElement>(null)
  const cardRef = React.useRef<HTMLDivElement>(null)
  const orientationRef = React.useRef<((event: DeviceOrientationEvent) => void) | null>(null)
  const dragRef = React.useRef<{ startX: number; startRotation: number; moved: number } | null>(null)
  const rotationRef = React.useRef(0)
  const [flipped, setFlipped] = React.useState(false)
  const [reducedMotion, setReducedMotion] = React.useState(false)
  const motionAvailable = React.useSyncExternalStore(subscribeMotionAvailability, getMotionAvailability, () => false)
  const [motionEnabled, setMotionEnabled] = React.useState(false)
  const [motionError, setMotionError] = React.useState(false)

  const setTilt = React.useCallback((x: number, y: number) => {
    const card = cardRef.current
    if (!card) return
    card.style.setProperty("--rx", `${x}deg`)
    card.style.setProperty("--ty", `${y}deg`)
    card.style.setProperty("--mx", `${50 + y * 2}%`)
    card.style.setProperty("--my", `${50 - x * 2}%`)
  }, [])

  React.useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)")
    const updatePreference = () => {
      setReducedMotion(preference.matches)
      if (preference.matches) {
        setTilt(0, 0)
        if (orientationRef.current) {
          window.removeEventListener("deviceorientation", orientationRef.current)
          orientationRef.current = null
          setMotionEnabled(false)
        }
      }
    }
    updatePreference()
    preference.addEventListener("change", updatePreference)

    return () => {
      preference.removeEventListener("change", updatePreference)
      if (orientationRef.current) window.removeEventListener("deviceorientation", orientationRef.current)
    }
  }, [setTilt])

  const flip = React.useCallback(() => {
    const nextRotation = Math.round(rotationRef.current / 180) * 180 + 180
    rotationRef.current = nextRotation
    cardRef.current?.style.setProperty("--ry", `${nextRotation}deg`)
    setFlipped(Math.abs(Math.round(nextRotation / 180)) % 2 === 1)
  }, [])

  const onPointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    if (event.pointerType === "mouse" && event.button !== 0) return
    dragRef.current = { startX: event.clientX, startRotation: rotationRef.current, moved: 0 }
    setTilt(0, 0)
    event.currentTarget.setPointerCapture(event.pointerId)
    cardRef.current?.classList.add("is-dragging")
  }

  const onPointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    const stage = stageRef.current
    const card = cardRef.current
    const rect = stage?.getBoundingClientRect()
    if (!stage || !card || !rect) return

    const drag = dragRef.current
    if (drag) {
      const delta = event.clientX - drag.startX
      drag.moved = Math.max(drag.moved, Math.abs(delta))
      if (reducedMotion) return
      card.style.setProperty("--ry", `${drag.startRotation + delta * 0.6}deg`)
      return
    }

    if (event.pointerType !== "mouse" || reducedMotion || !window.matchMedia("(hover: hover)").matches) return
    const x = (event.clientX - rect.left) / rect.width
    const y = (event.clientY - rect.top) / rect.height
    setTilt(-(y - 0.5) * 2 * maxTilt, (x - 0.5) * 2 * maxTilt)
  }

  const onPointerUp = (event: React.PointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current
    if (!drag) return
    dragRef.current = null
    if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId)
    cardRef.current?.classList.remove("is-dragging")
    if (reducedMotion && drag.moved >= 4) {
      cardRef.current?.style.setProperty("--ry", `${rotationRef.current}deg`)
      return
    }

    if (drag.moved < 4) {
      flip()
      return
    }

    const nextRotation = Math.round((drag.startRotation + (event.clientX - drag.startX) * 0.6) / 180) * 180
    rotationRef.current = nextRotation
    cardRef.current?.style.setProperty("--ry", `${nextRotation}deg`)
    setFlipped(Math.abs(Math.round(nextRotation / 180)) % 2 === 1)
  }

  const onPointerCancel = (event: React.PointerEvent<HTMLDivElement>) => {
    if (!dragRef.current) return
    dragRef.current = null
    cardRef.current?.classList.remove("is-dragging")
    cardRef.current?.style.setProperty("--ry", `${rotationRef.current}deg`)
    setTilt(0, 0)
    if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId)
  }

  const onPointerLeave = () => {
    if (!dragRef.current) setTilt(0, 0)
  }

  const toggleMotion = async () => {
    setMotionError(false)
    if (motionEnabled) {
      if (orientationRef.current) window.removeEventListener("deviceorientation", orientationRef.current)
      orientationRef.current = null
      setMotionEnabled(false)
      setTilt(0, 0)
      return
    }

    try {
      const constructor = (window as unknown as { DeviceOrientationEvent?: OrientationConstructor }).DeviceOrientationEvent
      if (typeof constructor?.requestPermission === "function" && (await constructor.requestPermission()) !== "granted") {
        setMotionError(true)
        return
      }
      const listener = (event: DeviceOrientationEvent) => {
        if (reducedMotion || event.beta === null || event.gamma === null) return setTilt(0, 0)
        const clamp = (value: number) => Math.max(-maxTilt, Math.min(maxTilt, value))
        setTilt(clamp(-(event.beta - 45) * 0.5), clamp(event.gamma * 0.6))
      }
      window.addEventListener("deviceorientation", listener)
      orientationRef.current = listener
      setMotionEnabled(true)
    } catch {
      setMotionError(true)
    }
  }

  return (
    <div role="group" aria-label={`Kartu bank ${name}`} className={cn("w-full max-w-[380px]", className)}>
      <div
        ref={stageRef}
        className="hc-stage select-none"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerCancel}
        onPointerLeave={onPointerLeave}
      >
        <div ref={cardRef} className="hc-card" style={{ "--foil": foil } as React.CSSProperties & { "--foil": number }}>
          <div className="hc-face" data-hc-face="front" aria-hidden={flipped}>
            <div className="hc-layer hc-grain" />
            <div className="hc-layer hc-film" />
            <div className="hc-layer hc-film2" />
            <div className="hc-layer hc-lines" />
            <div className="hc-layer hc-glare" />
            <div className="hc-card-content">
              <div className="hc-card-top">
                <div className="flex min-w-0 items-center gap-2">
                  <span className="hc-monogram" aria-hidden="true">{name.trim().slice(0, 1).toUpperCase()}</span>
                  <span className="hc-bank-name truncate">{name}</span>
                </div>
                <span className="hc-tier">Titanium</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="hc-chip" aria-hidden="true" />
                <Wifi className="size-5 text-black/60" aria-hidden="true" />
              </div>
              <div className="flex items-end justify-between">
                <div>
                  <span className="hc-label">Rekening</span>
                  <strong className="text-sm font-semibold">Akun bank</strong>
                </div>
                <span className="text-xs font-semibold tracking-[.18em] text-black/45">DOMPET</span>
              </div>
            </div>
            <div className="hc-layer hc-edge" />
          </div>

          <div className="hc-face hc-face-back" data-hc-face="back" aria-hidden={!flipped}>
            <div className="hc-layer hc-grain" />
            <div className="hc-layer hc-film" />
            <div className="hc-layer hc-lines" />
            <div className="hc-card-stripe" />
            <div className="hc-back-copy">
              <span className="hc-label">Privasi akun</span>
              <strong>Informasi kartu tidak disimpan di Dompet</strong>
            </div>
            <div className="hc-layer hc-edge" />
          </div>
        </div>
      </div>

      <div className="hc-controls mt-1 flex flex-wrap items-center justify-center gap-1">
        <Button type="button" size="sm" variant="ghost" aria-pressed={flipped} onClick={flip}>
          <RotateCw aria-hidden="true" /> Balik kartu
        </Button>
        {motion && motionAvailable && !reducedMotion && (
          <Button type="button" size="sm" variant="ghost" aria-pressed={motionEnabled} onClick={toggleMotion}>
            <Wifi aria-hidden="true" /> {motionEnabled ? "Matikan gerak perangkat" : "Aktifkan gerak perangkat"}
          </Button>
        )}
      </div>
      {motionError && <p role="status" className="text-center text-xs text-muted-foreground">Izin gerak perangkat tidak diberikan.</p>}
    </div>
  )
}
