<script setup lang="ts">
import { X } from "@lucide/vue";
import { t } from "../stores/i18n";
import { onKeyStroke } from "../composables/useEvent";

defineProps<{
  title: string;
  width?: string;
  compact?: boolean;
  asForm?: boolean;
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "submit"): void;
}>();

onKeyStroke("Escape", (e) => {
  e.preventDefault();
  emit("close");
});
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <component
      :is="asForm ? 'form' : 'div'"
      class="modal"
      :class="{ compact }"
      :style="width ? { width } : undefined"
      @submit.prevent="emit('submit')"
    >
      <header class="modal-header">
        <h3>{{ title }}</h3>
        <button type="button" class="icon-btn" :title="t.close" @click="emit('close')">
          <X :size="18" />
        </button>
      </header>
      <slot />
    </component>
  </div>
</template>

<style scoped>
.modal.compact {
  padding: 1.1rem;
  gap: 0.75rem;
}
.modal.compact .modal-header h3 {
  font-size: 0.95rem;
}
</style>
