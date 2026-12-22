<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useEventListener } from "./composables/useEvent";
import BoardView from "./components/BoardView.vue";
import ProjectSidebar from "./components/ProjectSidebar.vue";
import PromptModal from "./components/PromptModal.vue";
import SettingsView from "./components/SettingsView.vue";
import TopBar from "./components/TopBar.vue";
import { useVaultStore } from "./stores/vault";

const store = useVaultStore();
const route = useRoute();
const router = useRouter();
const filterText = ref("");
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
  await router.isReady();
  const paramId = route.params.projectId as string | undefined;
  await store.loadProjects(paramId);
  if (store.activeProjectId && store.activeProjectId !== paramId) {
    router.replace({
      name: "project",
      params: { projectId: store.activeProjectId },
    });
  }
});

useEventListener(window, "focus", () => {
  if (store.activeProjectId && !isCreatingTask.value && !showSettings.value && !showShortcuts.value && !projectPrompt.value) {
    store.selectProject(store.activeProjectId);
  }
});

watch(
  () => route.params.projectId,
  (id) => {
    if (typeof id === "string" && id && id !== store.activeProjectId) {
      store.selectProject(id);
    }
  }
);

function openProject(projectId: string) {
  showSettings.value = false;
  router.push({ name: "project", params: { projectId } });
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
</style>

<style>
html,
body {
  margin: 0;
  padding: 0;
}
</style>
