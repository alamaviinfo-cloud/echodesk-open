/**
 * The page transition `<NuxtPage>` wraps every page in (nuxt.config `app.pageTransition`): the new page fades in, the
 * old one is hidden at once (`.page-leave-active` in assets/css/tailwind.css).
 *
 * No `mode: "out-in"`: with it, the new page waits for the old page's leave to finish, and a page whose root renders
 * several nodes (a fragment: a root `<template v-if>` with two children, a `<slot>` or `<ClientOnly>` root) never
 * reports that its leave finished. The next page then never appeared and the content area stayed blank until a
 * reload (tests/utils/pageTransition.test.ts).
 */
export const PAGE_TRANSITION = { name: "page" } as const;
