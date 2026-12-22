<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useEventListener } from "./composables/useEvent";
import { useProjectRoute } from "./router";
import BoardView from "./components/BoardView.vue";
import ProjectSidebar from "./components/ProjectSidebar.vue";
import PromptModal from "./components/PromptModal.vue";
import SettingsView from "./components/SettingsView.vue";
import TopBar from "./components/TopBar.vue";
import { t } from "./stores/i18n";
import { useVaultStore } from "./stores/vault";

const store = useVaultStore();
const route = useProjectRoute();
const filterText = ref(new URLSearchParams(window.location.search).get("q") ?? "");
const isCreatingTask = ref(false);
const showSettings = ref(false);
const showShortcuts = ref(false);
const sidebarOpen = ref(true);
const topBarRef = ref<InstanceType<typeof TopBar> | null>(null);
const boardViewRef = ref<InstanceType<typeof BoardView> | null>(null);
const projectPrompt = ref<{
  mode: "create" | "rename";
  projectId?: string;
  initial?: string;
} | null>(null);

const activeProject = computed(() => store.projects.find((p) => p.id === store.activeProjectId) ?? null);

watch(
  activeProject,
  (proj) => {
    const clean = proj?.title.replace(/\p{Extended_Pictographic}|\uFE0F/gu, "").trim();
    document.title = clean ? `${clean} - Tasks` : "Tasks";
  },
  { immediate: true }
);

onMounted(async () => {
  const paramId = route.projectId.value;
  await store.loadProjects(paramId);
  if (store.activeProjectId && store.activeProjectId !== paramId) {
    route.replace(store.activeProjectId);
  }
});

useEventListener(window, "focus", () => {
  if (store.activeProjectId && !isCreatingTask.value && !showSettings.value && !showShortcuts.value && !projectPrompt.value) {
    store.selectProject(store.activeProjectId);
  }
});

watch(filterText, (val) => {
  const params = new URLSearchParams(window.location.search);
  const trimmed = val.trim();
  if (trimmed) params.set("q", trimmed);
  else params.delete("q");
  const qs = params.toString();
  const next = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
  if (`${window.location.pathname}${window.location.search}` !== next) {
    window.history.replaceState(null, "", next);
  }
});

watch(route.projectId, (id) => {
  if (id && id !== store.activeProjectId) {
    store.selectProject(id);
  }
});

function openProject(projectId: string) {
  showSettings.value = false;
  route.push(projectId);
}

async function handleProjectPrompt(value: string) {
  if (!projectPrompt.value) return;
  if (projectPrompt.value.mode === "create") {
    await store.createProject(value);
  } else if (projectPrompt.value.mode === "rename" && projectPrompt.value.projectId) {
    await store.renameProject(projectPrompt.value.projectId, value);
  }
}
</script>

<template>
  <div class="layout">
    <TopBar
      ref="topBarRef"
      v-model:filter-text="filterText"
      :project-title="activeProject?.title ?? 'Create or select a project'"
      :has-project="!!activeProject"
      @toggle-sidebar="sidebarOpen = !sidebarOpen"
      @toggle-filter="boardViewRef?.toggleFilter($event)"
      @add-task="isCreatingTask = true"
      @open-shortcuts="showShortcuts = true"
    />

    <div class="main-body">
      <ProjectSidebar
        v-if="sidebarOpen"
        :projects="store.projects"
        :active-project-id="store.activeProjectId"
        @open="openProject"
        @rename="(id, title) => (projectPrompt = { mode: 'rename', projectId: id, initial: title })"
        @reorder="store.reorderProjects($event)"
        @create="projectPrompt = { mode: 'create' }"
        @open-settings="showSettings = true"
      />

      <main class="board-area">
        <div v-if="store.connectionError" class="connection-banner" role="alert">
          <span>{{ t.backendUnreachable }}</span>
          <button type="button" class="btn-secondary retry-btn" @click="store.loadProjects(route.projectId.value)">
            {{ t.retry }}
          </button>
        </div>
        <SettingsView v-if="showSettings" @close="showSettings = false" />
        <BoardView
          v-else-if="activeProject"
          ref="boardViewRef"
          v-model:filter-text="filterText"
          v-model:is-creating-task="isCreatingTask"
          v-model:show-shortcuts="showShortcuts"
          :project="activeProject"
          @focus-search="topBarRef?.focusSearch()"
          @close-app-modals="
            showSettings = false;
            projectPrompt = null;
          "
        />
      </main>
    </div>

    <PromptModal
      v-if="projectPrompt"
      :title="projectPrompt.mode === 'create' ? 'New Project' : 'Rename Project'"
      :initial-value="projectPrompt.initial"
      placeholder="Project name..."
      @close="projectPrompt = null"
      @submit="handleProjectPrompt"
    />
  </div>
</template>

<style scoped>
.layout {
  display: flex;
  flex-direction: column;
  height: 100vh;
  font-family:
    Inter,
    system-ui,
    -apple-system,
    sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  color: var(--theme-text-main);
  background: var(--theme-bg-base);
}
.main-body {
  display: flex;
  flex: 1;
  overflow: hidden;
}
.board-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  padding: 0;
  overflow: hidden;
}
.connection-banner {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  padding: 0.45rem 1rem;
  font-size: 0.85rem;
  background: #fef2f2;
  color: #dc2626;
  border-bottom: 1px solid #fecaca;
}
.retry-btn {
  padding: 0.2rem 0.6rem;
  font-size: 0.8rem;
  border-radius: 6px;
  border: 1px solid var(--theme-border);
  cursor: pointer;
}
</style>

<style>
html,
body {
  margin: 0;
  padding: 0;
}
</style>
