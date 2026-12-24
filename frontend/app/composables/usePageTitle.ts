/**
 * Names the current page: shown in the header breadcrumb (for record pages,
 * e.g. a person's name) and used as the browser tab title.
 */
export function usePageTitle(title: string | Ref<string>) {
  const pageTitle = useState<string>("page:title", () => "");

  const titleRef = isRef(title) ? title : ref(title);

  let written = "";
  watch(titleRef, (val) => {
    pageTitle.value = val;
    written = val;
  }, { immediate: true });

  // On client navigation the next page may already have set its title when this one
  // unmounts: only clear what this page wrote.
  onUnmounted(() => {
    if (pageTitle.value === written) pageTitle.value = "";
  });

  return pageTitle;
}
