<script setup lang="ts">
import { onKeyStroke } from "../composables/useEvent";
import { X } from "@lucide/vue";
import { TASK_COLORS } from "../utils/colors";

const emit = defineEmits<{
  (e: "close"): void;
  (e: "select", color: string | null): void;
}>();

function pick(color: string | null) {
  emit("select", color);
  emit("close");
}

onKeyStroke(["0", "1", "2", "3", "4", "5", "6", "7"], (e) => {
  e.preventDefault();
  const found = TASK_COLORS.find((c) => c.key === e.key);
  if (found) pick(found.id || null);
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
        <button v-for="c in TASK_COLORS" :key="c.key" type="button" class="color-item" @click="pick(c.id || null)">
          <span class="dot" :class="{ none: !c.id }" :style="c.id ? { background: c.hex } : undefined" />
          <span class="label">{{ c.label }}</span>
          <kbd>{{ c.key }}</kbd>
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.modal {
  width: min(300px, 92vw);
  padding: 1.1rem;
  gap: 0.75rem;
}
.modal-header h3 {
  font-size: 0.95rem;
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
</style>
