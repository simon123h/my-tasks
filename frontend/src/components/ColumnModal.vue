<script setup lang="ts">
import { onMounted, ref } from "vue";
import { Trash2 } from "@lucide/vue";
import { t } from "../stores/i18n";
import BaseModal from "./BaseModal.vue";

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
  <BaseModal :title="t.columnSettings" width="min(380px, 92vw)" as-form @close="emit('close')" @submit="submit">
    <label>
      {{ t.columnName }}
      <input ref="inputRef" v-model="name" type="text" />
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
  </BaseModal>
</template>

<style scoped>
.grid-row {
  display: flex;
  gap: 0.4rem;
}
.grid-btn {
  flex: 1;
  border-radius: 6px;
  padding: 0.42rem 0.85rem;
  font-size: 0.85rem;
  font-weight: 500;
  cursor: pointer;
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
