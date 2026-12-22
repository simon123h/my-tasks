import { reactive, ref } from "vue";

export interface Project {
  id: string;
  title: string;
  buckets: string[];
  position?: number;
}

export interface Task {
  id: string;
  project_id: string;
  title: string;
  status: string;
  position: number;
  tags: string[];
  due_date: string | null;
  planned_date: string | null;
  recurrence?: string | null;
  priority: string;
  color: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  body: string;
}

function createVaultStore() {
  const projects = ref<Project[]>([]);
  const tasks = ref<Task[]>([]);
  const activeProjectId = ref<string | null>(null);
  const showDone = ref(false);
  const showArchive = ref(false);
  const connectionError = ref(false);

  // Guards against stale reads overwriting optimistic state: a full task
  // reload (e.g. triggered by window focus, which browsers fire right after a
  // drag & drop) can race with an in-flight PATCH and return the old version.
  let pendingMutations = 0;
  let mutationGen = 0;
  let loadSeq = 0;
  const taskReqSeq = new Map<string, number>();

  async function trackMutation<T>(fn: () => Promise<T>): Promise<T> {
    pendingMutations++;
    mutationGen++;
    try {
      return await fn();
    } finally {
      pendingMutations--;
      mutationGen++;
    }
  }

  async function loadProjects(initialProjectId?: string) {
    try {
      const res = await fetch("/api/projects");
      if (!res.ok) return;
      connectionError.value = false;
      projects.value = await res.json();
      const target = (initialProjectId && projects.value.find((p) => p.id === initialProjectId)?.id) || projects.value[0]?.id;
      if (target) {
        await selectProject(target);
      }
    } catch {
      connectionError.value = true;
    }
  }

  async function createProject(title: string) {
    const res = await fetch("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    });
    const created: Project = await res.json();
    projects.value.push(created);
    await selectProject(created.id);
    return created;
  }

  async function selectProject(projectId: string, force = false) {
    const switching = force || activeProjectId.value !== projectId;
    const seq = ++loadSeq;
    const genAtStart = mutationGen;
    const excluded: string[] = [];
    if (!showDone.value) excluded.push("done");
    if (!showArchive.value) excluded.push("archive");
    const qs = excluded.length ? `?exclude=${excluded.join(",")}` : "";
    try {
      const res = await fetch(`/api/projects/${encodeURIComponent(projectId)}/tasks${qs}`);
      if (!res.ok) return;
      connectionError.value = false;
      const data: Task[] = await res.json();
      // Drop responses superseded by a newer load.
      if (seq !== loadSeq) return;
      // Drop background refreshes that overlapped a write: they may contain
      // pre-write data. Explicit project switches always apply.
      if (!switching && (pendingMutations > 0 || mutationGen !== genAtStart)) return;
      activeProjectId.value = projectId;
      tasks.value = data;
    } catch {
      connectionError.value = true;
    }
  }

  async function toggleHiddenColumn(which: "done" | "archive") {
    if (which === "done") showDone.value = !showDone.value;
    else showArchive.value = !showArchive.value;
    if (activeProjectId.value) {
      await selectProject(activeProjectId.value, true);
    }
  }

  async function createTask(projectId: string, payload: Partial<Task>) {
    return trackMutation(async () => {
      const res = await fetch(`/api/projects/${encodeURIComponent(projectId)}/tasks`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const created: Task = await res.json();
      tasks.value.push(created);
      return created;
    });
  }

  async function updateTask(projectId: string, taskId: string, updates: Partial<Task>) {
    return trackMutation(async () => {
      const idx = tasks.value.findIndex((t) => t.id === taskId);
      if (idx !== -1) {
        tasks.value[idx] = { ...tasks.value[idx], ...updates };
        tasks.value.sort((a, b) => a.position - b.position || a.title.localeCompare(b.title));
      }
      const reqSeq = (taskReqSeq.get(taskId) ?? 0) + 1;
      taskReqSeq.set(taskId, reqSeq);
      const res = await fetch(`/api/projects/${encodeURIComponent(projectId)}/tasks/${encodeURIComponent(taskId)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updates),
      });
      const updated: Task = await res.json();
      // Ignore responses of older PATCHes for the same task (rapid re-moves).
      if (taskReqSeq.get(taskId) !== reqSeq) return updated;
      const freshIdx = tasks.value.findIndex((t) => t.id === taskId);
      if (freshIdx !== -1) tasks.value[freshIdx] = updated;
      tasks.value.sort((a, b) => a.position - b.position || a.title.localeCompare(b.title));
      return updated;
    });
  }

  async function renameProject(projectId: string, title: string) {
    const proj = projects.value.find((p) => p.id === projectId);
    if (proj) proj.title = title;
    await fetch(`/api/projects/${encodeURIComponent(projectId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    });
  }

  async function reorderProjects(orderedIds: string[]) {
    const map = new Map(projects.value.map((p) => [p.id, p]));
    projects.value = orderedIds.map((id) => map.get(id)).filter((p): p is Project => !!p);
    await Promise.all(
      orderedIds.map((id, idx) =>
        fetch(`/api/projects/${encodeURIComponent(id)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ position: (idx + 1) * 1000 }),
        })
      )
    );
  }

  async function reorderBuckets(projectId: string, buckets: string[]) {
    const proj = projects.value.find((p) => p.id === projectId);
    if (proj) proj.buckets = buckets;
    await fetch(`/api/projects/${encodeURIComponent(projectId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ buckets }),
    });
  }

  async function addBucket(projectId: string, name: string) {
    const proj = projects.value.find((p) => p.id === projectId);
    if (!proj || proj.buckets.includes(name)) return;
    const next = [...proj.buckets, name];
    await reorderBuckets(projectId, next);
  }

  async function renameBucket(projectId: string, from: string, to: string) {
    const proj = projects.value.find((p) => p.id === projectId);
    if (!proj || !to || from === to) return;
    const next = proj.buckets.map((b) => (b === from ? to : b));
    proj.buckets = next;
    for (const t of tasks.value) {
      if (t.status === from) t.status = to;
    }
    await fetch(`/api/projects/${encodeURIComponent(projectId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ buckets: next, rename_bucket: { from, to } }),
    });
  }

  async function removeBucket(projectId: string, name: string) {
    const proj = projects.value.find((p) => p.id === projectId);
    if (!proj || proj.buckets.length <= 1) return;
    const next = proj.buckets.filter((b) => b !== name);
    await reorderBuckets(projectId, next);
  }

  async function deleteTask(projectId: string, taskId: string) {
    await trackMutation(() =>
      fetch(`/api/projects/${encodeURIComponent(projectId)}/tasks/${encodeURIComponent(taskId)}`, {
        method: "DELETE",
      })
    );
    tasks.value = tasks.value.filter((t) => t.id !== taskId);
  }

  return reactive({
    projects,
    tasks,
    activeProjectId,
    showDone,
    showArchive,
    connectionError,
    loadProjects,
    createProject,
    renameProject,
    reorderProjects,
    reorderBuckets,
    addBucket,
    renameBucket,
    removeBucket,
    selectProject,
    toggleHiddenColumn,
    createTask,
    updateTask,
    deleteTask,
  });
}

let vaultStore = createVaultStore();

export function useVaultStore() {
  return vaultStore;
}

export function resetVaultStore() {
  vaultStore = createVaultStore();
}
