import { useConfirm } from "~/composables/useConfirm";

/**
 * A dialog belongs to the page it was asked on: once a navigation to another page lands, every
 * request still open is answered "no" (also one the old page asked while the move was loading), so a "Discard changes?" left open never stays over the next page or stacks under its own dialog. The new page's setup runs in
 * the render after `afterEach`, so its own requests come later and stay. A change of the query only (`?tab=`,
 * `?item=`) and a refused navigation keep every dialog: the page is still there.
 */
export default defineNuxtPlugin({
  name: "confirm-navigation",
  setup() {
    const router = useRouter();
    const { cancelUpTo, newestId } = useConfirm();
    router.afterEach((to, from, failure) => {
      if (failure || to.path === from.path) return;
      cancelUpTo(newestId());
    });
  },
});
