import { useEffect, useState } from "react"

/** How long something has been going on. */
export function Seconds() {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [])
  return <span aria-hidden="true">{seconds} s</span>
}
