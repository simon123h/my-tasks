<script setup lang="ts">
import { onKeyStroke } from "../composables/useEvent";
import { X } from "@lucide/vue";

const emit = defineEmits<{
  (e: "close"): void;
  (e: "select", color: string | null): void;
}>();

const COLORS = [
  { key: "0", id: null, label: "None", hex: "transparent" },
  { key: "1", id: "red", label: "Red", hex: "#ef4444" },
  { key: "2", id: "orange", label: "Orange", hex: "#f97316" },
  { key: "3", id: "yellow", label: "Yellow", hex: "#eab308" },
  { key: "4", id: "green", label: "Green", hex: "#22c55e" },
  { key: "5", id: "blue", label: "Blue", hex: "#3b82f6" },
  { key: "6", id: "purple", label: "Purple", hex: "#a855f7" },
  { key: "7", id: "pink", label: "Pink", hex: "#ec4899" },
];

function pick(color: string | null) {
  emit("select", color);
  emit("close");
}

onKeyStroke(["0", "1", "2", "3", "4", "5", "6", "7"], (e) => {
  e.preventDefault();
  const found = COLORS.find((c) => c.key === e.key);
  if (found) pick(found.id);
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
        <h3>Bulk Set Color</h3>
        <button type="button" class="icon-btn" title="Close" @click="emit('close')">
          <X :size="18" />
        </button>
      </header>
      <div class="color-list">
        <button v-for="c in COLORS" :key="c.key" type="button" class="color-item" @click="pick(c.id)">
          <span class="dot" :class="{ none: !c.id }" :style="c.id ? { background: c.hex } : undefined" />
          <span class="label">{{ c.label }}</span>
          <kbd>{{ c.key }}</kbd>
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
  width: min(300px, 92vw);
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
.color-list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
.color-item {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.4rem 0.55rem;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: var(--theme-text-main);
  cursor: pointer;
  font-size: 0.88rem;
}
.color-item:hover {
  background: var(--theme-bg-column);
}
.dot {
  width: 14px;
  height: 14px;
  border-radius: 999px;
  border: 1px solid transparent;
}
.dot.none {
  border-color: var(--theme-border);
}
.label {
  flex: 1;
  text-align: left;
}
kbd {
  font-size: 0.75rem;
  color: var(--theme-text-muted);
  background: var(--theme-bg-column);
  padding: 0.1rem 0.35rem;
  border-radius: 4px;
}
</style>
