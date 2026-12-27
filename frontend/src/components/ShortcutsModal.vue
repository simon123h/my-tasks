<script setup lang="ts">
import BaseModal from "./BaseModal.vue";
import { t } from "../stores/i18n";

const emit = defineEmits<{ (e: "close"): void }>();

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
  <BaseModal :title="t.keyboardShortcuts" width="min(420px, 92vw)" @close="emit('close')">
    <div class="groups">
      <section v-for="g in GROUPS" :key="g.title" class="group">
        <h4>{{ g.title }}</h4>
        <div v-for="[key, desc] in g.items" :key="key" class="row">
          <span>{{ desc }}</span>
          <kbd>{{ key }}</kbd>
        </div>
      </section>
    </div>
  </BaseModal>
</template>

<style scoped>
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
  border: 1px solid var(--theme-border);
  padding: 0.1rem 0.4rem;
}
</style>
