import { claimRecordLink, recordPanelParams } from "~/utils/recordPanel";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * `?charity=<id>` on any page (e-mails to people in several charities carry it)
 * switches the active charity before the page loads, then drops the parameter. Not a member
 * any more → stay in the current charity. Runs before the other global guards (file order),
 * so they check the right charity's permissions and modules. A record in the link (`&item=<id>` or another
 * panel parameter) belongs to the linked charity: it is claimed for it during the switch (`claimRecordLink`: a page
 * already showing that id keeps its address, so nothing else would reopen it), and dropped when the switch
 * fails, so the same id is never opened in the charity the person stayed in.
 */
export default defineNuxtRouteMiddleware(async (to) => {
  if (import.meta.server) return;
  const raw = to.query.charity;
  if (typeof raw !== "string" || !UUID.test(raw) || !useAuth().isAuthenticated.value) return;
  // The API issues lower-case ids; a link written in capitals is the same charity.
  const wanted = raw.toLowerCase();

  const charity = useCharity();
  const before = charity.current.value?.id;
  if (before !== wanted) {
    // Read by an open panel in the same tick as the switch (`setCurrent` → its sync watcher), then spent.
    claimRecordLink(wanted, to.path, to.query);
    try {
      await charity.load(wanted);
    } catch {
      /* no access to that charity: keep the current one */
    } finally {
      claimRecordLink(wanted, to.path, null);
    }
  }
  const switched = charity.current.value?.id === wanted;
  const { charity: _dropped, ...query } = to.query;
  if (!switched) for (const param of recordPanelParams()) delete query[param];
  return navigateTo({ path: to.path, query, hash: to.hash }, { replace: true });
});
