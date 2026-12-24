import { Comment, Fragment, Text, type VNode } from "vue";

/** The slot's actions as a flat list: `v-for`/`<template>` groups opened, `v-if` gaps and whitespace dropped. */
export function flattenActions(nodes: VNode[]): VNode[] {
  return nodes.flatMap((node) => {
    if (node.type === Comment) return [];
    if (node.type === Text) return String(node.children ?? "").trim() ? [node] : [];
    if (node.type === Fragment) return Array.isArray(node.children) ? flattenActions(node.children as VNode[]) : [];
    return [node];
  });
}

/**
 * Which actions stay in the bar on phones and which go into the "⋯" sheet.
 * `primary` lists action keys (the vnode `key`) in order of preference; without
 * it the first actions stay. Both lists keep the original order.
 */
export function splitActions(nodes: VNode[], primary?: string | string[], keep = 1): { visible: VNode[]; more: VNode[] } {
  const preferred = primary === undefined ? null : Array.isArray(primary) ? primary : [primary];
  const chosen = preferred
    ? preferred.map((key) => nodes.find((node) => node.key === key)).filter((node): node is VNode => !!node).slice(0, keep)
    : nodes.slice(0, keep);
  return { visible: nodes.filter((node) => chosen.includes(node)), more: nodes.filter((node) => !chosen.includes(node)) };
}
