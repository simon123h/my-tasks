<script setup lang="ts">
import { onKeyStroke } from "../composables/useEvent";
import { X } from "@lucide/vue";

const emit = defineEmits<{ (e: "close"): void }>();

onKeyStroke("Escape", (e) => {
  e.preventDefault();
  emit("close");
});

const GROUPS = [
  {
    title: "General",
    items: [
      ["q", "New task"],
      ["/", "Focus search"],
      ["?", "Keyboard shortcuts"],
      ["Esc", "Close modal / clear selection"],
    ],
  },
  {
    title: "Navigation & Selection",
    items: [
      ["↑ ↓ ← →", "Move focus"],
      ["Enter / e", "Open focused task"],
      ["Space", "Toggle selection"],
    ],
  },
  {
    title: "Task & Bulk Actions",
    items: [
      ["⇧V", "Mark done"],
      ["⇧A", "Archive"],
      ["m", "Move to column"],
      ["⇧P", "Move to project"],
      ["p", "Set priority (0–4)"],
      ["c", "Set color (0–7)"],
      ["t", "Edit tags"],
    ],
  },
];
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <div class="modal">
      <header class="modal-header">
        <h3>Keyboard Shortcuts</h3>
        <button type="button" class="icon-btn" title="Close" @click="emit('close')">
          <X :size="18" />
        </button>
      </header>
      <div class="groups">
        <section v-for="g in GROUPS" :key="g.title" class="group">
          <h4>{{ g.title }}</h4>
          <div v-for="[key, desc] in g.items" :key="key" class="row">
            <span>{{ desc }}</span>
            <kbd>{{ key }}</kbd>
          </div>
        </section>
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
  width: min(420px, 92vw);
  border-radius: 12px;
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}
.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.modal-header h3 {
  margin: 0;
  font-size: 1rem;
}
.icon-btn {
  background: transparent;
  border: none;
  cursor: pointer;
  color: var(--theme-text-muted);
}
.groups {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}
.group h4 {
  margin: 0 0 0.35rem;
  font-size: 0.75rem;
  text-transform: uppercase;
  color: var(--theme-text-muted);
}
.row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.2rem 0;
  font-size: 0.85rem;
}
kbd {
  font-size: 0.75rem;
  color: var(--theme-text-muted);
  background: var(--theme-bg-column);
  border: 1px solid var(--theme-border);
  padding: 0.1rem 0.4rem;
  border-radius: 4px;
}
</style>
