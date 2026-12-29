<script setup lang="ts">
import { computed } from "vue";
import { AlarmClock, CalendarDays, Check, CheckSquare, ExternalLink, Flag, Repeat } from "@lucide/vue";
import type { Task } from "../stores/vault";
import { t } from "../stores/i18n";
import { dateIso } from "../utils/dates";

const props = defineProps<{
  task: Task;
  isGhost?: boolean;
  isDragging?: boolean;
  isFocused?: boolean;
  isSelected?: boolean;
}>();
const emit = defineEmits<{
  (e: "open", task: Task): void;
  (e: "dragstart", task: Task): void;
  (e: "dragover-card", task: Task, after: boolean): void;
  (e: "dragend"): void;
  (e: "drop-on", task: Task): void;
  (e: "toggle-done", task: Task): void;
  (e: "toggle-select", task: Task): void;
  (e: "toggle-subtask", task: Task, lineIdx: number): void;
  (e: "filter", token: string): void;
}>();

function onDragOver(e: DragEvent) {
  const el = e.currentTarget as HTMLElement;
  const rect = el.getBoundingClientRect();
  emit("dragover-card", props.task, e.clientY >= rect.top + rect.height / 2);
}

const firstLink = computed(() => {
  const m = props.task.body.match(/https?:\/\/[^\s)>\]]+/);
  if (!m) return null;
  try {
    const url = m[0];
    const host = new URL(url).hostname.replace(/^www\./, "");
    return { url, host };
  } catch {
    return null;
  }
});

const dueStatus = computed(() => {
  if (!props.task.due_date || props.task.status === "done") return null;
  const today = dateIso();
  if (props.task.due_date < today) return "overdue";
  if (props.task.due_date === today) return "today";
  return null;
});

function formatTaskDate(dateStr: string): string {
  const [yStr, mStr, dStr] = dateStr.split("-");
  const year = Number(yStr);
  const month = Number(mStr);
  const day = Number(dStr);
  if (!year || !month || !day) return dateStr;

  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const target = new Date(year, month - 1, day);
  const diffDays = Math.round((target.getTime() - today.getTime()) / 86_400_000);

  if (diffDays === 0) return "today";
  if (diffDays === -1) return "yesterday";
  if (diffDays < 0 && diffDays >= -9) return `${Math.abs(diffDays)}d ago`;
  if (diffDays < -9) return `${Math.ceil(Math.abs(diffDays) / 7)}w ago`;
  if (diffDays >= 1 && diffDays <= 9) return `in ${diffDays}d`;
  if (diffDays > 9 && diffDays <= 28) return `in ${Math.ceil(diffDays / 7)}w`;
  if (diffDays > 28 && diffDays <= 365) return `${day}.${month}.`;
  return `${day}.${month}.${year}`;
}

const topLevelChecklist = computed(() =>
  props.task.body
    .split("\n")
    .map((line, idx) => {
      const m = line.match(/^- \[([ xX])\] (.*)$/);
      if (!m) return null;
      return { idx, checked: m[1].toLowerCase() === "x", text: m[2] };
    })
    .filter((x): x is { idx: number; checked: boolean; text: string } => x !== null)
);

const checklistStats = computed(() => {
  const lines = props.task.body.split("\n");
  let total = 0;
  let done = 0;
  for (const line of lines) {
    if (/^\s*- \[[ xX]\] /.test(line)) {
      total++;
      if (/^\s*- \[[xX]\] /.test(line)) done++;
    }
  }
  return total > 0 ? { done, total } : null;
});
const HEX_COLOR_RE = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/;
const hexColorStyle = computed(() => {
  if (!props.task.color || !HEX_COLOR_RE.test(props.task.color)) return undefined;
  return {
    background: `color-mix(in srgb, ${props.task.color} 12%, var(--theme-bg-card))`,
    borderColor: `color-mix(in srgb, ${props.task.color} 35%, var(--theme-border))`,
  };
});
</script>

<template>
  <article
    class="card"
    :data-task-id="isGhost ? undefined : task.id"
    :class="[
      task.color && !hexColorStyle ? `color-${task.color}` : '',
      {
        ghost: isGhost,
        dragging: isDragging,
        focused: isFocused,
        selected: isSelected,
      },
    ]"
    :style="hexColorStyle"
    :draggable="!isGhost"
    @dragstart="emit('dragstart', task)"
    @dragover.prevent="onDragOver"
    @dragend="emit('dragend')"
    @drop.stop="emit('drop-on', task)"
    @click="emit('open', task)"
  >
    <button
      type="button"
      class="select-badge"
      :class="{ selected: isSelected }"
      :title="isSelected ? 'Deselect' : 'Select'"
      @click.stop="emit('toggle-select', task)"
    >
      <Check v-if="isSelected" :size="11" />
    </button>
    <button
      type="button"
      class="done-btn"
      :class="{ checked: task.status === 'done' }"
      :title="task.status === 'done' ? 'Mark undone' : 'Mark done'"
      @click.stop="emit('toggle-done', task)"
    >
      <Check :size="13" />
    </button>

    <div class="card-title" :class="{ done: task.status === 'done' }">
      {{ task.title }}
    </div>

    <div v-if="topLevelChecklist.length" class="card-checklist" @click.stop>
      <label v-for="item in topLevelChecklist" :key="item.idx" class="sub-item">
        <input type="checkbox" :checked="item.checked" @change="emit('toggle-subtask', task, item.idx)" />
        <span :class="{ done: item.checked }">{{ item.text }}</span>
      </label>
    </div>

    <div
      v-if="task.priority !== 'none' || task.due_date || task.planned_date || task.recurrence || checklistStats || firstLink || task.tags.length"
      class="card-meta"
    >
      <span
        v-if="task.priority !== 'none'"
        class="priority-flag"
        :class="task.priority"
        :title="`Priority: ${task.priority} (click to filter)`"
        @click.stop="emit('filter', `!${task.priority}`)"
      >
        <Flag :size="13" :fill="task.priority === 'high' || task.priority === 'urgent' ? 'currentColor' : 'none'" />
      </span>
      <span v-if="task.due_date" class="meta-pill due-pill" :class="dueStatus" :title="`Due date: ${task.due_date}`">
        <AlarmClock :size="12" /> {{ formatTaskDate(task.due_date) }}
      </span>
      <span v-if="task.planned_date" class="meta-pill" :title="`Planned date: ${task.planned_date}`">
        <CalendarDays :size="12" /> {{ formatTaskDate(task.planned_date) }}
      </span>
      <span v-if="task.recurrence" class="meta-pill" :title="`Recurring: ${task.recurrence}`">
        <Repeat :size="12" />
      </span>
      <span v-if="checklistStats" class="meta-pill"> <CheckSquare :size="12" /> {{ checklistStats.done }}/{{ checklistStats.total }} </span>
      <a v-if="firstLink" :href="firstLink.url" target="_blank" rel="noopener" class="meta-pill link-pill" @click.stop>
        <ExternalLink :size="11" /> {{ firstLink.host }}
      </a>
      <span v-for="tag in task.tags" :key="tag" class="tag" :title="t.filterByTag" @click.stop="emit('filter', `#${tag}`)">
        #{{ tag }}
      </span>
    </div>
  </article>
</template>

<style scoped>
.card {
  position: relative;
  background: var(--theme-bg-card);
  border: 1px solid var(--theme-border);
  border-radius: 4px;
  padding: 10px 12px;
  cursor: pointer;
  transition:
    box-shadow 0.15s,
    border-color 0.15s;
}
.card:hover {
  border-color: #cbd5e1;
  box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06);
}
.card.ghost {
  opacity: 0.5;
  pointer-events: none;
}
.card.dragging {
  display: none;
}
.card.focused {
  outline: 2px solid var(--theme-primary);
  outline-offset: -2px;
}
.card.selected {
  border-color: var(--theme-primary) !important;
  box-shadow: 0 0 0 1px var(--theme-primary);
}
.select-badge {
  position: absolute;
  top: -7px;
  left: -7px;
  width: 18px;
  height: 18px;
  padding: 0;
  border-radius: 999px;
  border: 2px solid var(--theme-border);
  background: var(--theme-bg-card);
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.12s;
  z-index: 2;
}
.card:hover .select-badge,
.select-badge.selected {
  opacity: 1;
}
.select-badge.selected {
  background: var(--theme-primary);
  border-color: var(--theme-primary);
}
.card.color-red {
  background: color-mix(in srgb, #ef4444 12%, var(--theme-bg-card));
  border-color: color-mix(in srgb, #ef4444 35%, var(--theme-border));
}
.card.color-orange {
  background: color-mix(in srgb, #f97316 12%, var(--theme-bg-card));
  border-color: color-mix(in srgb, #f97316 35%, var(--theme-border));
}
.card.color-yellow {
  background: color-mix(in srgb, #eab308 12%, var(--theme-bg-card));
  border-color: color-mix(in srgb, #eab308 35%, var(--theme-border));
}
.card.color-green {
  background: color-mix(in srgb, #22c55e 12%, var(--theme-bg-card));
  border-color: color-mix(in srgb, #22c55e 35%, var(--theme-border));
}
.card.color-blue {
  background: color-mix(in srgb, #3b82f6 12%, var(--theme-bg-card));
  border-color: color-mix(in srgb, #3b82f6 35%, var(--theme-border));
}
.card.color-purple {
  background: color-mix(in srgb, #a855f7 12%, var(--theme-bg-card));
  border-color: color-mix(in srgb, #a855f7 35%, var(--theme-border));
}
.card.color-pink {
  background: color-mix(in srgb, #ec4899 12%, var(--theme-bg-card));
  border-color: color-mix(in srgb, #ec4899 35%, var(--theme-border));
}
.done-btn {
  position: absolute;
  top: 0.45rem;
  right: 0.45rem;
  width: 22px;
  height: 22px;
  padding: 0;
  border-radius: 6px;
  border: 1px solid var(--theme-border);
  background: var(--theme-bg-card);
  color: var(--theme-text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.12s;
}
.card:hover .done-btn,
.done-btn.checked {
  opacity: 1;
}
.done-btn.checked {
  background: var(--theme-primary);
  border-color: var(--theme-primary);
  color: #fff;
}
.card-title {
  font-size: 0.875rem;
  font-weight: 400;
  color: var(--theme-text-main);
  line-height: 1.4;
}
.card-title.done {
  text-decoration: line-through;
  color: var(--theme-text-muted);
}
.card-checklist {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  margin-top: 0.45rem;
}
.sub-item {
  display: flex;
  align-items: flex-start;
  gap: 0.35rem;
  font-size: 0.8rem;
  color: var(--theme-text-card);
  cursor: pointer;
}
.sub-item input {
  margin-top: 2px;
}
.sub-item .done {
  text-decoration: line-through;
  opacity: 0.7;
}
.priority-flag {
  display: inline-flex;
  align-items: center;
  cursor: pointer;
}
.priority-flag.urgent {
  color: #ef4444;
}
.priority-flag.high {
  color: #f97316;
}
.priority-flag.medium {
  color: #eab308;
}
.priority-flag.low {
  color: #3b82f6;
}
.card-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  margin-top: 0.5rem;
  align-items: center;
}
.meta-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.75rem;
  color: var(--theme-text-card);
  background: var(--theme-bg-column);
  padding: 0.1rem 0.4rem;
  border-radius: 4px;
}
.meta-pill.due-pill {
  background: #fef3c7;
  color: #b45309;
}
.meta-pill.overdue {
  background: #fee2e2;
  color: #b91c1c;
}
.meta-pill.today {
  background: #ffedd5;
  color: #c2410c;
}
.link-pill {
  color: var(--theme-accent, #2563eb);
  text-decoration: none;
}
.link-pill:hover {
  text-decoration: underline;
}
.tag {
  font-size: 0.75rem;
  color: #6366f1;
  background: #eef2ff;
  padding: 0.1rem 0.4rem;
  border-radius: 4px;
}
</style>
