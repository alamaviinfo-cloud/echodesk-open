import { applyCam } from "~/utils/cam";
import { EMBED_QUERY } from "~/utils/colorMode";

/**
 * Keeps `html.cam` on: the glass design is the only look, signed in or out. Only an embedded page (`?embed=1`) goes without it. The head script already set it before the
 * first paint; this covers a page whose markup or class was replaced after that.
 */
export default defineNuxtPlugin({
  name: "cam",
  setup() {
    applyCam(document, !EMBED_QUERY.test(window.location.search));
  },
});
