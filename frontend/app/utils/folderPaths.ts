import type { FileFolder } from "~/types";

/**
 * Depth-first flatten of a folder list that may be a nested tree, a flat
 * list, or a mix. Duplicate ids (e.g. a scope node passed alongside its
 * already-nested children) are kept once, first occurrence wins.
 */
export function flattenFolders(folders: FileFolder[]): FileFolder[] {
  const seen = new Set<string>();
  const flat: FileFolder[] = [];
  const walk = (nodes: FileFolder[]) => {
    for (const node of nodes) {
      if (!seen.has(node.id)) {
        seen.add(node.id);
        flat.push(node);
      }
      if (node.children?.length) walk(node.children);
    }
  };
  walk(folders);
  return flat;
}

/**
 * Builds hierarchical labels like "Projeler / Su Kuyusu / 📸 Medya" for every
 * folder in the list. Works for nested trees (children arrays) and flat lists
 * (paths resolved by walking parent_id). When a parent id is not present in
 * the list the path simply starts at the first known ancestor, falling back
 * to the bare folder name.
 */
export function buildFolderPathLabels(folders: FileFolder[]): Map<string, string> {
  const flat = flattenFolders(folders);
  const byId = new Map(flat.map((folder) => [folder.id, folder]));

  const labels = new Map<string, string>();
  for (const folder of flat) {
    const parts = [folder.name];
    // Guard against malformed parent chains (cycles) in server data.
    const visited = new Set<string>([folder.id]);
    let parentId = folder.parent_id;
    while (parentId && !visited.has(parentId)) {
      const parent = byId.get(parentId);
      if (!parent) break;
      visited.add(parent.id);
      parts.unshift(parent.name);
      parentId = parent.parent_id;
    }
    labels.set(folder.id, parts.join(" / "));
  }
  return labels;
}
