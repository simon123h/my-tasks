<script setup lang="ts">
import { onKeyStroke } from "../composables/useEvent";
import BaseModal from "./BaseModal.vue";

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
</script>

<template>
  <BaseModal :title="title" width="min(320px, 92vw)" compact @close="emit('close')">
    <div class="pick-list">
      <button v-for="(item, idx) in items" :key="item.id" type="button" class="pick-item" @click="pick(item.id)">
        <span class="label">{{ item.label }}</span>
        <kbd v-if="getShortcut(item, idx)">{{ getShortcut(item, idx) }}</kbd>
      </button>
    </div>
  </BaseModal>
</template>

<style scoped>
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
</style>
