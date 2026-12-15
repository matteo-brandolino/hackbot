/** Characters that always show: the domain, or most of it. */
const TAIL = 12

/** A host on one line, shortened in the middle: both ends tell hosts apart. */
export function HostName({ host }: { host: string }) {
  return (
    <span className="hostname" title={host}>
      <span>{host.slice(0, -TAIL)}</span>
      <span>{host.slice(-TAIL)}</span>
    </span>
  )
}
