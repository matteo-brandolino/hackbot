import ReactMarkdown, { type Components } from "react-markdown"
import remarkGfm from "remark-gfm"

/** Unsafe addresses, such as `javascript:`, arrive empty. */
const External: Components["a"] = ({ href, children }) =>
  href ? (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ) : (
    children
  )

const components: Components = {
  a: External,
  // Notes hold text copied from targets: an image would call its server as
  // soon as the note is shown.
  img: ({ src, alt }) => (
    <External href={typeof src === "string" ? src : undefined}>
      {alt || src || "image"}
    </External>
  ),
}

/** HTML in the text is shown as text, never run. */
export function Markdown({ text }: { text: string }) {
  return (
    <div className="ntext">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {text}
      </ReactMarkdown>
    </div>
  )
}
