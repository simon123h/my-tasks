<script setup lang="ts">
import { onMounted, ref } from "vue";
import { X } from "@lucide/vue";
import { t } from "../stores/i18n";

const props = defineProps<{
  title: string;
  initialValue?: string;
  placeholder?: string;
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "submit", value: string): void;
}>();

const value = ref(props.initialValue ?? "");
const inputRef = ref<HTMLInputElement | null>(null);

onMounted(() => {
  inputRef.value?.focus();
  inputRef.value?.select();
});

function onSubmit() {
  const trimmed = value.value.trim();
  if (!trimmed) return;
  emit("submit", trimmed);
  emit("close");
}
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <form class="modal" @submit.prevent="onSubmit">
      <header class="modal-header">
        <h3>{{ title }}</h3>
        <button type="button" class="icon-btn" title="Close" @click="emit('close')">
          <X :size="18" />
        </button>
      </header>

      <input ref="inputRef" v-model="value" type="text" :placeholder="placeholder ?? ''" @keydown.esc="emit('close')" />

      <footer class="modal-footer">
        <button type="button" class="btn-secondary" @click="emit('close')">
          {{ t.cancel }}
        </button>
        <button type="submit" class="btn-primary">{{ t.save }}</button>
      </footer>
    </form>
  </div>
</template>

<style scoped>
.modal {
  width: min(380px, 92vw);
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
  justify-content: flex-end;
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
</style>
