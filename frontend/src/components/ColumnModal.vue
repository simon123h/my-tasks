<script setup lang="ts">
import { onMounted, ref } from "vue";
import { Trash2, X } from "@lucide/vue";
import { t } from "../stores/i18n";

const props = defineProps<{
  bucket: string;
  canDelete: boolean;
  gridCols: number;
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "rename", newName: string): void;
  (e: "set-grid", cols: number): void;
  (e: "delete"): void;
}>();

const name = ref(props.bucket);
const cols = ref(props.gridCols);
const inputRef = ref<HTMLInputElement | null>(null);

onMounted(() => {
  inputRef.value?.focus();
  inputRef.value?.select();
});

function submit() {
  const trimmed = name.value.trim();
  if (trimmed && trimmed !== props.bucket) {
    emit("rename", trimmed);
  }
  if (cols.value !== props.gridCols) {
    emit("set-grid", cols.value);
  }
  emit("close");
}
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <form class="modal" @submit.prevent="submit">
      <header class="modal-header">
        <h3>{{ t.columnSettings }}</h3>
        <button type="button" class="icon-btn" title="Close" @click="emit('close')">
          <X :size="18" />
        </button>
      </header>

      <label>
        {{ t.columnName }}
        <input ref="inputRef" v-model="name" type="text" @keydown.esc="emit('close')" />
      </label>

      <label>
        {{ t.cardLayout }}
        <div class="grid-row">
          <button v-for="n in [1, 2, 3]" :key="n" type="button" class="grid-btn" :class="{ active: cols === n }" @click="cols = n">
            {{ n }}-col
          </button>
        </div>
      </label>

      <footer class="modal-footer">
        <button
          v-if="canDelete"
          type="button"
          class="btn-danger"
          @click="
            emit('delete');
            emit('close');
          "
        >
          <Trash2 :size="15" /> {{ t.delete }}
        </button>
        <span v-else />
        <div class="actions">
          <button type="button" class="btn-secondary" @click="emit('close')">
            {{ t.cancel }}
          </button>
          <button type="submit" class="btn-primary">{{ t.save }}</button>
        </div>
      </footer>
    </form>
  </div>
</template>

<style scoped>
.modal {
  width: min(380px, 92vw);
}
label {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-size: 0.8rem;
  color: var(--theme-text-muted);
  font-weight: 500;
}
input {
  font-family: inherit;
  font-size: 0.92rem;
  border: 1px solid var(--theme-border);
  background: var(--theme-bg-base);
  color: var(--theme-text-input);
  border-radius: 6px;
  padding: 0.45rem 0.6rem;
}
.modal-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.actions {
  display: flex;
  gap: 0.5rem;
}
button {
  border-radius: 6px;
  padding: 0.42rem 0.85rem;
  font-size: 0.85rem;
  font-weight: 500;
  cursor: pointer;
  border: 1px solid transparent;
}
.btn-primary {
  background: var(--theme-primary);
  color: #fff;
}
.btn-secondary {
  background: var(--theme-bg-column);
  color: var(--theme-text-main);
  border-color: var(--theme-border);
}
.btn-danger {
  background: #fef2f2;
  color: #dc2626;
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}
.grid-row {
  display: flex;
  gap: 0.4rem;
}
.grid-btn {
  flex: 1;
  background: var(--theme-bg-column);
  color: var(--theme-text-main);
  border: 1px solid var(--theme-border);
}
.grid-btn.active {
  background: var(--theme-primary);
  color: #fff;
  border-color: var(--theme-primary);
}
</style>
