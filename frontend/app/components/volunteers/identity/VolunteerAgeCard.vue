<script setup lang="ts">
import { ref } from "vue";
import { BadgeCheck, CalendarCheck, TriangleAlert } from "lucide-vue-next";
import type { VolunteerIdentity } from "~/composables/useVolunteerIdentity";
import type { AgeStatus } from "~/types/volunteerIdentity";

/**
 * Age as staff verified it: only a date checked against an ID makes someone an
 * adult; any later change of the date clears the check. The date itself shows only to the people allowed to
 * see it; verifying and clearing need `volunteers.verify_dob`.
 */
const props = defineProps<{ identity: VolunteerIdentity; canEndRecord?: boolean }>();
/** The page's status change, offered for a verified date under 18. */
const emit = defineEmits<{ "end-record": [] }>();

const { t } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const verifying = ref(false);
const clearing = ref(false);

const STATUS_VARIANT: Record<AgeStatus, "success" | "warning" | "default"> = { adult: "success", minor: "warning", unverified: "default" };

async function clear() {
  const ok = await dialog.confirm({
    message: t("volunteers.identity.age.clearConfirm"),
    confirmText: t("volunteers.identity.age.clear"),
    danger: true,
  });
  if (!ok) return;
  clearing.value = true;
  try {
    await props.identity.clearVerification();
    toast.success(t("volunteers.identity.age.cleared"));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    clearing.value = false;
  }
}
</script>

<template>
  <UiCard v-if="identity.age.value" class="p-5" data-testid="volunteer-age">
    <div class="flex flex-wrap items-start gap-3">
      <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-primary-50 text-primary-700" aria-hidden="true">
        <CalendarCheck class="size-5" />
      </span>
      <div class="min-w-0 flex-1 basis-56">
        <h2 class="font-semibold text-foreground">{{ t("volunteers.identity.age.title") }}</h2>
        <p class="mt-0.5 text-sm text-slate-600">{{ t("volunteers.identity.age.intro") }}</p>
      </div>
      <div v-if="identity.canVerify.value" class="flex flex-wrap gap-2 max-sm:w-full">
        <UiButton size="sm" variant="outline" data-testid="age-verify" @click="verifying = true">
          <BadgeCheck class="size-4" aria-hidden="true" />
          {{ identity.age.value.dob_verified_at ? t("volunteers.identity.age.reverify") : t("volunteers.identity.age.verify") }}
        </UiButton>
        <UiButton
          v-if="identity.age.value.dob_verified_at"
          size="sm"
          variant="ghost"
          :loading="clearing"
          data-testid="age-clear"
          @click="clear"
        >{{ t("volunteers.identity.age.clear") }}</UiButton>
      </div>
    </div>

    <div
      v-if="identity.age.value.age_status === 'minor'"
      class="mt-4 flex flex-wrap items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900"
      data-testid="age-under-minimum"
    >
      <TriangleAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <p class="min-w-0 flex-1 basis-56">{{ t("volunteers.identity.age.underMinimum") }}</p>
      <UiButton v-if="canEndRecord" size="sm" variant="outline" data-testid="age-end-record" @click="emit('end-record')">
        {{ t("volunteers.identity.age.endRecord") }}
      </UiButton>
    </div>

    <dl class="mt-4 grid gap-3 text-sm sm:grid-cols-2">
      <div>
        <dt class="text-slate-500">{{ t("volunteers.identity.age.status") }}</dt>
        <dd class="mt-1">
          <UiBadge :variant="STATUS_VARIANT[identity.age.value.age_status]" data-testid="age-status">
            {{ t(`volunteers.identity.age.statuses.${identity.age.value.age_status}`) }}
          </UiBadge>
        </dd>
      </div>
      <div v-if="identity.canSeeDob.value">
        <dt class="text-slate-500">{{ t("volunteers.identity.age.dateOfBirth") }}</dt>
        <dd class="mt-1 text-foreground" data-testid="age-dob">
          {{ identity.age.value.date_of_birth ? fmt.date(identity.age.value.date_of_birth) : t("volunteers.identity.age.noDate") }}
        </dd>
      </div>
      <div>
        <dt class="text-slate-500">{{ t("volunteers.identity.age.verification") }}</dt>
        <dd class="mt-1 text-foreground" data-testid="age-verified-by">
          <template v-if="identity.age.value.dob_verified_at">
            {{ t("volunteers.identity.age.verifiedBy", {
              name: identity.age.value.dob_verified_by_name || t("volunteers.identity.age.someone"),
              date: fmt.dateTime(identity.age.value.dob_verified_at),
            }) }}
          </template>
          <template v-else>{{ t("volunteers.identity.age.notVerified") }}</template>
        </dd>
      </div>
    </dl>

    <VolunteerDobVerifyModal
      v-if="identity.canVerify.value"
      :open="verifying"
      :identity="identity"
      @close="verifying = false"
    />
  </UiCard>
</template>
