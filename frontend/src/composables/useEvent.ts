import { onBeforeUnmount, onMounted } from "vue";

export function useEventListener<K extends keyof WindowEventMap>(
  target: Window,
  event: K,
  handler: (e: WindowEventMap[K]) => void
) {
  onMounted(() => target.addEventListener(event, handler));
  onBeforeUnmount(() => target.removeEventListener(event, handler));
}

export function onKeyStroke(key: string | string[], handler: (e: KeyboardEvent) => void) {
  const keys = Array.isArray(key) ? new Set(key) : null;
  useEventListener(window, "keydown", (e) => {
    if (keys ? keys.has(e.key) : e.key === key) {
      handler(e);
    }
  });
}
