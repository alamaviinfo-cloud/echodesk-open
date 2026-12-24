import { canOpenPath, type PageAccess } from "~/utils/pageRegistry";

/**
 * Whether a page of this app would open for me, so links to it are shown only when they lead somewhere. It asks
 * exactly what the route guards ask (`canOpenRule` in utils/pageRegistry) with the same inputs; the owner's permission
 * list from the server is complete, so there is no owner shortcut here.
 */
export function usePageAccess() {
  const charity = useCharity();
  const modules = useModules();

  const access: PageAccess = { hasPermission: charity.hasPermission, hasModule: modules.hasModule };
  const canOpen = (to: string): boolean => canOpenPath(to, access);

  return { access, canOpen };
}
