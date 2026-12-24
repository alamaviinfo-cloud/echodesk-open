import { activeMenuItem, visibleMenu } from "~/utils/menu";

/** The signed-in person's menu and its entry for the current page: one source for the phone menu and the rail. */
export function useMenu() {
  const route = useRoute();
  const { access } = usePageAccess();
  const menu = computed(() => visibleMenu(access));
  const active = computed(() => activeMenuItem(menu.value, route.path));
  return { menu, active };
}
