/** HTTP status. The number carries the meaning; colour only helps scanning. */
export function Status({ code }: { code: number | null }) {
  if (code === null) return <span className="status none">no response</span>
  return <span className={`status s${Math.floor(code / 100)}`}>{code}</span>
}
