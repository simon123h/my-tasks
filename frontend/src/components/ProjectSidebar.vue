<script setup lang="ts">
import { computed, ref } from "vue";
import { Folder, Plus, Settings } from "@lucide/vue";
import { t } from "../stores/i18n";
import type { Project } from "../stores/vault";

const props = defineProps<{
  projects: Project[];
  activeProjectId: string | null;
}>();

const emit = defineEmits<{
  (e: "open", id: string): void;
  (e: "rename", id: string, title: string): void;
  (e: "reorder", ids: string[]): void;
  (e: "create"): void;
  (e: "open-settings"): void;
}>();

const draggedProjectId = ref<string | null>(null);
const dragOverProjectId = ref<string | null>(null);

const displayProjects = computed(() => {
  const fromId = draggedProjectId.value;
  const toId = dragOverProjectId.value;
  if (!fromId || !toId || fromId === toId) return props.projects;
  const list = [...props.projects];
  const fromIdx = list.findIndex((p) => p.id === fromId);
  const toIdx = list.findIndex((p) => p.id === toId);
  if (fromIdx === -1 || toIdx === -1) return props.projects;
  const [moved] = list.splice(fromIdx, 1);
  list.splice(toIdx, 0, moved);
  return list;
});

function onDragEnter(targetId: string) {
  if (!draggedProjectId.value || targetId === draggedProjectId.value) return;
  dragOverProjectId.value = dragOverProjectId.value === targetId ? null : targetId;
}

function onDropProject() {
  const fromId = draggedProjectId.value;
  const toId = dragOverProjectId.value;
  const ids = displayProjects.value.map((p) => p.id);
  draggedProjectId.value = null;
  dragOverProjectId.value = null;
  if (!fromId || !toId || fromId === toId) return;
  emit("reorder", ids);
}

function onDragEnd() {
  draggedProjectId.value = null;
  dragOverProjectId.value = null;
}
</script>

<template>
  <aside class="sidebar">
    <ul class="project-list">
      <li
        v-for="p in displayProjects"
        :key="p.id"
        :class="{
          active: p.id === activeProjectId,
          'drag-ghost': p.id === draggedProjectId,
        }"
        draggable="true"
        title="Double-click to rename, drag to reorder"
        @dragstart="draggedProjectId = p.id"
        @dragenter.prevent="onDragEnter(p.id)"
        @dragover.prevent
        @drop="onDropProject()"
        @dragend="onDragEnd()"
        @click="emit('open', p.id)"
        @dblclick="emit('rename', p.id, p.title)"
      >
        <Folder :size="15" />
        <span>{{ p.title }}</span>
      </li>
      <li class="add-project-item" @click="emit('create')">
        <Plus :size="15" />
        <span>{{ t.newProject }}</span>
      </li>
    </ul>

    <button class="settings-btn" :title="t.settings" @click="emit('open-settings')">
      <Settings :size="16" />
      <span>{{ t.settings }}</span>
    </button>
  </aside>
</template>

<style scoped>
.sidebar {
  width: 240px;
  background: var(--theme-bg-base);
  border-right: 1px solid var(--theme-border);
  padding: 0.75rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.project-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}
.project-list li {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.45rem 0.6rem;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.9rem;
  color: var(--theme-text-muted);
}
.project-list li:hover {
  background: var(--theme-bg-card);
}
.project-list li.active {
  background: var(--theme-primary);
  color: #fff;
  font-weight: 600;
}
.project-list li.add-project-item {
  margin-top: 0.25rem;
  opacity: 0.75;
}
.project-list li.add-project-item:hover {
  opacity: 1;
}
.settings-btn {
  margin-top: auto;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background: transparent;
  border: none;
  cursor: pointer;
  color: var(--theme-text-muted);
  padding: 0.45rem 0.6rem;
  border-radius: 6px;
  font-size: 0.9rem;
}
.settings-btn:hover {
  background: var(--theme-bg-card);
  color: var(--theme-text-main);
}
.project-list li.drag-ghost {
  opacity: 0.4;
}
</style>
