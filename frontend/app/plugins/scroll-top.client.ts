/**
 * The app shell scrolls `<main id="main-content">`, not the window, so the router's own scroll handling never moves
 * it: a new page would open at the old page's scroll offset. A move to another page starts at
 * the top once the new page is rendered (`page:finish`, so the old page never jumps first); a change of the query
 * only (`?tab=`, `?item=`, filters) keeps the place, and a `#hash` target is left to the page.
 */
export default defineNuxtPlugin({
  name: "scroll-top",
  setup(nuxtApp) {
    const router = useRouter();
    let toTop = false;
    router.afterEach((to, from, failure) => {
      // A query-only change right after (a page tidying its URL while it opens) keeps the move's reset.
      if (!failure && to.path !== from.path) toTop = !to.hash;
    });
    nuxtApp.hook("page:finish", () => {
      if (!toTop) return;
      toTop = false;
      document.getElementById("main-content")?.scrollTo?.({ top: 0 });
    });
  },
});
