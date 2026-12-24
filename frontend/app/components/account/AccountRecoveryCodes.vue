<script setup lang="ts">
import { Copy, Download } from "lucide-vue-next";
import { useBrand } from "~/composables/useBrand";

/** The recovery codes, shown once: copy or save them as a text file. */
const props = defineProps<{ codes: string[] }>();

const { t } = useI18n();
const toast = useToast();
const { name: appName } = useBrand();
const text = computed(() => props.codes.join("\n"));

async function copy() {
  try {
    await navigator.clipboard.writeText(text.value);
    toast.success(t("account.twoFactor.codesCopied"));
  } catch {
    toast.error(t("errors.generic"));
  }
}

function save() {
  const blob = new Blob([`${appName.value} — ${t("account.twoFactor.recoveryCodes")}\n\n${text.value}\n`], { type: "text/plain" });
  const href = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = href;
  link.download = "recovery-codes.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}
</script>

<template>
  <div class="space-y-3" data-testid="recovery-codes">
    <p class="text-sm text-slate-700">{{ t("account.twoFactor.codesHint") }}</p>
    <ul class="grid grid-cols-2 gap-2 rounded-xl border border-border bg-muted/50 p-4 font-mono text-sm">
      <li v-for="code in codes" :key="code" class="tabular-nums">{{ code }}</li>
    </ul>
    <div class="flex flex-wrap gap-2">
      <UiButton variant="outline" size="sm" @click="copy"><Copy class="size-4" /> {{ t("account.twoFactor.copyCodes") }}</UiButton>
      <UiButton variant="outline" size="sm" @click="save"><Download class="size-4" /> {{ t("account.twoFactor.saveCodes") }}</UiButton>
    </div>
  </div>
</template>
