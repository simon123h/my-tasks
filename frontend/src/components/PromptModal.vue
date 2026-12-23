<script setup lang="ts">
import { onMounted, ref } from "vue";
import { t } from "../stores/i18n";
import BaseModal from "./BaseModal.vue";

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
  <BaseModal :title="title" width="min(380px, 92vw)" as-form @close="emit('close')" @submit="onSubmit">
    <input ref="inputRef" v-model="value" type="text" :placeholder="placeholder ?? ''" />

    <footer class="modal-footer">
      <button type="button" class="btn-secondary" @click="emit('close')">
        {{ t.cancel }}
      </button>
      <button type="submit" class="btn-primary">{{ t.save }}</button>
    </footer>
  </BaseModal>
</template>

<style scoped>
.modal-footer {
  justify-content: flex-end;
  gap: 0.5rem;
}
</style>
