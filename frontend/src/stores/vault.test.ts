import { beforeEach, describe, expect, it, vi } from "vitest";
import { resetVaultStore, useVaultStore } from "./vault";

function mockFetch(responses: Array<{ status?: number; json: unknown }>) {
  const queue = [...responses];
  return vi.fn(async () => {
    const next = queue.shift() ?? { status: 200, json: {} };
    return {
      ok: (next.status ?? 200) < 400,
      status: next.status ?? 200,
      json: async () => next.json,
    } as Response;
  });
}

describe("useVaultStore", () => {
  beforeEach(() => {
    resetVaultStore();
  });

  it("loads projects, selects project, and manages tasks & buckets", async () => {
    const proj = {
      id: "work",
      title: "Work",
      buckets: ["todo", "doing", "done"],
    };
    const task1 = {
      id: "t1",
      project_id: "work",
      title: "Task 1",
      status: "todo",
      position: 1000,
      tags: [],
      due_date: null,
      planned_date: null,
      priority: "none",
      color: null,
      body: "",
    };
    globalThis.fetch = mockFetch([
      { json: [proj] },
      { json: [task1] },
      { json: { ...task1, id: "t2", title: "Task 2", position: 2000 } },
      { json: { ...task1, status: "doing" } },
      { json: {} },
      { json: {} },
      { json: {} },
      { json: {} },
      { json: [task1] },
    ]);

    const store = useVaultStore();
    await store.loadProjects();
    expect(store.activeProjectId).toBe("work");
    expect(store.tasks).toHaveLength(1);

    await store.createTask("work", { title: "Task 2" });
    expect(store.tasks).toHaveLength(2);

    await store.updateTask("work", "t1", { status: "doing" });
    expect(store.tasks.find((t) => t.id === "t1")?.status).toBe("doing");

    await store.renameProject("work", "Work 2");
    expect(store.projects[0].title).toBe("Work 2");

    await store.addBucket("work", "review");
    expect(store.projects[0].buckets).toContain("review");

    await store.renameBucket("work", "doing", "in-progress");
    expect(store.projects[0].buckets).toContain("in-progress");

    await store.removeBucket("work", "review");
    expect(store.projects[0].buckets).not.toContain("review");

    await store.deleteTask("work", "t2");
    expect(store.tasks).toHaveLength(1);

    await store.toggleHiddenColumn("done");
    expect(store.showDone).toBe(true);
  });

  it("creates projects and reorders projects and buckets", async () => {
    const p1 = { id: "work", title: "Work", buckets: ["todo", "doing", "done"] };
    const p2 = { id: "home", title: "Home", buckets: ["todo", "done"] };
    globalThis.fetch = mockFetch([
      { json: [p1] },
      { json: [] },
      { json: p2 },
      { json: [] },
      { json: {} },
      { json: {} },
    ]);

    const store = useVaultStore();
    await store.loadProjects();
    await store.createProject("Home");
    expect(store.projects.map((p) => p.id)).toEqual(["work", "home"]);
    expect(store.activeProjectId).toBe("home");

    await store.reorderProjects(["home", "work"]);
    expect(store.projects.map((p) => p.id)).toEqual(["home", "work"]);

    await store.reorderBuckets("work", ["done", "doing", "todo"]);
    expect(store.projects.find((p) => p.id === "work")?.buckets).toEqual([
      "done",
      "doing",
      "todo",
    ]);
  });
});
