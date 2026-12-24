import { applyCamPalette } from "~/utils/camPalette";
import { applyThemeColor } from "~/utils/theme";

/**
 * The current organization's brand colour on `<html>` (`--theme-primary-*` and the colours derived from it,
 * `--cam-light-*`, `--cam-dark-*`); reset on a switch or sign-out.
 */
export default defineNuxtPlugin({
  name: "tenant-theme",
  setup() {
    const charity = useCharity();
    watch(
      () => charity.current.value?.primary_color || "",
      (color) => {
        applyThemeColor(document.documentElement, color);
        applyCamPalette(document.documentElement, color);
      },
      { immediate: true },
    );
  },
});
