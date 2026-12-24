import { defineComponent, h } from "vue";
import type { Invitation, Membership, Permission, Role } from "~/types";

import UiBadge from "~/components/ui/Badge.vue";
import UiIconButton from "~/components/ui/IconButton.vue";
import UiDropdown from "~/components/ui/Dropdown.vue";
import UiDropdownItem from "~/components/ui/DropdownItem.vue";
import UiSelect from "~/components/ui/Select.vue";
import EmptyState from "~/components/EmptyState.vue";

// Shared stubs and fixtures for members / roles / settings / dashboard tests.

/** Modal stub that also renders the footer slot (where the submit buttons live). */
const Modal = defineComponent({
  props: ["open", "title", "description"],
  emits: ["close"],
  render() {
    if (!this.open) return null;
    return h("div", { class: "UiModal", "data-title": this.title }, [this.$slots.default?.(), h("footer", this.$slots.footer?.())]);
  },
});

const Passthrough = defineComponent({
  props: ["title", "description"],
  render() { return h("div", [this.title ? h("h1", this.title) : null, this.$slots.default?.(), this.$slots.actions?.()]); },
});

const ErrorState = defineComponent({
  props: ["title", "compact", "retrying"],
  emits: ["retry"],
  render() {
    return h("div", { "data-testid": "error-state" }, [this.title, h("button", { "data-testid": "error-retry", onClick: () => this.$emit("retry") })]);
  },
});

/** Native submit buttons need a real <form>; the stub UiButton forwards `form`. */
const Button = defineComponent({
  props: ["disabled", "loading", "type", "variant", "size", "form"],
  emits: ["click"],
  render() {
    return h(
      "button",
      { disabled: this.disabled || this.loading, type: this.type ?? "button", form: this.form, onClick: () => this.$emit("click") },
      this.$slots.default?.(),
    );
  },
});

export const adminStubs = {
  UiButton: Button,
  UiModal: Modal,
  PageHeader: Passthrough,
  UiErrorState: ErrorState,
  UiSkeletonList: true,
  UiSkeleton: true,
};

export const adminComponents = { UiBadge, UiIconButton, UiDropdown, UiDropdownItem, UiSelect, EmptyState };

export function makeRole(overrides: Partial<Role> = {}): Role {
  return {
    id: "r-member", name: "Member", description: "Basic member access", is_system: true, is_default: true,
    hierarchy_level: 10, permissions: ["tasks.view"], member_count: 1, ...overrides,
  };
}

export const ROLES: Role[] = [
  makeRole({ id: "r-owner", name: "Owner", description: "Full access to all charity features", is_default: false, hierarchy_level: 100 }),
  makeRole({ id: "r-admin", name: "Admin", description: "Administrative access", is_default: false, hierarchy_level: 80 }),
  makeRole({ id: "r-manager", name: "Manager", description: "Day-to-day operational management", is_default: false, hierarchy_level: 60 }),
  makeRole(),
];

export function makeMember(overrides: Partial<Membership> = {}): Membership {
  return {
    id: "m-1", user_id: "u-1", user_email: "ayse@example.org", user_name: "Ayşe Örnek", charity_id: "c-1",
    status: "active", is_owner: false, joined_at: "2026-01-10T09:00:00Z",
    roles: ["Member"], role_ids: ["r-member"], teams: [], ...overrides,
  };
}

export function makeInvitation(overrides: Partial<Invitation> = {}): Invitation {
  return {
    id: "inv-1", email: "new@example.org", status: "pending", role_id: "r-member", role_name: "Member",
    invited_by_name: "Owner", created_at: "2026-10-08T09:00:00Z", expires_at: "2026-10-15T09:00:00Z", ...overrides,
  };
}

export function makePermission(codename: string): Permission {
  return { id: codename, codename, name: codename, category_name: codename.split(".")[0]! };
}
