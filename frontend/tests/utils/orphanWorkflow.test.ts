import { describe, expect, it } from "vitest";
import type { OrphanDecision } from "~/types/orphanWorkflow";
import type { OrphanStatus } from "~/types/orphans";
import { decisionButtons, fileHeaderActions, noteError, reasonError, scoreAnswerKey, scoreValueText, workflowActions } from "~/utils/orphanWorkflow";

// Invented decisions only.
function decision(overrides: Partial<OrphanDecision> = {}): OrphanDecision {
  return {
    id: "d-1", orphan_id: "o-1", file_number: "YT-000007", kind: "accept_or_reject", from_status: "awaiting_decision", to_status: "",
    reason: "", note: "", warnings: [], outcome: "pending", prepared_by: { id: "u-1", name: "Ayla Deneme" },
    prepared_at: "2026-11-30T09:00:00Z", decided_by: null, decided_at: null, decision_note: "", decide_by: null, join_waiting_list: false,
    can: { decide: true, cancel: false }, ...overrides,
  };
}
const file = (status: OrphanStatus, can = { edit: true, decide: false }, pending: OrphanDecision | null = null) => ({ status, can, pending_decision: pending });

describe("workflow actions of a file", () => {
  it("follows the server's transition table", () => {
    expect(workflowActions(file("in_verification"))).toEqual(["submit"]);
    expect(workflowActions(file("active"))).toEqual(["suspend", "exit", "mother_remarried"]);
    expect(workflowActions(file("suspended"))).toEqual(["reinstate", "exit", "mother_remarried"]);
    expect(workflowActions(file("exited"))).toEqual(["readmit"]);
    expect(workflowActions(file("not_eligible"))).toEqual(["readmit"]);
    expect(workflowActions(file("candidate"))).toEqual([]);
  });

  it("prepares nothing while a decision is open (one per file); 'Mother remarried' stays", () => {
    expect(workflowActions(file("awaiting_decision", { edit: true, decide: true }, decision()))).toEqual(["mother_remarried"]);
    expect(workflowActions(file("active", { edit: true, decide: true }, decision({ kind: "suspend" })))).toEqual(["mother_remarried"]);
  });

  it("lets a decide holder prepare, and needs the edit right for 'Mother remarried'", () => {
    expect(workflowActions(file("active", { edit: false, decide: true }))).toEqual(["suspend", "exit"]);
    expect(workflowActions(file("active", { edit: false, decide: false }))).toEqual([]);
  });
});

describe("file header: one primary, the rest behind ⋯ (UX2-YETİM-AKIŞ)", () => {
  it("makes the next step the primary: a candidate's home visit, then 'Send for decision'", () => {
    expect(fileHeaderActions(file("candidate"))).toEqual({ primary: "visit", menu: [] });
    expect(fileHeaderActions(file("in_verification"))).toEqual({ primary: "submit", menu: [] });
  });

  it("never makes 'Mother remarried' or a proposal the primary", () => {
    expect(fileHeaderActions(file("awaiting_decision", { edit: true, decide: true }, decision()))).toEqual({ primary: "visit", menu: ["mother_remarried"] });
    expect(fileHeaderActions(file("active"))).toEqual({ primary: "visit", menu: ["suspend", "exit", "mother_remarried"] });
  });

  it("offers no visit without the edit right, nor on a closed file", () => {
    expect(fileHeaderActions(file("active", { edit: false, decide: true }))).toEqual({ primary: null, menu: ["suspend", "exit"] });
    expect(fileHeaderActions(file("exited"))).toEqual({ primary: null, menu: ["readmit"] });
  });
});

describe("decision buttons (four eyes)", () => {
  it("are enabled for another decide holder", () => {
    expect(decisionButtons(decision(), { decide: true })).toEqual({ show: true, enabled: true, preparerBlocked: false, decline: false, cancel: false });
  });

  it("are shown disabled with the reason to the person who prepared it, who may take it back", () => {
    const buttons = decisionButtons(decision({ can: { decide: false, cancel: true } }), { decide: true });
    expect(buttons).toMatchObject({ show: true, enabled: false, preparerBlocked: true, cancel: true });
  });

  it("are hidden without orphans.decide, and gone once the decision is settled", () => {
    expect(decisionButtons(decision(), { decide: false }).show).toBe(false);
    expect(decisionButtons(decision({ outcome: "approved" }), { decide: true })).toMatchObject({ show: false, enabled: false, cancel: false });
  });

  it("offer 'approve' only for proposals: a submitted file is accepted, rejected or returned", () => {
    expect(decisionButtons(decision({ kind: "suspend", to_status: "suspended" }), { decide: true }).decline).toBe(true);
    expect(decisionButtons(decision(), { decide: true }).decline).toBe(false);
  });
});

describe("reason rules (mirror the server)", () => {
  it("needs a code towards not_eligible, suspended or exited, and words for 'other'", () => {
    expect(reasonError("suspended", { reason: "", note: "" })).toBe("reasonRequired");
    expect(reasonError("suspended", { reason: "other", note: "x" })).toBe("noteRequired");
    expect(reasonError("exited", { reason: "moved", note: "" })).toBe("");
    expect(reasonError("exited", { reason: "other", note: "Aile taşındı" })).toBe("reasonRequired");
  });

  it("takes no code but a note of at least three characters towards active or candidate", () => {
    expect(reasonError("active", { reason: "", note: "ok" })).toBe("noteRequired");
    expect(reasonError("candidate", { reason: "", note: "Yeniden başvurdu" })).toBe("");
    expect(noteError("  ab ")).toBe("noteRequired");
    expect(noteError("abc")).toBe("");
  });
});

describe("score explanation words", () => {
  it("shares one wording for the functioning questions and joins lists", () => {
    expect(scoreAnswerKey({ field: "wg_seeing" })).toBe("wg");
    expect(scoreAnswerKey({ field: "housing_type" })).toBe("housing_type");
    expect(scoreValueText(["damp", "crowded"], (code) => code.toUpperCase())).toBe("DAMP, CROWDED");
    expect(scoreValueText(true, String)).toBe("");
    expect(scoreValueText(null, String)).toBe("");
  });
});
