<script setup lang="ts">
import { Search } from "lucide-vue-next";
import type { Permission } from "~/types";
import UiDesktopOnly from "~/components/ui/DesktopOnly.vue";
import { COMMON_ACTIONS, actionOf, groupPermissions, permissionLabels, type PermissionModule } from "~/utils/permissions";

// Permissions as a module × action grid: common actions get columns, the rest
// are listed per module. The search box narrows the modules shown.
// `canGrant` (new role editor only): a permission it refuses cannot be switched on here, only off — a UI guard,
// not security (utils/roleGrantGuard.ts).
const props = defineProps<{ modelValue: string[]; permissions: Permission[]; canGrant?: (codename: string) => boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: string[]] }>();

const { t, te } = useI18n();
const labels = permissionLabels((k) => t(k), (k) => te(k));
const modules = computed(() => groupPermissions(props.permissions));
const selected = computed(() => new Set(props.modelValue));
const known = computed(() => new Set(props.permissions.map((p) => p.codename)));
const selectedCount = computed(() => props.modelValue.filter((c) => known.value.has(c)).length);
const query = ref("");

const normalize = (text: string) => text.toLocaleLowerCase();
const visible = computed(() => {
  const q = normalize(query.value.trim());
  if (!q) return modules.value;
  return modules.value.filter(
    (m) =>
      normalize(labels.module(m.key)).includes(q) ||
      m.codenames.some((c) => c.includes(q) || normalize(labels.action(actionOf(c))).includes(q)),
  );
});

function emitSet(next: Set<string>) {
  emit("update:modelValue", [...next]);
}

const locked = (codename: string) => !!props.canGrant && !selected.value.has(codename) && !props.canGrant(codename);

function toggle(codename: string, on: boolean) {
  if (on && locked(codename)) return;
  const next = new Set(selected.value);
  if (on) next.add(codename);
  else next.delete(codename);
  emitSet(next);
}

function moduleState(m: PermissionModule): "all" | "some" | "none" {
  const held = m.codenames.filter((c) => selected.value.has(c)).length;
  return held === 0 ? "none" : held === m.codenames.length ? "all" : "some";
}

function toggleModule(m: PermissionModule) {
  const next = new Set(selected.value);
  const grant = m.codenames.some((c) => !selected.value.has(c) && !locked(c)); // a locked one never keeps it granting
  for (const c of m.codenames) {
    if (grant && !locked(c)) next.add(c);
    else if (grant) continue;
    else next.delete(c);
  }
  emitSet(next);
}

const checked = (e: Event) => (e.target as HTMLInputElement).checked;
</script>

<template>
  <div data-testid="permission-matrix">
    <div class="mb-3 flex flex-wrap items-center gap-3">
      <div class="relative min-w-[12rem] flex-1">
        <Search class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
        <input
          v-model="query"
          type="search"
          :aria-label="t('roles.searchPermissions')"
          :placeholder="t('roles.searchPermissions')"
          class="h-10 w-full rounded-lg border border-input bg-background pl-9 pr-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          data-testid="permission-search"
        />
      </div>
      <p class="text-sm text-slate-600" aria-live="polite" data-testid="permission-count">
        {{ t("roles.selectedCount", { n: selectedCount, total: permissions.length }) }}
      </p>
    </div>

    <EmptyState v-if="!visible.length" bare variant="filtered" :title="t('common.noMatches')" @clear="query = ''" />
    <UiDesktopOnly v-else test-id="permission-matrix-desktop">
      <div class="custom-scrollbar max-h-[55vh] overflow-auto rounded-xl border border-border">
        <table class="w-full min-w-[42rem] text-sm">
          <thead class="sticky top-0 z-10 bg-slate-50 text-xs font-medium text-slate-600">
            <tr>
              <th scope="col" class="px-3 py-2 text-left">{{ t("roles.module") }}</th>
              <th scope="col" class="px-2 py-2 text-center">{{ t("roles.allInModule") }}</th>
              <th v-for="a in COMMON_ACTIONS" :key="a" scope="col" class="px-2 py-2 text-center">{{ labels.action(a) }}</th>
              <th scope="col" class="px-3 py-2 text-left">{{ t("roles.otherActions") }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="m in visible" :key="m.key" class="border-t border-border align-top" :data-testid="`permission-module-${m.key}`">
              <th scope="row" class="px-3 py-2.5 text-left font-medium text-foreground">{{ labels.module(m.key) }}</th>
              <td class="px-2 py-2.5 text-center">
                <input
                  type="checkbox"
                  class="size-4 rounded border-input"
                  :checked="moduleState(m) === 'all'"
                  :indeterminate="moduleState(m) === 'some'"
                  :aria-label="t('roles.selectAllIn', { module: labels.module(m.key) })"
                  data-testid="permission-module-all"
                  @change="toggleModule(m)"
                />
              </td>
              <td v-for="a in COMMON_ACTIONS" :key="a" class="px-2 py-2.5 text-center">
                <input
                  v-if="m.common[a]"
                  type="checkbox"
                  class="size-4 rounded border-input"
                  :checked="selected.has(m.common[a]!.codename)"
                  :disabled="locked(m.common[a]!.codename)"
                  :aria-label="`${labels.module(m.key)}: ${labels.action(a)}`"
                  :title="m.common[a]!.codename"
                  :data-testid="`permission-${m.common[a]!.codename}`"
                  @change="toggle(m.common[a]!.codename, checked($event))"
                />
                <span v-else class="text-slate-300" aria-hidden="true">—</span>
              </td>
              <td class="px-3 py-2">
                <div class="flex flex-wrap gap-1.5">
                  <label
                    v-for="p in m.others"
                    :key="p.codename"
                    class="inline-flex cursor-pointer items-center gap-1.5 rounded-md border px-2 py-1 text-xs transition-colors duration-150"
                    :class="selected.has(p.codename) ? 'border-primary-300 bg-primary-50 text-primary-800' : 'border-border text-slate-700 hover:bg-muted'"
                    :title="p.codename"
                  >
                    <input
                      type="checkbox"
                      class="size-3.5 rounded border-input"
                      :checked="selected.has(p.codename)"
                      :disabled="locked(p.codename)"
                      :data-testid="`permission-${p.codename}`"
                      @change="toggle(p.codename, checked($event))"
                    />
                    {{ labels.action(actionOf(p.codename)) }}
                  </label>
                  <span v-if="!m.others.length" class="text-xs text-slate-400" aria-hidden="true">—</span>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </UiDesktopOnly>
  </div>
</template>
