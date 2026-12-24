import { onBeforeUnmount, onMounted, ref } from "vue";

/** `navigator.onLine`, kept up to date while the component lives (true where the browser cannot tell). */
export function useOnlineStatus() {
  const online = ref(typeof navigator === "undefined" || navigator.onLine !== false);
  const update = () => (online.value = navigator.onLine !== false);
  onMounted(() => {
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
  });
  onBeforeUnmount(() => {
    window.removeEventListener("online", update);
    window.removeEventListener("offline", update);
  });
  return online;
}
