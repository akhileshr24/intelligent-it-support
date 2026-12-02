import type { ReactNode } from "react";

interface FormattedAnswerProps {
  content: string;
}

function renderInline(text: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let key = 0;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }

    const token = match[0];
    if (token.startsWith("**") && token.endsWith("**")) {
      nodes.push(
        <strong key={key++} className="font-semibold text-[#0F172A]">
          {token.slice(2, -2)}
        </strong>
      );
    } else if (token.startsWith("`") && token.endsWith("`")) {
      nodes.push(
        <code
          key={key++}
          className="rounded-md bg-[#E2E6EC]/60 px-1.5 py-0.5 font-mono text-xs text-[#0F172A]"
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (token.startsWith("*") && token.endsWith("*")) {
      nodes.push(
        <em key={key++} className="italic">
          {token.slice(1, -1)}
        </em>
      );
    }

    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }

  return nodes;
}

export function FormattedAnswer({ content }: FormattedAnswerProps) {
  const lines = content.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let listItems: string[] = [];
  let orderedItems: string[] = [];
  let key = 0;

  const flushLists = () => {
    if (listItems.length > 0) {
      blocks.push(
        <ul key={key++} className="my-2 list-disc space-y-1 pl-5 text-[#0F172A]">
          {listItems.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ul>
      );
      listItems = [];
    }
    if (orderedItems.length > 0) {
      blocks.push(
        <ol key={key++} className="my-2 list-decimal space-y-1 pl-5 text-[#0F172A]">
          {orderedItems.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ol>
      );
      orderedItems = [];
    }
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();

    if (!line) {
      flushLists();
      continue;
    }

    const bulletMatch = /^[-*]\s+(.+)$/.exec(line);
    if (bulletMatch) {
      if (orderedItems.length > 0) flushLists();
      listItems.push(bulletMatch[1]);
      continue;
    }

    const orderedMatch = /^\d+\.\s+(.+)$/.exec(line);
    if (orderedMatch) {
      if (listItems.length > 0) flushLists();
      orderedItems.push(orderedMatch[1]);
      continue;
    }

    flushLists();

    const headingMatch = /^#{1,3}\s+(.+)$/.exec(line);
    if (headingMatch) {
      blocks.push(
        <h4 key={key++} className="mt-2.5 mb-1 font-semibold text-[#0F172A]">
          {renderInline(headingMatch[1])}
        </h4>
      );
      continue;
    }

    blocks.push(
      <p key={key++} className="my-1.5 leading-relaxed text-[#0F172A]">
        {renderInline(line)}
      </p>
    );
  }

  flushLists();

  return <div className="space-y-0.5 text-sm">{blocks}</div>;
}
