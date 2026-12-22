import { type Ref } from "vue";
import { onKeyStroke } from "./useEvent";
import type { Task } from "../stores/vault";

interface UseKeyboardOptions {
  hasProject: () => boolean;
  isModalOpen: () => boolean;
  isBulkModalOpen: () => boolean;
  visibleBuckets: () => string[];
  filteredTasks: () => Task[];
  focusedTaskId: Ref<string | null>;
  selectedIds: Ref<Set<string>>;
  targetIds: Ref<string[]>;
  onQuickAdd: () => void;
  onFocusSearch: () => void;
  onToggleShortcuts: () => void;
  onCloseModals: () => void;
  onOpenTask: (task: Task) => void;
  onToggleDone: (task: Task) => void;
  onBulkUpdate: (updates: Partial<Task>) => void;
  onOpenBulkTags: () => void;
  onOpenBulkColor: () => void;
  onOpenBulkPick: (mode: "column" | "project" | "priority") => void;
  onOpenBulkDate: (mode: "due" | "plan") => void;
}

function isTypingInInput(e: KeyboardEvent) {
  const tag = (e.target as HTMLElement | null)?.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
}

export function useKeyboard(opts: UseKeyboardOptions) {
  onKeyStroke("q", (e) => {
    if (isTypingInInput(e) || opts.isModalOpen() || !opts.hasProject()) return;
    e.preventDefault();
    opts.onQuickAdd();
  });

  onKeyStroke("/", (e) => {
    if (isTypingInInput(e) || opts.isModalOpen()) return;
    e.preventDefault();
    opts.onFocusSearch();
  });

  onKeyStroke("?", (e) => {
    if (isTypingInInput(e) || opts.isModalOpen()) return;
    e.preventDefault();
    opts.onToggleShortcuts();
  });

  onKeyStroke("Escape", () => {
    if (opts.isModalOpen()) {
      opts.onCloseModals();
    } else if (opts.selectedIds.value.size > 0) {
      opts.selectedIds.value = new Set();
    } else if (opts.focusedTaskId.value) {
      opts.focusedTaskId.value = null;
    } else if (document.activeElement instanceof HTMLElement) {
      document.activeElement.blur();
    }
  });

  function moveFocus(dir: "up" | "down" | "left" | "right") {
    const buckets = opts.visibleBuckets();
    if (!buckets.length) return;
    const current = opts.filteredTasks().find((t) => t.id === opts.focusedTaskId.value);
    if (!current) {
      const first = opts.filteredTasks().find((t) => buckets.includes(t.status));
      if (first) opts.focusedTaskId.value = first.id;
      return;
    }
    if (dir === "up" || dir === "down") {
      const col = opts.filteredTasks().filter((t) => t.status === current.status);
      const idx = col.findIndex((t) => t.id === current.id);
      const nextIdx = dir === "down" ? Math.min(col.length - 1, idx + 1) : Math.max(0, idx - 1);
      if (col[nextIdx]) opts.focusedTaskId.value = col[nextIdx].id;
    } else {
      const bIdx = buckets.indexOf(current.status);
      const step = dir === "right" ? 1 : -1;
      for (let i = bIdx + step; i >= 0 && i < buckets.length; i += step) {
        const col = opts.filteredTasks().filter((t) => t.status === buckets[i]);
        if (col.length) {
          opts.focusedTaskId.value = col[0].id;
          break;
        }
      }
    }
  }

  onKeyStroke(["ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight"], (e) => {
    if (isTypingInInput(e) || opts.isModalOpen()) return;
    e.preventDefault();
    const map = {
      ArrowDown: "down",
      ArrowUp: "up",
      ArrowLeft: "left",
      ArrowRight: "right",
    } as const;
    moveFocus(map[e.key as keyof typeof map]);
  });

  onKeyStroke(" ", (e) => {
    if (isTypingInInput(e) || opts.isModalOpen() || !opts.focusedTaskId.value) return;
    e.preventDefault();
    const next = new Set(opts.selectedIds.value);
    if (next.has(opts.focusedTaskId.value)) next.delete(opts.focusedTaskId.value);
    else next.add(opts.focusedTaskId.value);
    opts.selectedIds.value = next;
  });

  onKeyStroke(["Enter", "e"], (e) => {
    if (isTypingInInput(e) || opts.isModalOpen() || !opts.focusedTaskId.value) return;
    const target = opts.filteredTasks().find((t) => t.id === opts.focusedTaskId.value);
    if (target) {
      e.preventDefault();
      opts.onOpenTask(target);
    }
  });

  onKeyStroke("V", (e) => {
    if (isTypingInInput(e) || opts.isModalOpen()) return;
    if (opts.selectedIds.value.size > 0) {
      e.preventDefault();
      opts.onBulkUpdate({ status: "done" });
      return;
    }
    const target = opts.filteredTasks().find((t) => t.id === opts.focusedTaskId.value);
    if (target) {
      e.preventDefault();
      opts.onToggleDone(target);
    }
  });

  onKeyStroke(["t", "c", "m", "p", "P", "d", "s", "A", "0", "1", "2", "3", "4"], (e) => {
    if (isTypingInInput(e) || opts.isModalOpen() || opts.isBulkModalOpen() || opts.targetIds.value.length === 0) {
      return;
    }
    e.preventDefault();
    if (e.key === "t") opts.onOpenBulkTags();
    else if (e.key === "c") opts.onOpenBulkColor();
    else if (e.key === "m") opts.onOpenBulkPick("column");
    else if (e.key === "p") opts.onOpenBulkPick("priority");
    else if (e.key === "P") opts.onOpenBulkPick("project");
    else if (e.key === "d") opts.onOpenBulkDate("due");
    else if (e.key === "s") opts.onOpenBulkDate("plan");
    else if (e.key === "A") opts.onBulkUpdate({ status: "archive" });
    else if (e.key === "0") opts.onBulkUpdate({ priority: "none" });
    else if (e.key === "1") opts.onBulkUpdate({ priority: "urgent" });
    else if (e.key === "2") opts.onBulkUpdate({ priority: "high" });
    else if (e.key === "3") opts.onBulkUpdate({ priority: "medium" });
    else if (e.key === "4") opts.onBulkUpdate({ priority: "low" });
  });
}
