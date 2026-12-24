import { readdirSync, readFileSync } from "node:fs";
import { basename, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(fileURLToPath(import.meta.url), "../..");
const VUE = /\/node_modules\/(vue\/|@vue\/(shared|reactivity|runtime-core|runtime-dom)\/)/;
const LUCIDE = /\/lucide-vue-next\/dist\/esm\/(?!icons\/)(?!lucide-vue-next)/;
const ICON = /\/lucide-vue-next\/dist\/esm\/icons\/[^/]+\.js$/;
const BARREL = "node_modules/lucide-vue-next/dist/esm/lucide-vue-next.js";

/** Icon files (`arrow-right`) that at least `min` files of the app import. */
export function commonIcons(min, rootDir = ROOT) {
  const fileOf = new Map();
  for (const [, names, file] of readFileSync(join(rootDir, BARREL), "utf8").matchAll(/export \{([^}]*)\} from '\.\/icons\/([^']+)\.js'/g)) {
    for (const [, name] of names.matchAll(/default as (\w+)/g)) fileOf.set(name, file);
  }
  const uses = new Map();
  for (const path of readdirSync(join(rootDir, "app"), { recursive: true })) {
    if (!/\.(vue|ts)$/.test(path)) continue;
    const files = new Set();
    for (const [, names] of readFileSync(join(rootDir, "app", path), "utf8").matchAll(/import\s*\{([^}]*)\}\s*from\s*["']lucide-vue-next["']/g)) {
      for (const name of names.split(",")) files.add(fileOf.get(name.trim().split(/\s+as\s+/)[0]));
    }
    for (const file of files) if (file) uses.set(file, (uses.get(file) ?? 0) + 1);
  }
  return new Set([...uses].filter(([, count]) => count >= min).map(([file]) => file));
}

let common;
/**
 * Rollup's `manualChunks`: the common icons go into one file. Left alone each becomes a file of its own of about 260
 * bytes (147 requests on the home page), and together those are twice the size of this one. Icons are made while their
 * file loads, so what makes them is in that file and Vue in one below it: with either in the app's main file, the two
 * files would wait for each other and the app would not start.
 */
export function iconChunk(id) {
  if (VUE.test(id)) return "vue";
  if (LUCIDE.test(id)) return "icons";
  if (!ICON.test(id)) return undefined;
  common ??= commonIcons(3);
  return common.has(basename(id, ".js")) ? "icons" : undefined;
}
