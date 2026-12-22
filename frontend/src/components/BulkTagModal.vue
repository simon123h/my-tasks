<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { X } from "@lucide/vue";
import type { Task } from "../stores/vault";

const props = defineProps<{
  selectedTasks: Task[];
  allTags: string[];
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "add-tag", tag: string): void;
  (e: "remove-tag", tag: string): void;
}>();

const tagInput = ref("");
const inputRef = ref<HTMLInputElement | null>(null);

onMounted(() => {
  inputRef.value?.focus();
});

const selectedTags = computed(() => {
  const set = new Set<string>();
  for (const t of props.selectedTasks) {
    for (const tag of t.tags) set.add(tag);
  }
  return [...set].sort();
});

const suggestedTags = computed(() => props.allTags.filter((t) => !selectedTags.value.includes(t)));

function submitAdd() {
  const clean = tagInput.value.trim().replace(/^#/, "").toLowerCase();
  if (!clean) return;
  emit("add-tag", clean);
  tagInput.value = "";
}
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <div class="modal" @keydown.esc="emit('close')">
      <header class="modal-header">
        <h3>Bulk Edit Tags ({{ selectedTasks.length }} tasks)</h3>
        <button type="button" class="icon-btn" title="Close" @click="emit('close')">
          <X :size="18" />
        </button>
      </header>

      <div v-if="selectedTags.length" class="tag-pills">
        <span v-for="tag in selectedTags" :key="tag" class="pill">
          #{{ tag }}
          <button type="button" title="Remove from selected" @click="emit('remove-tag', tag)">
            <X :size="12" />
          </button>
        </span>
      </div>
      <div v-else class="empty">No tags on selected tasks.</div>

      <form class="add-row" @submit.prevent="submitAdd">
        <input ref="inputRef" v-model="tagInput" list="bulk-tag-suggestions" type="text" placeholder="Add tag..." />
        <datalist id="bulk-tag-suggestions">
          <option v-for="t in suggestedTags" :key="t" :value="t" />
        </datalist>
        <button type="submit" class="btn-primary">Add</button>
      </form>
    </div>
  </div>
</template>

<style scoped>
.modal {
  width: min(420px, 92vw);
}
.tag-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.82rem;
  color: #6366f1;
  background: #eef2ff;
  padding: 0.2rem 0.45rem;
  border-radius: 6px;
}
.pill button {
  background: transparent;
  border: none;
  color: inherit;
  cursor: pointer;
  padding: 0;
  display: inline-flex;
}
.empty {
  font-size: 0.85rem;
  color: var(--theme-text-muted);
}
.add-row {
  display: flex;
  gap: 0.4rem;
}
.add-row input {
  flex: 1;
  font-family: inherit;
  font-size: 0.9rem;
  border: 1px solid var(--theme-border);
  background: var(--theme-bg-base);
  color: var(--theme-text-input);
  border-radius: 6px;
  padding: 0.4rem 0.55rem;
}
.btn-primary {
  background: var(--theme-primary);
  color: #fff;
  border: none;
  border-radius: 6px;
  padding: 0.4rem 0.85rem;
  font-size: 0.85rem;
  font-weight: 500;
  cursor: pointer;
}
</style>
