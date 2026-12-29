export interface ListEnterEdit {
  from: number;
  to: number;
  insert: string;
  cursor: number;
}

const FENCE_RE = /^\s*(`{3,}|~{3,})/;
const TASK_LINE = /^([ \t]*)([-*+])[ \t]+\[[ xX]\]([ \t]+)(.*)$/;
const BULLET_LINE = /^([ \t]*)([-*+])([ \t]+)(.*)$/;
const ORDERED_LINE = /^([ \t]*)(\d+)([.)])([ \t]+)(.*)$/;

/**
 * Computes the edit for pressing Enter inside a Markdown list line in a plain `<textarea>`.
 * Continues task (`- [ ] `, `- [x] ` → `- [ ] `), bullet (`- `, `* `, `+ `), and ordered (`1. ` → `2. `) lists
 * preserving indentation. Pressing Enter on an empty list marker removes it to end the list.
 * Returns `null` when native Enter behavior should run.
 */
export function continueListOnEnter(
  text: string,
  selectionStart: number,
  selectionEnd = selectionStart
): ListEnterEdit | null {
  if (selectionStart !== selectionEnd) return null;

  const lineStart = text.lastIndexOf("\n", selectionStart - 1) + 1;
  const rawLineEnd = text.indexOf("\n", selectionStart);
  const lineEnd = rawLineEnd === -1 ? text.length : rawLineEnd;

  let fence: string | null = null;
  for (const prevLine of text.slice(0, lineStart).split("\n")) {
    const marker = FENCE_RE.exec(prevLine)?.[1];
    if (marker && (fence === null || fence === marker)) fence = fence === null ? marker : null;
  }
  if (fence !== null) return null;

  const beforeCursor = text.slice(lineStart, selectionStart);
  const afterCursor = text.slice(selectionStart, lineEnd);

  const task = TASK_LINE.exec(beforeCursor);
  if (task) {
    const [, indent, bullet, sep, content] = task;
    if (!content!.trim() && !afterCursor.trim()) {
      return { from: lineStart, to: lineEnd, insert: "", cursor: lineStart };
    }
    const insert = `\n${indent}${bullet} [ ]${sep!.slice(0, 1) || " "}`;
    return { from: selectionStart, to: selectionStart, insert, cursor: selectionStart + insert.length };
  }

  const bullet = BULLET_LINE.exec(beforeCursor);
  if (bullet) {
    const [, indent, marker, sep, content] = bullet;
    if (!content!.trim() && !afterCursor.trim()) {
      return { from: lineStart, to: lineEnd, insert: "", cursor: lineStart };
    }
    const insert = `\n${indent}${marker}${sep}`;
    return { from: selectionStart, to: selectionStart, insert, cursor: selectionStart + insert.length };
  }

  const ordered = ORDERED_LINE.exec(beforeCursor);
  if (ordered) {
    const [, indent, num, punct, sep, content] = ordered;
    if (!content!.trim() && !afterCursor.trim()) {
      return { from: lineStart, to: lineEnd, insert: "", cursor: lineStart };
    }
    const insert = `\n${indent}${Number(num) + 1}${punct}${sep}`;
    return { from: selectionStart, to: selectionStart, insert, cursor: selectionStart + insert.length };
  }

  return null;
}
