<script setup lang="ts">
import { onMounted, ref } from "vue";
import { onKeyStroke } from "../composables/useEvent";
import { dateIso as addDays } from "../utils/dates";
import BaseModal from "./BaseModal.vue";

defineProps<{
  title: string;
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "select", date: string | null): void;
}>();

const customDate = ref("");
const inputRef = ref<HTMLInputElement | null>(null);

onMounted(() => {
  inputRef.value?.focus();
});

onKeyStroke(["t", "m", "w", "c"], (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  e.preventDefault();
  if (e.key === "t") pick(addDays(0));
  else if (e.key === "m") pick(addDays(1));
  else if (e.key === "w") pick(addDays(7));
  else if (e.key === "c") pick(null);
});

function pick(date: string | null) {
  emit("select", date);
  emit("close");
}
</script>

<template>
  <BaseModal :title="title" width="min(340px, 92vw)" compact @close="emit('close')">
    <div class="presets">
      <button type="button" class="preset-btn" title="Today (t)" @click="pick(addDays(0))">Today <kbd>t</kbd></button>
      <button type="button" class="preset-btn" title="Tomorrow (m)" @click="pick(addDays(1))">Tomorrow <kbd>m</kbd></button>
      <button type="button" class="preset-btn" title="+7 days (w)" @click="pick(addDays(7))">+7 days <kbd>w</kbd></button>
      <button type="button" class="preset-btn clear" title="Clear (c)" @click="pick(null)">Clear <kbd>c</kbd></button>
    </div>

    <form class="date-row" @submit.prevent="customDate && pick(customDate)">
      <input ref="inputRef" v-model="customDate" type="date" />
      <button type="submit" class="btn-primary">Apply</button>
    </form>
  </BaseModal>
</template>

<style scoped>
.presets {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 0.4rem;
}
.preset-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.35rem;
  padding: 0.4rem 0.6rem;
  border-radius: 6px;
  border: 1px solid var(--theme-border);
  background: var(--theme-bg-column);
  color: var(--theme-text-main);
  font-size: 0.85rem;
  cursor: pointer;
}
.preset-btn kbd {
  font-size: 0.7rem;
  padding: 0.05rem 0.3rem;
  border-radius: 4px;
  border: 1px solid var(--theme-border);
  color: var(--theme-text-muted);
  font-family: inherit;
}
.preset-btn.clear {
  color: #dc2626;
}
.date-row {
  display: flex;
  gap: 0.4rem;
}
.date-row input {
  flex: 1;
}
</style>
