<script setup lang="ts">
import { computed, ref } from "vue";
import { Eye, EyeOff, MoreVertical, Plus } from "@lucide/vue";
import { t } from "../stores/i18n";
import { useVaultStore, type Project, type Task } from "../stores/vault";
import { dateIso } from "../utils/dates";
import ColumnModal from "./ColumnModal.vue";
import TaskCard from "./TaskCard.vue";

const store = useVaultStore();

const props = defineProps<{
  project: Project;
  tasks: Task[];
  focusedTaskId?: string | null;
  selectedIds?: Set<string>;
}>();

const emit = defineEmits<{
  (e: "move", task: Task, targetBucket: string, position?: number): void;
  (e: "move-many", moves: Array<{ task: Task; position?: number }>, targetBucket: string): void;
  (e: "reorder-buckets", buckets: string[]): void;
  (e: "add-bucket", name: string): void;
  (e: "rename-bucket", from: string, to: string): void;
  (e: "remove-bucket", name: string): void;
  (e: "open", task: Task): void;
  (e: "add-task", bucket: string): void;
  (e: "toggle-done", task: Task): void;
  (e: "toggle-select", task: Task): void;
  (e: "toggle-subtask", task: Task, lineIdx: number): void;
  (e: "select-many", ids: string[]): void;
  (e: "filter", token: string): void;
}>();

const draggedTask = ref<Task | null>(null);
const draggedBucket = ref<string | null>(null);
const dropTargetTaskId = ref<string | null>(null);
const dropTaskAfter = ref(false);
const dropTargetBucket = ref<string | null>(null);
const dropTargetColBucket = ref<string | null>(null);
const dropColAfter = ref(false);
const marqueeStart = ref<{ x: number; y: number } | null>(null);
const marqueeEnd = ref<{ x: number; y: number } | null>(null);

const marqueeStyle = computed(() => {
  if (!marqueeStart.value || !marqueeEnd.value) return null;
  const left = Math.min(marqueeStart.value.x, marqueeEnd.value.x);
  const top = Math.min(marqueeStart.value.y, marqueeEnd.value.y);
  const width = Math.abs(marqueeEnd.value.x - marqueeStart.value.x);
  const height = Math.abs(marqueeEnd.value.y - marqueeStart.value.y);
  return {
    left: `${left}px`,
    top: `${top}px`,
    width: `${width}px`,
    height: `${height}px`,
  };
});

function onBoardMouseDown(e: MouseEvent) {
  if (e.button !== 0) return;
  const target = e.target as HTMLElement;
  if (target.closest(".card, .column-header, button, input, select")) return;
  marqueeStart.value = { x: e.clientX, y: e.clientY };
  marqueeEnd.value = { x: e.clientX, y: e.clientY };

  const onMove = (ev: MouseEvent) => {
    marqueeEnd.value = { x: ev.clientX, y: ev.clientY };
    if (!marqueeStart.value) return;
    const l = Math.min(marqueeStart.value.x, ev.clientX);
    const r = Math.max(marqueeStart.value.x, ev.clientX);
    const t = Math.min(marqueeStart.value.y, ev.clientY);
    const b = Math.max(marqueeStart.value.y, ev.clientY);
    if (r - l < 4 && b - t < 4) return;
    const ids: string[] = [];
    document.querySelectorAll<HTMLElement>(".card[data-task-id]").forEach((el) => {
      const rect = el.getBoundingClientRect();
      if (rect.right >= l && rect.left <= r && rect.bottom >= t && rect.top <= b) {
        const id = el.dataset.taskId;
        if (id) ids.push(id);
      }
    });
    emit("select-many", ids);
  };

  const onUp = () => {
    marqueeStart.value = null;
    marqueeEnd.value = null;
    window.removeEventListener("mousemove", onMove);
    window.removeEventListener("mouseup", onUp);
  };

  window.addEventListener("mousemove", onMove);
  window.addEventListener("mouseup", onUp);
}
const newBucketName = ref("");
const menuBucket = ref<string | null>(null);
const gridVersion = ref(0);
const horizonDays = ref<number>(Number(localStorage.getItem("my-notes-horizon") || "0") || 0);

function setHorizon(val: string) {
  const n = Math.max(0, Number(val) || 0);
  horizonDays.value = n;
  localStorage.setItem("my-notes-horizon", String(n));
}

const hasDone = computed(() => props.project.buckets.some((b) => b.toLowerCase() === "done"));
const hasArchive = computed(() => props.project.buckets.some((b) => b.toLowerCase() === "archive"));

const visibleBuckets = computed(() =>
  props.project.buckets.filter((b) => {
    const lower = b.toLowerCase();
    if (lower === "done" && !store.showDone) return false;
    if (lower === "archive" && !store.showArchive) return false;
    return true;
  })
);

function getGridCols(bucket: string): number {
  void gridVersion.value;
  const raw = localStorage.getItem(`my-notes-col-grid:${props.project.id}:${bucket}`);
  const n = Number(raw);
  return n === 2 || n === 3 ? n : 1;
}

function setGridCols(bucket: string, cols: number) {
  localStorage.setItem(`my-notes-col-grid:${props.project.id}:${bucket}`, String(cols));
  gridVersion.value++;
}

function submitNewBucket() {
  const name = newBucketName.value.trim();
  if (!name) return;
  emit("add-bucket", name);
  newBucketName.value = "";
}

const displayedBuckets = computed<Array<{ name: string; ghost?: boolean }>>(() => {
  const list = visibleBuckets.value;
  const dragged = draggedBucket.value;
  if (!dragged) return list.map((name) => ({ name }));
  const remaining: Array<{ name: string; ghost?: boolean }> = list.filter((b) => b !== dragged).map((name) => ({ name }));
  const target = dropTargetColBucket.value;
  if (target && target !== dragged) {
    const idx = remaining.findIndex((b) => b.name === target);
    if (idx !== -1) {
      remaining.splice(dropColAfter.value ? idx + 1 : idx, 0, {
        name: dragged,
        ghost: true,
      });
      return remaining;
    }
  }
  return list.map((name) => ({ name, ghost: name === dragged }));
});

function displayedTasks(bucket: string): Array<Task & { _ghost?: boolean }> {
  const dragged = draggedTask.value;
  const cutoff = horizonDays.value > 0 ? dateIso(horizonDays.value - 1) : null;
  const list: Array<Task & { _ghost?: boolean }> = props.tasks.filter((t) => {
    if (t.status !== bucket) return false;
    if (cutoff && t.planned_date && /^\d{4}-\d{2}-\d{2}$/.test(t.planned_date) && t.planned_date > cutoff) {
      return false;
    }
    return true;
  });
  if (!dragged || dropTargetBucket.value !== bucket) return list;

  const ghost: Task & { _ghost?: boolean } = {
    ...dragged,
    id: `__ghost_${dragged.id}`,
    _ghost: true,
  };
  if (dropTargetTaskId.value) {
    const idx = list.findIndex((t) => t.id === dropTargetTaskId.value);
    if (idx !== -1) {
      const next = [...list];
      next.splice(dropTaskAfter.value ? idx + 1 : idx, 0, ghost);
      return next;
    }
  }
  return [...list, ghost];
}
function onColDragOver(e: DragEvent, bucket: string, isGhost?: boolean) {
  if (draggedTask.value) {
    if (dropTargetBucket.value !== bucket) {
      dropTargetTaskId.value = null;
    }
    dropTargetBucket.value = bucket;
    return;
  }
  if (draggedBucket.value && !isGhost) {
    const el = e.currentTarget as HTMLElement;
    const rect = el.getBoundingClientRect();
    dropTargetColBucket.value = bucket;
    dropColAfter.value = e.clientX >= rect.left + rect.width / 2;
  }
}

function clearDrag() {
  draggedTask.value = null;
  draggedBucket.value = null;
  dropTargetTaskId.value = null;
  dropTaskAfter.value = false;
  dropTargetBucket.value = null;
  dropTargetColBucket.value = null;
  dropColAfter.value = false;
}

function getMovingTasks(dragged: Task): Task[] {
  if (props.selectedIds?.has(dragged.id) && props.selectedIds.size > 1) {
    return props.tasks
      .filter((t) => props.selectedIds!.has(t.id))
      .sort((a, b) => a.position - b.position);
  }
  return [dragged];
}

function onDropOnCard(targetTask: Task) {
  const dragged = draggedTask.value;
  const after = dropTaskAfter.value;
  if (!dragged || dragged.id === targetTask.id) {
    clearDrag();
    return;
  }
  const movingTasks = getMovingTasks(dragged);
  if (movingTasks.length > 1 && dragged.status === targetTask.status) {
    clearDrag();
    return;
  }
  const movingIds = new Set(movingTasks.map((t) => t.id));
  const colTasks = props.tasks.filter((t) => t.status === targetTask.status && !movingIds.has(t.id));
  const idx = colTasks.findIndex((t) => t.id === targetTask.id);
  if (movingTasks.length === 1) {
    let newPos: number;
    if (after) {
      const next = idx < colTasks.length - 1 ? colTasks[idx + 1] : null;
      newPos = next ? (targetTask.position + next.position) / 2 : targetTask.position + 1000;
    } else {
      const prev = idx > 0 ? colTasks[idx - 1] : null;
      newPos = prev ? (prev.position + targetTask.position) / 2 : targetTask.position - 500;
    }
    emit("move", dragged, targetTask.status, newPos);
  } else {
    const k = movingTasks.length;
    const moves = movingTasks.map((task, i) => {
      let position: number;
      if (after) {
        const next = idx < colTasks.length - 1 ? colTasks[idx + 1] : null;
        position = next
          ? targetTask.position + ((next.position - targetTask.position) / (k + 1)) * (i + 1)
          : targetTask.position + 1000 * (i + 1);
      } else {
        const prev = idx > 0 ? colTasks[idx - 1] : null;
        position = prev
          ? prev.position + ((targetTask.position - prev.position) / (k + 1)) * (i + 1)
          : targetTask.position - 1000 * (k - i);
      }
      return { task, position };
    });
    emit("move-many", moves, targetTask.status);
  }
  clearDrag();
}

function onDrop(targetBucket: string) {
  if (draggedBucket.value && dropTargetColBucket.value && dropTargetColBucket.value !== draggedBucket.value) {
    const next = [...props.project.buckets];
    const fromIdx = next.indexOf(draggedBucket.value);
    if (fromIdx !== -1) {
      next.splice(fromIdx, 1);
      const toIdx = next.indexOf(dropTargetColBucket.value);
      if (toIdx !== -1) {
        next.splice(dropColAfter.value ? toIdx + 1 : toIdx, 0, draggedBucket.value);
        emit("reorder-buckets", next);
      }
    }
  } else if (draggedTask.value) {
    if (dropTargetTaskId.value && dropTargetTaskId.value !== draggedTask.value.id) {
      const targetTask = props.tasks.find((t) => t.id === dropTargetTaskId.value);
      if (targetTask && targetTask.status === targetBucket) {
        onDropOnCard(targetTask);
        return;
      }
    }
    if (draggedTask.value.status !== targetBucket) {
      const movingTasks = getMovingTasks(draggedTask.value);
      if (movingTasks.length === 1) {
        emit("move", draggedTask.value, targetBucket);
      } else {
        const movingIds = new Set(movingTasks.map((t) => t.id));
        const colTasks = props.tasks.filter((t) => t.status === targetBucket && !movingIds.has(t.id));
        const lastPos = colTasks.length > 0 ? Math.max(...colTasks.map((t) => t.position)) : 0;
        const moves = movingTasks.map((task, i) => ({
          task,
          position: lastPos + 1000 * (i + 1),
        }));
        emit("move-many", moves, targetBucket);
      }
    }
  }
  clearDrag();
}
</script>

<template>
  <div class="board" @mousedown="onBoardMouseDown" @dragover.prevent @drop="onDrop(dropTargetColBucket || '')">
    <section
      v-for="col in displayedBuckets"
      :key="col.name"
      class="column"
      :class="[`grid-${getGridCols(col.name)}`, { ghost: col.ghost }]"
      @dragover.prevent="onColDragOver($event, col.name, col.ghost)"
      @drop.stop="onDrop(col.name)"
    >
      <header class="column-header" draggable="true" @dragstart="draggedBucket = col.name" @dragend="clearDrag">
        <div class="column-title">
          <h3>{{ col.name }}</h3>
        </div>
        <div class="column-actions">
          <span class="count">{{ tasks.filter((t) => t.status === col.name).length }}</span>
          <button class="col-menu" title="Add task to column" @click="emit('add-task', col.name)">
            <Plus :size="14" />
          </button>
          <button class="col-menu" title="Column options" @click="menuBucket = col.name">
            <MoreVertical :size="14" />
          </button>
        </div>
      </header>

      <div
        class="cards"
        :style="{
          gridTemplateColumns: `repeat(${getGridCols(col.name)}, minmax(0, 1fr))`,
        }"
      >
        <TaskCard
          v-for="task in displayedTasks(col.name)"
          :key="task.id"
          :task="task"
          :is-ghost="task._ghost"
          :is-dragging="draggedTask?.id === task.id && !task._ghost"
          :is-focused="focusedTaskId === task.id && !task._ghost"
          :is-selected="selectedIds?.has(task.id) && !task._ghost"
          @dragstart="
            draggedTask = $event;
            dropTargetBucket = col.name;
            dropTargetTaskId = $event.id;
            dropTaskAfter = false;
          "
          @dragover-card="
            (t, after) => {
              if (draggedTask && !task._ghost) {
                dropTargetTaskId = t.id;
                dropTaskAfter = after;
              }
            }
          "
          @dragend="clearDrag"
          @drop-on="onDropOnCard"
          @open="emit('open', $event)"
          @toggle-done="emit('toggle-done', $event)"
          @toggle-select="emit('toggle-select', $event)"
          @toggle-subtask="(t, idx) => emit('toggle-subtask', t, idx)"
          @filter="emit('filter', $event)"
        />
      </div>
    </section>

    <div class="board-end">
      <form class="add-column" @submit.prevent="submitNewBucket">
        <input v-model="newBucketName" type="text" :placeholder="t.addColumn" />
        <button type="submit" :title="t.addColumn">
          <Plus :size="15" />
        </button>
      </form>

      <div v-if="hasDone || hasArchive" class="visibility-toggles">
        <button v-if="hasDone" type="button" class="toggle-btn" @click="store.toggleHiddenColumn('done')">
          <component :is="store.showDone ? EyeOff : Eye" :size="14" />
          {{ store.showDone ? t.hideDone : t.showDone }}
        </button>
        <button v-if="hasArchive" type="button" class="toggle-btn" @click="store.toggleHiddenColumn('archive')">
          <component :is="store.showArchive ? EyeOff : Eye" :size="14" />
          {{ store.showArchive ? t.hideArchive : t.showArchive }}
        </button>
        <label class="horizon-row" title="Hide tasks planned further away than N days (0 = off)">
          <span>Horizon (d)</span>
          <input type="number" min="0" :value="horizonDays" @input="setHorizon(($event.target as HTMLInputElement).value)" />
        </label>
      </div>
    </div>

    <ColumnModal
      v-if="menuBucket"
      :bucket="menuBucket"
      :can-delete="project.buckets.length > 1"
      :grid-cols="getGridCols(menuBucket)"
      @close="menuBucket = null"
      @rename="(next) => emit('rename-bucket', menuBucket!, next)"
      @set-grid="(cols) => setGridCols(menuBucket!, cols)"
      @delete="emit('remove-bucket', menuBucket!)"
    />

    <div v-if="marqueeStyle" class="marquee" :style="marqueeStyle" />
  </div>
</template>

<style scoped>
.board {
  display: flex;
  overflow-x: auto;
  flex: 1;
  align-items: stretch;
  user-select: none;
}
.column {
  min-width: 280px;
  flex: 1;
  background: var(--theme-bg-column);
  border-right: 1px solid var(--theme-border);
  padding: 0.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.column.grid-2 {
  min-width: 420px;
  flex: 1.5;
}
.column.grid-3 {
  min-width: 560px;
  flex: 2;
}
.column.ghost {
  opacity: 0.5;
  pointer-events: none;
}
.marquee {
  position: fixed;
  border: 1px solid var(--theme-primary);
  background: color-mix(in srgb, var(--theme-primary) 15%, transparent);
  pointer-events: none;
  z-index: 60;
}
.column:last-child {
  border-right: none;
}
.column-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  cursor: grab;
}
.column-title {
  display: flex;
  align-items: center;
  gap: 0.35rem;
}
.grip {
  color: var(--theme-text-muted);
  opacity: 0.7;
}
.column-header h3 {
  margin: 0;
  font-size: 0.9rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  color: var(--theme-text-main);
}
.count {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--theme-text-muted);
  background: var(--theme-bg-card);
  padding: 0.1rem 0.45rem;
  border-radius: 999px;
}
.quick-add {
  display: flex;
  gap: 0.35rem;
}
.quick-add input {
  flex: 1;
  min-width: 0;
  font-size: 0.85rem;
  padding: 0.4rem 0.55rem;
  border: 1px solid var(--theme-border);
  border-radius: 6px;
  background: var(--theme-bg-card);
  color: var(--theme-text-input);
}
.quick-add button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--theme-primary);
  color: #fff;
  border: none;
  border-radius: 6px;
  padding: 0 0.55rem;
  cursor: pointer;
}
.cards {
  display: grid;
  gap: 0.35rem;
  padding: 8px 6px;
  overflow-y: auto;
  align-content: start;
}
.column-actions {
  display: flex;
  align-items: center;
  gap: 0.3rem;
}
.col-menu {
  background: transparent;
  border: none;
  color: var(--theme-text-muted);
  cursor: pointer;
  padding: 0.15rem;
  display: inline-flex;
  border-radius: 4px;
}
.col-menu:hover {
  background: var(--theme-bg-card);
  color: var(--theme-text-main);
}
.board-end {
  min-width: 200px;
  padding: 0.75rem;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}
.add-column {
  display: flex;
  align-items: flex-start;
  gap: 0.35rem;
}
.visibility-toggles {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}
.toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  background: transparent;
  border: 1px solid var(--theme-border);
  border-radius: 6px;
  padding: 0.35rem 0.55rem;
  font-size: 0.8rem;
  color: var(--theme-text-muted);
  cursor: pointer;
}
.toggle-btn:hover {
  background: var(--theme-bg-column);
  color: var(--theme-text-main);
}
.horizon-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.4rem;
  font-size: 0.8rem;
  color: var(--theme-text-muted);
  padding: 0.2rem 0.1rem;
}
.horizon-row input {
  width: 56px;
  padding: 0.25rem 0.4rem;
  border: 1px solid var(--theme-border);
  border-radius: 6px;
  background: var(--theme-bg-card);
  color: var(--theme-text-input);
  font-size: 0.8rem;
}
.add-column input {
  flex: 1;
  min-width: 0;
  padding: 0.38rem 0.5rem;
  border: 1px solid var(--theme-border);
  border-radius: 6px;
  background: var(--theme-bg-card);
  color: var(--theme-text-input);
  font-size: 0.85rem;
}
.add-column button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--theme-primary);
  color: #fff;
  border: none;
  border-radius: 6px;
  padding: 0.42rem 0.5rem;
  cursor: pointer;
}
</style>
