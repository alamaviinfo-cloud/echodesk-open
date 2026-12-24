import { describe, it, expect } from "vitest";
import {
  groupPermissions, permissionLabels, roleDisplayDescription, roleDisplayName, summarizePermissions,
} from "~/utils/permissions";
import { makePermission } from "./adminFixtures";

const catalog = ["tasks.view", "tasks.edit", "tasks.board.view", "members.view", "members.invite"].map(makePermission);
const KNOWN = new Set(["permissions.modules.tasks", "permissions.actions.view", "permissions.actions.board_view"]);
const labels = permissionLabels((k) => `T(${k})`, (k) => KNOWN.has(k));

describe("permissions utils", () => {
  it("groups by module with common actions as columns and the rest listed", () => {
    const [tasks, members] = groupPermissions(catalog);
    expect(tasks!.key).toBe("tasks");
    expect(Object.keys(tasks!.common)).toEqual(["view", "edit"]);
    expect(tasks!.others.map((p) => p.codename)).toEqual(["tasks.board.view"]);
    expect(members!.codenames).toEqual(["members.view", "members.invite"]);
  });

  it("translates labels and falls back to the codename part", () => {
    expect(labels.module("tasks")).toBe("T(permissions.modules.tasks)");
    expect(labels.module("members")).toBe("members");
    expect(labels.action("board.view")).toBe("T(permissions.actions.board_view)");
    expect(labels.action("invite")).toBe("invite");
  });

  it("summarises a role per module, flagging full access", () => {
    const summary = summarizePermissions(["tasks.view", "members.view", "members.invite"], groupPermissions(catalog), labels);
    expect(summary).toEqual([
      { key: "tasks", label: "T(permissions.modules.tasks)", full: false, actions: ["T(permissions.actions.view)"] },
      { key: "members", label: "members", full: true, actions: ["T(permissions.actions.view)", "invite"] },
    ]);
  });

  it("translates system role names and untouched system descriptions only", () => {
    const t = (k: string) => `T(${k})`;
    expect(roleDisplayName("Owner", t)).toBe("T(roles.systemNames.Owner)");
    expect(roleDisplayName("Saha Ekibi", t)).toBe("Saha Ekibi");
    expect(roleDisplayDescription({ name: "Admin", description: "Administrative access", is_system: true }, t)).toBe("T(roles.systemDescriptions.Admin)");
    expect(roleDisplayDescription({ name: "Admin", description: "Bizim yöneticiler", is_system: true }, t)).toBe("Bizim yöneticiler");
  });

  it("marks an organization's own role that reads like a system role, in the language on screen", async () => {
    const tr = (await import("../../i18n/locales/tr.json")).default as Record<string, any>;
    const fromTr = (key: string) => key.split(".").reduce<any>((o, k) => o?.[k], tr) ?? key;
    const staff = fromTr("roles.systemNames.Staff");
    expect(roleDisplayName("Staff", fromTr, true)).toBe(staff);
    expect(roleDisplayName("Staff", fromTr, false)).toBe(`Staff (${fromTr("roles.customMark")})`);
    expect(roleDisplayName(staff, fromTr, false)).toBe(`${staff} (${fromTr("roles.customMark")})`);
    expect(roleDisplayName("Field team", fromTr, false)).toBe("Field team");
  });
});
