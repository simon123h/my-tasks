import { ref } from "vue";
import { useEventListener } from "./composables/useEvent";

const PROJECT_PATH_RE = /^\/projects\/([^/]+)\/?$/;

export function parseProjectId(pathname = window.location.pathname): string | undefined {
  const match = pathname.match(PROJECT_PATH_RE);
  return match ? decodeURIComponent(match[1]) : undefined;
}

function projectPath(projectId: string): string {
  return `/projects/${encodeURIComponent(projectId)}`;
}

export function useProjectRoute() {
  const projectId = ref<string | undefined>(parseProjectId());

  useEventListener(window, "popstate", () => {
    projectId.value = parseProjectId();
  });

  function push(id: string) {
    const path = projectPath(id);
    if (window.location.pathname !== path) {
      window.history.pushState(null, "", `${path}${window.location.search}`);
    }
    projectId.value = id;
  }

  function replace(id: string) {
    const path = projectPath(id);
    if (window.location.pathname !== path) {
      window.history.replaceState(null, "", `${path}${window.location.search}`);
    }
    projectId.value = id;
  }

  return { projectId, push, replace };
}
