import type {
  ChildInput,
  DuplicateCheckInput,
  HouseholdInput,
  HouseholdMember,
  HouseholdOption,
  OrphanCreateInput,
  OrphanFileInput,
} from "~/types/orphans";
import { newId } from "~/utils/newId";

/**
 * The create flow's draft (`/orphans/new`): 1) the household — an existing one or a new one; 2) the child — a member
 * of that household or a new child; 3) the file itself. It lives in the page's memory only.
 *
 * `clientUuid` is the save's key (`client_uuid`): made with the draft, kept across re-sends of the same form (a lost
 * answer, a retry, the re-send after "open a new file anyway"), so the server makes one file however often it arrives.
 * A new form (the next visit to `/orphans/new`) makes a new draft and so a new key.
 */
export interface NewOrphanDraft {
  householdMode: "existing" | "new";
  household: HouseholdOption | null;
  newHousehold: Required<Pick<HouseholdInput, "head_name" | "phone" | "community" | "country" | "city">>;
  childMode: "existing" | "new";
  member: HouseholdMember | null;
  child: Required<Pick<ChildInput, "first_name" | "last_name">> & { gender: ChildInput["gender"]; date_of_birth: string };
  birthEstimated: boolean;
  duplicatesConfirmed: boolean;
  file: OrphanFileInput;
  clientUuid: string;
}

export function emptyDraft(canSearchHouseholds: boolean): NewOrphanDraft {
  return {
    householdMode: canSearchHouseholds ? "existing" : "new",
    household: null,
    newHousehold: { head_name: "", phone: "", community: "", country: "", city: "" },
    childMode: "new",
    member: null,
    child: { first_name: "", last_name: "", gender: "", date_of_birth: "" },
    birthEstimated: false,
    duplicatesConfirmed: false,
    file: {
      father_status: "unknown", mother_status: "unknown", father_verification: "unverified", mother_verification: "unverified",
      attends_school: null, responsible_worker_id: null,
    },
    clientUuid: newId(),
  };
}

export function householdReady(draft: NewOrphanDraft): boolean {
  return draft.householdMode === "existing" ? !!draft.household : draft.newHousehold.head_name.trim().length > 0;
}

export function childReady(draft: NewOrphanDraft): boolean {
  return draft.childMode === "existing" ? !!draft.member : draft.child.first_name.trim().length > 0;
}

/** What `/duplicate-check` is asked before the file step (and after a 409 `possible_duplicate`). Without a household it
 * still answers: the same person's entry of the last 15 minutes comes back as `recent_entry`. */
export function duplicateQuery(draft: NewOrphanDraft): DuplicateCheckInput {
  const query: DuplicateCheckInput = { first_name: "", last_name: "" };
  if (draft.householdMode === "existing" && draft.household) query.household_id = draft.household.id;
  if (draft.childMode === "existing" && draft.member) {
    query.beneficiary_id = draft.member.id;
    query.first_name = draft.member.first_name;
    query.last_name = draft.member.last_name;
    query.date_of_birth = draft.member.date_of_birth;
  } else {
    query.first_name = draft.child.first_name.trim();
    query.last_name = draft.child.last_name.trim();
    query.date_of_birth = draft.child.date_of_birth || null;
  }
  return query;
}

const trimmed = (record: Record<string, string>) =>
  Object.fromEntries(Object.entries(record).map(([key, value]) => [key, value.trim()]).filter(([, value]) => value !== ""));

/** The `POST …/orphans` body: blanks left out, so the server's defaults apply. */
export function createPayload(draft: NewOrphanDraft): OrphanCreateInput {
  const body: OrphanCreateInput = {};
  for (const [key, value] of Object.entries(draft.file)) {
    if (value !== "" && value !== null && value !== undefined) (body as Record<string, unknown>)[key] = value;
  }
  if (draft.householdMode === "existing" && draft.household) body.household_id = draft.household.id;
  else body.household = trimmed(draft.newHousehold) as unknown as HouseholdInput;
  if (draft.childMode === "existing" && draft.member) body.beneficiary_id = draft.member.id;
  else {
    body.child = {
      first_name: draft.child.first_name.trim(),
      last_name: draft.child.last_name.trim(),
      gender: draft.child.gender || "",
      date_of_birth: draft.child.date_of_birth || null,
    };
  }
  body.birth_date_estimated = draft.birthEstimated;
  if (draft.duplicatesConfirmed) body.duplicates_confirmed = true;
  body.client_uuid = draft.clientUuid;
  return body;
}
