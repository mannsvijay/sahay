import { Fragment, type ReactNode } from "react";

const URL_RE = /(https?:\/\/[^\s)]+)/g;

function inline(text: string, keyBase: string): ReactNode[] {
  // **bold** and bare URLs; everything else is plain text (no HTML injection)
  const out: ReactNode[] = [];
  text.split(/(\*\*[^*]+\*\*)/g).forEach((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      out.push(<strong key={`${keyBase}-b${i}`}>{part.slice(2, -2)}</strong>);
      return;
    }
    part.split(URL_RE).forEach((seg, j) => {
      if (/^https?:\/\//.test(seg)) {
        out.push(
          <a key={`${keyBase}-u${i}-${j}`} href={seg} target="_blank" rel="noopener noreferrer" className="break-all underline">
            {seg}
          </a>,
        );
      } else if (seg) {
        out.push(<Fragment key={`${keyBase}-t${i}-${j}`}>{seg}</Fragment>);
      }
    });
  });
  return out;
}

/** Renders assistant text with line breaks, bullet lines, **bold** and links. */
export function RichText({ text }: { text: string }) {
  const lines = text.split("\n");
  return (
    <>
      {lines.map((line, i) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={i} className="h-2" />;
        const bullet = /^([•\-*]|\d+\.)\s+/.exec(trimmed);
        if (bullet) {
          return (
            <div key={i} className="flex gap-2 pl-1">
              <span aria-hidden className="shrink-0 text-muted">{bullet[1] === "*" || bullet[1] === "-" ? "•" : bullet[1]}</span>
              <span>{inline(trimmed.slice(bullet[0].length), `l${i}`)}</span>
            </div>
          );
        }
        return <p key={i}>{inline(line, `l${i}`)}</p>;
      })}
    </>
  );
}
