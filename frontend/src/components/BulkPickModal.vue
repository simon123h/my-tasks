<script setup lang="ts">
import { onKeyStroke } from "../composables/useEvent";
import { X } from "@lucide/vue";

const props = defineProps<{
  title: string;
  items: Array<{ id: string; label: string; shortcut?: string }>;
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "select", id: string): void;
}>();

function pick(id: string) {
  emit("select", id);
  emit("close");
}

function getShortcut(item: { shortcut?: string }, idx: number): string | undefined {
  return item.shortcut ?? (idx < 9 ? String(idx + 1) : undefined);
}

onKeyStroke(["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"], (e) => {
  const match = props.items.find((item, idx) => getShortcut(item, idx) === e.key);
  if (match) {
    e.preventDefault();
    pick(match.id);
  }
});

onKeyStroke("Escape", (e) => {
  e.preventDefault();
  emit("close");
});
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <div class="modal">
      <header class="modal-header">
        <h3>{{ title }}</h3>
        <button type="button" class="icon-btn" title="Close" @click="emit('close')">
          <X :size="18" />
        </button>
      </header>
      <div class="pick-list">
        <button v-for="(item, idx) in items" :key="item.id" type="button" class="pick-item" @click="pick(item.id)">
          <span class="label">{{ item.label }}</span>
          <kbd v-if="getShortcut(item, idx)">{{ getShortcut(item, idx) }}</kbd>
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 50;
}
.modal {
  background: var(--theme-bg-card);
  color: var(--theme-text-main);
  border: 1px solid var(--theme-border);
  width: min(320px, 92vw);
  border-radius: 12px;
  padding: 1.1rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.modal-header h3 {
  margin: 0;
  font-size: 0.95rem;
}
.icon-btn {
  background: transparent;
  border: none;
  cursor: pointer;
  color: var(--theme-text-muted);
}
.pick-list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
.pick-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.45rem 0.6rem;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: var(--theme-text-main);
  cursor: pointer;
  font-size: 0.88rem;
}
.pick-item:hover {
  background: var(--theme-bg-column);
}
kbd {
  font-size: 0.75rem;
  color: var(--theme-text-muted);
  background: var(--theme-bg-column);
  padding: 0.1rem 0.35rem;
  border-radius: 4px;
}
</style>
