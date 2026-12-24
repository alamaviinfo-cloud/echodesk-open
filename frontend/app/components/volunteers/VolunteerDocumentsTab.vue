<script setup lang="ts">
import { computed } from "vue";
import PersonDocumentList, { type PersonDocumentItem } from "~/components/people/PersonDocumentList.vue";
import VolunteerDocumentUpload from "~/components/volunteers/VolunteerDocumentUpload.vue";
import type { Volunteer } from "~/types";

/**
 * A volunteer's "Documents" on the person's page: uploaded documents and certificates with a file, from the volunteer
 * record (no endpoint of its own). Links are per viewer and expire, so an older one reads the volunteer again.
 * Those who manage documents add one here (`VolunteerDocumentUpload`).
 */
const props = defineProps<{ charityId: string; volunteer: Volunteer }>();
const emit = defineEmits<{ updated: [volunteer: Volunteer] }>();

const { t } = useI18n();
const api = useApi();
const fmt = useFormat();
const charity = useCharity();
const canUpload = computed(() => charity.hasPermission("volunteers.manage_documents") || charity.hasPermission("volunteers.edit"));

async function fresh(): Promise<Volunteer> {
  const volunteer = await api.get<Volunteer>(`/charities/${props.charityId}/volunteers/${props.volunteer.id}`);
  emit("updated", volunteer);
  return volunteer;
}

const items = computed<PersonDocumentItem[]>(() => [
  ...props.volunteer.documents.map((d) => ({
    id: d.id,
    title: d.description || t(`volunteers.docCategory.${d.category}`),
    meta: [t(`volunteers.docCategory.${d.category}`), fmt.date(d.uploaded_at)].join(" · "),
    href: d.file_url,
    refresh: async () => (await fresh()).documents.find((x) => x.id === d.id)?.file_url || null,
  })),
  ...props.volunteer.certifications.filter((c) => c.document_url).map((c) => ({
    id: c.id,
    title: c.name,
    meta: [c.issuing_organization, c.expiry_date ? t("volunteers.validUntil", { date: fmt.date(c.expiry_date) }) : ""].filter(Boolean).join(" · "),
    href: c.document_url,
    refresh: async () => (await fresh()).certifications.find((x) => x.id === c.id)?.document_url || null,
  })),
]);
</script>

<template>
  <div class="space-y-v2-16">
    <VolunteerDocumentUpload v-if="canUpload" :charity-id="charityId" :volunteer-id="volunteer.id" @uploaded="emit('updated', $event)" />
    <PersonDocumentList :items="items" />
  </div>
</template>
