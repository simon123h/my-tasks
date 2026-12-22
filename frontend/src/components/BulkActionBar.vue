<script setup lang="ts">
import { AlarmClock, Archive, CalendarDays, Check, Columns3, Flag, Folder, Palette, Tag, Trash2, X } from "@lucide/vue";
import { t } from "../stores/i18n";
import type { Task } from "../stores/vault";

defineProps<{
  count: number;
}>();

const emit = defineEmits<{
  (e: "update", updates: Partial<Task>): void;
  (e: "open-column"): void;
  (e: "open-project"): void;
  (e: "open-priority"): void;
  (e: "open-due"): void;
  (e: "open-plan"): void;
  (e: "open-color"): void;
  (e: "open-tags"): void;
  (e: "delete"): void;
  (e: "clear"): void;
}>();
</script>

<template>
  <div class="bulk-bar">
    <span class="bulk-count">{{ count }} {{ t.selected }}</span>
    <span class="bulk-divider" />
    <button type="button" class="bulk-btn" title="Move to column (m)" @click="emit('open-column')">
      <Columns3 :size="14" /> {{ t.column }} <kbd>m</kbd>
    </button>
    <button type="button" class="bulk-btn" title="Move to project (Shift+P)" @click="emit('open-project')">
      <Folder :size="14" /> {{ t.project }} <kbd>⇧P</kbd>
    </button>
    <button type="button" class="bulk-btn" title="Set priority (p)" @click="emit('open-priority')">
      <Flag :size="14" /> {{ t.priority }} <kbd>p</kbd>
    </button>
    <button type="button" class="bulk-btn" title="Set due date (d)" @click="emit('open-due')">
      <AlarmClock :size="14" /> {{ t.due }} <kbd>d</kbd>
    </button>
    <button type="button" class="bulk-btn" title="Set planned date (s)" @click="emit('open-plan')">
      <CalendarDays :size="14" /> {{ t.plan }} <kbd>s</kbd>
    </button>
    <button type="button" class="bulk-btn" title="Set color (c)" @click="emit('open-color')">
      <Palette :size="14" /> {{ t.color }} <kbd>c</kbd>
    </button>
    <button type="button" class="bulk-btn" title="Edit tags (t)" @click="emit('open-tags')">
      <Tag :size="14" /> {{ t.tag }} <kbd>t</kbd>
    </button>
    <button type="button" class="bulk-btn primary" title="Mark done (Shift+V)" @click="emit('update', { status: 'done' })">
      <Check :size="14" /> {{ t.done }} <kbd>⇧V</kbd>
    </button>
    <button type="button" class="bulk-btn" title="Archive (Shift+A)" @click="emit('update', { status: 'archive' })">
      <Archive :size="14" /> {{ t.archive }} <kbd>⇧A</kbd>
    </button>
    <button type="button" class="bulk-btn danger" title="Delete selected" @click="emit('delete')">
      <Trash2 :size="14" /> {{ t.delete }}
    </button>
    <button type="button" class="bulk-clear" title="Clear selection (Esc)" @click="emit('clear')">
      <X :size="15" />
    </button>
  </div>
</template>

<style scoped>
.bulk-bar {
  position: fixed;
  bottom: 1.5rem;
  left: 50%;
  transform: translateX(-50%);
  background: var(--theme-bg-card);
  color: var(--theme-text-main);
  border: 1px solid var(--theme-border);
  border-radius: 999px;
  padding: 0.45rem 0.75rem 0.45rem 1rem;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.22);
  backdrop-filter: blur(8px);
  z-index: 40;
  font-size: 0.85rem;
}
.bulk-count {
  font-weight: 600;
  color: var(--theme-primary);
  white-space: nowrap;
  flex-shrink: 0;
}
.bulk-divider {
  width: 1px;
  height: 18px;
  background: var(--theme-border);
}
.bulk-btn {
  padding: 0.3rem 0.65rem;
  border-radius: 999px;
  border: 1px solid var(--theme-border);
  background: var(--theme-bg-column);
  color: var(--theme-text-main);
  font-size: 0.8rem;
  font-weight: 500;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}
.bulk-btn.primary {
  background: var(--theme-primary);
  border-color: var(--theme-primary);
  color: #fff;
}
.bulk-btn.danger {
  color: #dc2626;
}
.bulk-clear {
  background: transparent;
  border: none;
  color: var(--theme-text-muted);
  cursor: pointer;
  display: inline-flex;
  padding: 0.2rem;
}
kbd {
  font-family: inherit;
  font-size: 0.7rem;
  opacity: 0.7;
  margin-left: 0.1rem;
}
</style>
