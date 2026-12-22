<script setup lang="ts">
import { onMounted, ref } from "vue";
import { onKeyStroke } from "../composables/useEvent";
import { X } from "@lucide/vue";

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

onKeyStroke("Escape", (e) => {
  e.preventDefault();
  emit("close");
});

onKeyStroke(["t", "m", "w", "c"], (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  e.preventDefault();
  if (e.key === "t") pick(addDays(0));
  else if (e.key === "m") pick(addDays(1));
  else if (e.key === "w") pick(addDays(7));
  else if (e.key === "c") pick(null);
});

function addDays(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

function pick(date: string | null) {
  emit("select", date);
  emit("close");
}
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <div class="modal">
      <header class="modal-header">
        <h3>{{ title }}</h3>
        <button type="button" class="icon-btn" title="Close" @click="emit('close')">
          <X :size="18" />
        </button>
      </header>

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
  width: min(340px, 92vw);
  border-radius: 12px;
  padding: 1.1rem;
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}
.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.modal-header h3 {
  margin: 0;
  font-size: 0.95rem;
}
.icon-btn {
  background: transparent;
  border: none;
  cursor: pointer;
  color: var(--theme-text-muted);
}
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
  font-family: inherit;
  font-size: 0.88rem;
  border: 1px solid var(--theme-border);
  background: var(--theme-bg-base);
  color: var(--theme-text-input);
  border-radius: 6px;
  padding: 0.38rem 0.55rem;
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
