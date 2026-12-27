<script setup lang="ts">
import { computed, ref } from "vue";
import { useKeyboard } from "../composables/useKeyboard";
import { useVaultStore, type Project, type Task } from "../stores/vault";
import { t } from "../stores/i18n";
import { dateIso } from "../utils/dates";
import BulkActionBar from "./BulkActionBar.vue";
import BulkColorModal from "./BulkColorModal.vue";
import BulkDateModal from "./BulkDateModal.vue";
import BulkPickModal from "./BulkPickModal.vue";
import BulkTagModal from "./BulkTagModal.vue";
import KanbanBoard from "./KanbanBoard.vue";
import ShortcutsModal from "./ShortcutsModal.vue";
import TaskModal from "./TaskModal.vue";

const props = defineProps<{
  project: Project;
  filterText: string;
  isCreatingTask: boolean;
  showShortcuts: boolean;
}>();

const emit = defineEmits<{
  (e: "update:filterText", value: string): void;
  (e: "update:isCreatingTask", value: boolean): void;
  (e: "update:showShortcuts", value: boolean): void;
  (e: "focus-search"): void;
  (e: "close-app-modals"): void;
}>();

const store = useVaultStore();
const selectedTask = ref<Task | null>(null);
const createBucket = ref<string | undefined>(undefined);
const showBulkTags = ref(false);
const showBulkColor = ref(false);
const bulkPickMode = ref<"column" | "project" | "priority" | null>(null);
const bulkDateMode = ref<"due" | "plan" | null>(null);
const focusedTaskId = ref<string | null>(null);
const selectedIds = ref<Set<string>>(new Set());

function openCreateModal(bucket?: string) {
  createBucket.value = bucket;
  emit("update:isCreatingTask", true);
}

function visibleColumnBuckets(): string[] {
  return props.project.buckets.filter((b) => {
    const l = b.toLowerCase();
    if (l === "done" && !store.showDone) return false;
    if (l === "archive" && !store.showArchive) return false;
    return true;
  });
}

const targetIds = computed(() => {
  if (selectedIds.value.size > 0) return [...selectedIds.value];
  return focusedTaskId.value ? [focusedTaskId.value] : [];
});

const allProjectTags = computed(() => {
  const set = new Set<string>();
  for (const t of store.tasks) {
    for (const tag of t.tags) set.add(tag);
  }
  return [...set].sort();
});

const selectedTasksList = computed(() => store.tasks.filter((t) => targetIds.value.includes(t.id)));

function withinDays(iso: string | null | undefined, days: number): boolean {
  if (!iso) return false;
  const ms = Date.parse(iso);
  return !Number.isNaN(ms) && Date.now() - ms <= days * 86_400_000;
}

const filteredTasks = computed(() => {
  const q = props.filterText.trim().toLowerCase();
  if (!q) return store.tasks;
  const tokens = q.split(/\s+/);
  return store.tasks.filter((t) =>
    tokens.every((tok) => {
      if (tok.startsWith("#")) return t.tags.some((tag) => tag.includes(tok.slice(1)));
      if (tok === "!important") return t.priority === "high" || t.priority === "urgent";
      const pMap: Record<string, string> = {
        "!p0": "none",
        "!p1": "low",
        "!p2": "medium",
        "!p3": "high",
        "!p4": "urgent",
      };
      if (tok in pMap) return t.priority === pMap[tok];
      if (tok.startsWith("!")) return t.priority === tok.slice(1);
      const recentMatch = tok.match(/^recent:(\d+)d$/);
      if (recentMatch) return withinDays(t.created_at, Number(recentMatch[1]));
      const reviewMatch = tok.match(/^review:(\d+)d$/);
      if (reviewMatch) return t.status === "done" && withinDays(t.updated_at, Number(reviewMatch[1]));
      if (tok === "due:today") return t.due_date === dateIso();
      const dueDaysMatch = tok.match(/^due:(\d+)d$/);
      if (dueDaysMatch) {
        const cutoff = dateIso(Math.max(1, Number(dueDaysMatch[1])) - 1);
        return !!t.due_date && t.status !== "done" && t.due_date <= cutoff;
      }
      if (tok === "due:overdue") {
        return !!t.due_date && t.status !== "done" && t.due_date < dateIso();
      }
      if (tok.startsWith("due:")) return t.due_date === tok.slice(4);
      if (tok === "plan:today") {
        return (
          !!t.planned_date &&
          t.status !== "done" &&
          /^\d{4}-\d{2}-\d{2}$/.test(t.planned_date) &&
          t.planned_date <= dateIso()
        );
      }
      if (tok === "plan:overdue") {
        return (
          !!t.planned_date &&
          t.status !== "done" &&
          /^\d{4}-\d{2}-\d{2}$/.test(t.planned_date) &&
          t.planned_date < dateIso()
        );
      }
      const planDaysMatch = tok.match(/^plan:(\d+)d$/);
      if (planDaysMatch) {
        const cutoff = dateIso(Math.max(1, Number(planDaysMatch[1])) - 1);
        return !!t.planned_date && t.status !== "done" && /^\d{4}-\d{2}-\d{2}$/.test(t.planned_date) && t.planned_date <= cutoff;
      }
      if (tok.startsWith("plan:")) return t.planned_date === tok.slice(5);
      return t.title.toLowerCase().includes(tok) || t.body.toLowerCase().includes(tok);
    })
  );
});

async function bulkUpdate(updates: Partial<Task>) {
  if (!targetIds.value.length) return;
  const ids = [...targetIds.value];
  if (updates.status === "done") {
    const affected = store.tasks.filter((t) => ids.includes(t.id));
    if (!confirmRecurringDone(affected)) return;
  }
  selectedIds.value = new Set();
  await Promise.all(ids.map((id) => store.updateTask(props.project.id, id, updates)));
  if (updates.project_id && updates.project_id !== props.project.id) {
    await store.selectProject(props.project.id, true);
  }
}

async function bulkAddTag(tag: string) {
  const ids = [...targetIds.value];
  await Promise.all(
    ids.map((id) => {
      const t = store.tasks.find((x) => x.id === id);
      const tags = t ? [...new Set([...t.tags, tag])] : [tag];
      return store.updateTask(props.project.id, id, { tags });
    })
  );
}

async function bulkRemoveTag(tag: string) {
  const ids = [...targetIds.value];
  await Promise.all(
    ids.map((id) => {
      const t = store.tasks.find((x) => x.id === id);
      if (!t) return Promise.resolve();
      return store.updateTask(props.project.id, id, {
        tags: t.tags.filter((x) => x !== tag),
      });
    })
  );
}

async function bulkDelete() {
  if (!targetIds.value.length) return;
  const ids = [...targetIds.value];
  const label = ids.length === 1 ? "this task" : `${ids.length} selected tasks`;
  if (!window.confirm(`${t.value.confirmDeletePrefix} ${label}${t.value.confirmDeleteSuffix}`)) return;
  selectedIds.value = new Set();
  await Promise.all(ids.map((id) => store.deleteTask(props.project.id, id)));
}

function confirmRecurringDone(tasks: Task[]): boolean {
  const recurring = tasks.filter((t) => t.recurrence && t.status !== "done");
  if (recurring.length === 0) return true;
  const label = recurring.length === 1 ? `"${recurring[0].title}" is a recurring task` : `${recurring.length} selected tasks are recurring`;
  return window.confirm(`${label}${t.value.confirmRecurringSuffix}`);
}

async function handleMoveTask(task: Task, targetBucket: string, position?: number) {
  if (targetBucket === "done" && !confirmRecurringDone([task])) return;
  await store.updateTask(props.project.id, task.id, position !== undefined ? { status: targetBucket, position } : { status: targetBucket });
}

async function handleMoveTasks(moves: Array<{ task: Task; position?: number }>, targetBucket: string) {
  if (targetBucket === "done" && !confirmRecurringDone(moves.map((m) => m.task))) return;
  await Promise.all(
    moves.map(({ task, position }) =>
      store.updateTask(props.project.id, task.id, position !== undefined ? { status: targetBucket, position } : { status: targetBucket })
    )
  );
}

async function handleToggleDone(task: Task) {
  const target = task.status === "done" ? (props.project.buckets[0] ?? "todo") : "done";
  if (target === "done" && !confirmRecurringDone([task])) return;
  await store.updateTask(props.project.id, task.id, { status: target });
}

async function handleToggleSubtask(task: Task, lineIdx: number) {
  const lines = task.body.split("\n");
  const line = lines[lineIdx];
  if (!line) return;
  lines[lineIdx] = line.replace(/^(- )\[([ xX])\]/, (_m, prefix, state) => (state.toLowerCase() === "x" ? `${prefix}[ ]` : `${prefix}[x]`));
  await store.updateTask(props.project.id, task.id, { body: lines.join("\n") });
}

async function handleSaveTask(updates: Partial<Task>) {
  if (props.isCreatingTask) {
    const bucket = updates.status || props.project.buckets[0] || "todo";
    const maxPos = store.tasks.filter((t) => t.status === bucket).reduce((m, t) => Math.max(m, t.position), 0);
    await store.createTask(props.project.id, {
      ...updates,
      position: maxPos + 1000,
    });
    emit("update:isCreatingTask", false);
    return;
  }
  if (!selectedTask.value) return;
  const taskId = selectedTask.value.id;
  const updated = await store.updateTask(props.project.id, taskId, updates);
  if (selectedTask.value?.id === taskId) selectedTask.value = updated;
}

async function handleDeleteTask() {
  if (!selectedTask.value) return;
  if (!window.confirm(`${t.value.confirmDeletePrefix} "${selectedTask.value.title}"${t.value.confirmDeleteSuffix}`)) return;
  await store.deleteTask(props.project.id, selectedTask.value.id);
  selectedTask.value = null;
}

function toggleSelectTask(task: Task) {
  const next = new Set(selectedIds.value);
  if (next.has(task.id)) next.delete(task.id);
  else next.add(task.id);
  selectedIds.value = next;
}

function toggleFilter(token: string) {
  const current = props.filterText.trim();
  const parts = current ? current.split(/\s+/) : [];
  if (parts.includes(token)) {
    emit("update:filterText", parts.filter((p) => p !== token).join(" "));
    return;
  }
  if (token.startsWith("review:") && !store.showDone) {
    store.toggleHiddenColumn("done");
  }
  emit("update:filterText", [...parts, token].join(" "));
}

useKeyboard({
  hasProject: () => true,
  isModalOpen: () =>
    !!(
      selectedTask.value ||
      props.isCreatingTask ||
      props.showShortcuts ||
      showBulkTags.value ||
      showBulkColor.value ||
      bulkPickMode.value ||
      bulkDateMode.value
    ),
  isBulkModalOpen: () => !!(showBulkTags.value || showBulkColor.value || bulkPickMode.value || bulkDateMode.value),
  visibleBuckets: visibleColumnBuckets,
  filteredTasks: () => filteredTasks.value,
  focusedTaskId,
  selectedIds,
  targetIds,
  onQuickAdd: () => openCreateModal(),
  onFocusSearch: () => emit("focus-search"),
  onToggleShortcuts: () => emit("update:showShortcuts", !props.showShortcuts),
  onCloseModals: () => {
    selectedTask.value = null;
    emit("update:isCreatingTask", false);
    emit("update:showShortcuts", false);
    emit("close-app-modals");
    showBulkTags.value = false;
    showBulkColor.value = false;
    bulkPickMode.value = null;
    bulkDateMode.value = null;
  },
  onOpenTask: (task) => {
    selectedTask.value = task;
  },
  onToggleDone: handleToggleDone,
  onBulkUpdate: bulkUpdate,
  onOpenBulkTags: () => {
    showBulkTags.value = true;
  },
  onOpenBulkColor: () => {
    showBulkColor.value = true;
  },
  onOpenBulkPick: (mode) => {
    bulkPickMode.value = mode;
  },
  onOpenBulkDate: (mode) => {
    bulkDateMode.value = mode;
  },
});

defineExpose({ toggleFilter });
</script>

<template>
  <KanbanBoard
    :project="project"
    :tasks="filteredTasks"
    :focused-task-id="focusedTaskId"
    :selected-ids="selectedIds"
    @move="handleMoveTask"
    @move-many="handleMoveTasks"
    @reorder-buckets="store.reorderBuckets(project.id, $event)"
    @add-bucket="store.addBucket(project.id, $event)"
    @rename-bucket="(from, to) => store.renameBucket(project.id, from, to)"
    @remove-bucket="store.removeBucket(project.id, $event)"
    @open="selectedTask = $event"
    @add-task="openCreateModal($event)"
    @toggle-done="handleToggleDone"
    @toggle-select="toggleSelectTask"
    @toggle-subtask="handleToggleSubtask"
    @select-many="(ids) => (selectedIds = new Set(ids))"
    @filter="toggleFilter"
  />

  <TaskModal
    v-if="selectedTask || isCreatingTask"
    :task="selectedTask"
    :buckets="project.buckets"
    :default-bucket="createBucket"
    @close="
      selectedTask = null;
      emit('update:isCreatingTask', false);
      createBucket = undefined;
    "
    @save="handleSaveTask"
    @delete="handleDeleteTask"
  />

  <ShortcutsModal v-if="showShortcuts" @close="emit('update:showShortcuts', false)" />

  <BulkColorModal v-if="showBulkColor && targetIds.length > 0" @close="showBulkColor = false" @select="(color) => bulkUpdate({ color })" />

  <BulkTagModal
    v-if="showBulkTags && targetIds.length > 0"
    :selected-tasks="selectedTasksList"
    :all-tags="allProjectTags"
    @close="showBulkTags = false"
    @add-tag="bulkAddTag"
    @remove-tag="bulkRemoveTag"
  />

  <BulkPickModal
    v-if="bulkPickMode && targetIds.length > 0"
    :title="bulkPickMode === 'column' ? 'Move to Column' : bulkPickMode === 'project' ? 'Move to Project' : 'Set Priority'"
    :items="
      bulkPickMode === 'column'
        ? project.buckets.map((b) => ({ id: b, label: b }))
        : bulkPickMode === 'project'
          ? store.projects.filter((x) => x.id !== project.id).map((p) => ({ id: p.id, label: p.title }))
          : [
              { id: 'urgent', label: 'Urgent' },
              { id: 'high', label: 'High' },
              { id: 'medium', label: 'Medium' },
              { id: 'low', label: 'Low' },
              { id: 'none', label: 'None', shortcut: '0' },
            ]
    "
    @close="bulkPickMode = null"
    @select="
      (id) => bulkUpdate(bulkPickMode === 'column' ? { status: id } : bulkPickMode === 'project' ? { project_id: id } : { priority: id })
    "
  />

  <BulkDateModal
    v-if="bulkDateMode && targetIds.length > 0"
    :title="bulkDateMode === 'due' ? 'Set Due Date' : 'Set Planned Date'"
    @close="bulkDateMode = null"
    @select="(date) => bulkUpdate(bulkDateMode === 'due' ? { due_date: date } : { planned_date: date })"
  />

  <BulkActionBar
    v-if="selectedIds.size > 0"
    :count="selectedIds.size"
    @update="bulkUpdate"
    @open-column="bulkPickMode = 'column'"
    @open-project="bulkPickMode = 'project'"
    @open-priority="bulkPickMode = 'priority'"
    @open-due="bulkDateMode = 'due'"
    @open-plan="bulkDateMode = 'plan'"
    @open-color="showBulkColor = true"
    @open-tags="showBulkTags = true"
    @delete="bulkDelete"
    @clear="selectedIds = new Set()"
  />
</template>
