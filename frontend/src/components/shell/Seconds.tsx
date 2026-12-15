import { useEffect, useState } from "react"

/** How long something has been going on; `since` is in milliseconds. */
export function Seconds({ since }: { since?: number }) {
  const [start] = useState(() => since ?? Date.now())
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  return (
    <span aria-hidden="true">
      {Math.max(0, Math.round((now - start) / 1000))} s
    </span>
  )
}
