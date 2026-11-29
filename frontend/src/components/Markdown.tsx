import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { openProtected } from "../api";

/** Assistant text as Markdown. Raw HTML is not rendered. Links to the API (report files) open through the signed-in session. */
export default function Markdown({ text }: { text: string }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        a: ({ href, children }) => {
          if (href?.startsWith("/api/")) {
            return <a href={href} onClick={(e) => { e.preventDefault(); openProtected(href).catch(() => alert("Could not open the file. It may have been removed or you may not have access.")); }}>{children}</a>;
          }
          const safe = href && /^https?:\/\//i.test(href);
          return <a href={safe ? href : undefined} target="_blank" rel="noopener noreferrer">{children}</a>;
        },
      }}
    >
      {text}
    </ReactMarkdown>
  );
}
