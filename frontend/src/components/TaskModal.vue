<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { Archive, Check, Trash2 } from "@lucide/vue";
import { t } from "../stores/i18n";
import type { RepeatRule, Task } from "../stores/vault";
import { parseQuickAdd } from "../utils/quickAdd";
import { TASK_COLORS } from "../utils/colors";
import { continueListOnEnter } from "../utils/listContinuation";

const props = defineProps<{
  task: Task | null;
  buckets: string[];
  defaultBucket?: string;
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "save", updates: Partial<Task> & { expected_body_hash?: string }): void;
  (e: "delete"): void;
}>();

const titleInputRef = ref<HTMLInputElement | null>(null);
const title = ref(props.task?.title ?? "");
const status = ref(props.task?.status ?? props.defaultBucket ?? props.buckets[0] ?? "todo");
const priority = ref(props.task?.priority ?? "none");
const color = ref(props.task?.color ?? "");
const dueDate = ref(props.task?.due_date ?? "");
const plannedDate = ref(props.task?.planned_date ?? "");
const tagsText = ref(props.task?.tags.join(", ") ?? "");
const body = ref(props.task?.body ?? "");
const repeatUnit = ref<"" | RepeatRule["unit"]>(props.task?.repeat?.unit ?? "");
const repeatEvery = ref(props.task?.repeat?.every ?? 1);
const repeatFrom = ref<RepeatRule["from"]>(props.task?.repeat?.from ?? "completion");
const newChecklistItem = ref("");
const ignoredTokens = ref<Set<string>>(new Set());
const detectedTokens = ref<string[]>([]);

function addChecklistItem() {
  const text = newChecklistItem.value.trim();
  if (!text) return;
  const line = `- [ ] ${text}`;
  body.value = body.value ? `${body.value.replace(/\n+$/, "")}\n${line}` : line;
  newChecklistItem.value = "";
}

onMounted(() => {
  titleInputRef.value?.focus();
});

watch(
  () => props.task,
  (t) => {
    title.value = t?.title ?? "";
    status.value = t?.status ?? props.buckets[0] ?? "todo";
    priority.value = t?.priority ?? "none";
    color.value = t?.color ?? "";
    dueDate.value = t?.due_date ?? "";
    plannedDate.value = t?.planned_date ?? "";
    tagsText.value = t?.tags.join(", ") ?? "";
    body.value = t?.body ?? "";
    repeatUnit.value = t?.repeat?.unit ?? "";
    repeatEvery.value = t?.repeat?.every ?? 1;
    repeatFrom.value = t?.repeat?.from ?? "completion";
    ignoredTokens.value = new Set();
    detectedTokens.value = [];
  }
);

function syncFromTitle(val: string) {
  if (props.task) return;
  const parsed = parseQuickAdd(val, props.buckets, ignoredTokens.value);
  priority.value = parsed.priority;
  dueDate.value = parsed.due_date ?? "";
  plannedDate.value = parsed.planned_date ?? "";
  tagsText.value = parsed.tags.join(", ");
  if (parsed.status) status.value = parsed.status;
  detectedTokens.value = parsed.matchedTokens;
}

function ignoreToken(tok: string) {
  ignoredTokens.value = new Set(ignoredTokens.value).add(tok.toLowerCase());
  syncFromTitle(title.value);
}

watch(title, syncFromTitle);

function toggleCurrentLine(e: KeyboardEvent) {
  const el = e.target as HTMLTextAreaElement;
  const pos = el.selectionStart;
  const text = body.value;
  const lineStart = text.lastIndexOf("\n", pos - 1) + 1;
  const lineEndIdx = text.indexOf("\n", pos);
  const lineEnd = lineEndIdx === -1 ? text.length : lineEndIdx;
  const line = text.slice(lineStart, lineEnd);

  let nextLine = line;
  if (/^(\s*- )\[ \]/.test(line)) {
    nextLine = line.replace(/^(\s*- )\[ \]/, "$1[x]");
  } else if (/^(\s*- )\[[xX]\]/.test(line)) {
    nextLine = line.replace(/^(\s*- )\[[xX]\]/, "$1[ ]");
  } else {
    nextLine = `- [ ] ${line}`;
  }

  body.value = text.slice(0, lineStart) + nextLine + text.slice(lineEnd);
  requestAnimationFrame(() => {
    const delta = nextLine.length - line.length;
    el.selectionStart = el.selectionEnd = Math.max(lineStart, pos + delta);
  });
}

function buildRepeatRule(): RepeatRule | null {
  if (!repeatUnit.value) return null;
  const rule: RepeatRule = {
    every: Math.max(1, Number(repeatEvery.value) || 1),
    unit: repeatUnit.value,
    from: repeatFrom.value,
  };
  if (repeatUnit.value === "week" && props.task?.repeat?.weekdays?.length) {
    rule.weekdays = [...props.task.repeat.weekdays];
  }
  return rule;
}

function onNotesEnter(e: KeyboardEvent) {
  if (e.isComposing || e.shiftKey || e.ctrlKey || e.metaKey || e.altKey) return;
  const el = e.currentTarget as HTMLTextAreaElement;
  const edit = continueListOnEnter(el.value, el.selectionStart ?? el.value.length, el.selectionEnd ?? el.value.length);
  if (!edit) return;
  e.preventDefault();
  el.setRangeText(edit.insert, edit.from, edit.to, "end");
  el.setSelectionRange(edit.cursor, edit.cursor);
  body.value = el.value;
}

function submit() {
  const manualTags = tagsText.value
    .split(",")
    .map((t) => t.trim().replace(/^#/, "").toLowerCase())
    .filter(Boolean);
  const repeat = buildRepeatRule();

  if (!props.task) {
    const parsed = parseQuickAdd(title.value, props.buckets, ignoredTokens.value);
    const tags = Array.from(new Set([...manualTags, ...parsed.tags]));
    emit("save", {
      title: parsed.title,
      status: parsed.status ?? status.value,
      priority: priority.value !== "none" ? priority.value : parsed.priority,
      color: color.value || null,
      due_date: dueDate.value || parsed.due_date || null,
      planned_date: plannedDate.value || parsed.planned_date || null,
      tags,
      repeat,
      body: body.value,
    });
  } else {
    const bodyChanged = body.value !== (props.task.body ?? "");
    emit("save", {
      title: title.value.trim() || "Untitled Task",
      status: status.value,
      priority: priority.value,
      color: color.value || null,
      due_date: dueDate.value || null,
      planned_date: plannedDate.value || null,
      tags: manualTags,
      repeat,
      ...(bodyChanged
        ? {
            body: body.value,
            ...(props.task.body_hash ? { expected_body_hash: props.task.body_hash } : {}),
          }
        : {}),
    });
  }
  emit("close");
}
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <div class="modal" @keydown.ctrl.enter="submit" @keydown.meta.enter="submit">
      <header class="modal-header">
        <input ref="titleInputRef" v-model="title" class="title-input" :placeholder="t.taskTitle" />
      </header>

      <div class="token-pills-wrap" :class="{ open: !task && detectedTokens.length }">
        <div class="token-pills">
          <button
            v-for="tok in detectedTokens"
            :key="tok"
            type="button"
            class="token-pill"
            :title="t.keepAsPlainText"
            @click="ignoreToken(tok)"
          >
            {{ tok }} <span aria-hidden="true">×</span>
          </button>
        </div>
      </div>

      <label class="full">
        Notes (Ctrl+Space to toggle checklist)
        <textarea
          v-model="body"
          rows="12"
          :placeholder="t.notesPlaceholder"
          @keydown.ctrl.space.prevent="toggleCurrentLine"
          @keydown.enter="onNotesEnter"
        />
      </label>

      <div class="add-checklist">
        <input v-model="newChecklistItem" type="text" :placeholder="t.addChecklistItem" @keydown.enter.prevent="addChecklistItem" />
        <button type="button" class="btn-secondary" @click="addChecklistItem">
          {{ t.add }}
        </button>
      </div>

      <label class="full">
        Tags
        <input v-model="tagsText" type="text" placeholder="comma separated" />
      </label>

      <div class="fields">
        <label>
          {{ t.bucket }}
          <select v-model="status">
            <option v-for="b in buckets" :key="b" :value="b">{{ b }}</option>
          </select>
        </label>
        <label>
          {{ t.priority }}
          <select v-model="priority">
            <option value="none">none</option>
            <option value="low">low</option>
            <option value="medium">medium</option>
            <option value="high">high</option>
            <option value="urgent">urgent</option>
          </select>
        </label>
        <label>
          {{ t.dueDate }}
          <input v-model="dueDate" type="date" />
        </label>
        <label>
          {{ t.planned }}
          <input v-model="plannedDate" type="date" />
        </label>
      </div>

      <div class="fields">
        <label>
          {{ t.repeat }}
          <select v-model="repeatUnit">
            <option value="">{{ t.repeatNone }}</option>
            <option value="day">{{ t.repeatDay }}</option>
            <option value="week">{{ t.repeatWeek }}</option>
            <option value="month">{{ t.repeatMonth }}</option>
            <option value="year">{{ t.repeatYear }}</option>
          </select>
        </label>
        <label v-if="repeatUnit">
          &times;
          <input v-model.number="repeatEvery" type="number" min="1" />
        </label>
        <label v-if="repeatUnit">
          &nbsp;
          <select v-model="repeatFrom">
            <option value="completion">{{ t.repeatFromCompletion }}</option>
            <option value="due">{{ t.repeatFromDue }}</option>
          </select>
        </label>
      </div>

      <label class="full">
        {{ t.color }}
        <div class="color-row">
          <button
            v-for="c in TASK_COLORS"
            :key="c.id || 'none'"
            type="button"
            class="color-dot"
            :class="{ active: color === c.id, none: !c.id }"
            :style="c.id ? { background: c.hex } : undefined"
            :title="c.label"
            @click="color = c.id"
          />
        </div>
      </label>

      <footer class="modal-footer">
        <div v-if="task" class="actions">
          <button class="btn-danger" @click="emit('delete')"><Trash2 :size="15" /> {{ t.delete }}</button>
          <button
            v-if="task.status !== 'done'"
            type="button"
            class="btn-secondary"
            @click="
              emit('save', { status: 'done' });
              emit('close');
            "
          >
            <Check :size="15" /> Done
          </button>
          <button
            v-if="task.status !== 'archive'"
            type="button"
            class="btn-secondary"
            @click="
              emit('save', { status: 'archive' });
              emit('close');
            "
          >
            <Archive :size="15" /> Archive
          </button>
        </div>
        <span v-else />
        <div class="actions">
          <button class="btn-secondary" @click="emit('close')">
            {{ t.cancel }}
          </button>
          <button class="btn-primary" @click="submit">{{ t.save }}</button>
        </div>
      </footer>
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
  width: fit-content;
  min-width: min(920px, 94vw);
  max-width: 96vw;
  max-height: 90vh;
  overflow-y: auto;
  border-radius: 12px;
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
  box-shadow: 0 20px 40px rgba(15, 23, 42, 0.25);
}
.modal-header {
  display: flex;
  gap: 0.5rem;
  align-items: center;
}
.title-input {
  flex: 1;
  font-size: 1.15rem;
  font-weight: 600;
  border: 1px solid var(--theme-border);
  background: var(--theme-bg-base);
  color: var(--theme-text-input);
  border-radius: 6px;
  padding: 0.45rem 0.6rem;
}

.token-pills-wrap {
  display: grid;
  grid-template-rows: 0fr;
  opacity: 0;
  margin-top: -12px;
  transition:
    grid-template-rows 0.18s ease,
    opacity 0.18s ease,
    margin-top 0.18s ease;
}

.token-pills-wrap.open {
  grid-template-rows: 1fr;
  opacity: 1;
  margin-top: -6px;
}

.token-pills {
  overflow: hidden;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.token-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  font-size: 11px;
  border-radius: 999px;
  border: 1px solid var(--theme-border);
  background: var(--theme-bg-base);
  color: var(--theme-text-muted);
  cursor: pointer;
}

.token-pill:hover {
  color: var(--theme-text-input);
  border-color: var(--theme-accent);
}
.fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 0.6rem;
}
textarea {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  resize: both;
  min-width: 100%;
}
.modal-footer {
  padding-top: 0.4rem;
}
.btn-secondary {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}
.color-row {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.3rem 0;
}
.color-dot {
  width: 20px;
  height: 20px;
  padding: 0;
  border-radius: 999px;
  border: 2px solid transparent;
  cursor: pointer;
}
.color-dot.none {
  background: #f1f5f9;
  border-color: #cbd5e1;
}
.color-dot.active {
  box-shadow:
    0 0 0 2px #fff,
    0 0 0 4px #4f46e5;
}
.add-checklist {
  display: flex;
  gap: 0.4rem;
}
.add-checklist input {
  flex: 1;
}
</style>
