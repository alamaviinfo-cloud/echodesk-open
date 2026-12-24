import { describe, expect, it, vi } from "vitest";
import { nextTick, ref } from "vue";
import { useSentForm } from "~/composables/useSentForm";

describe("the end screen of a phone form", () => {
  it("says the form waits until its queue has sent it", () => {
    const entries = ref([{ client_uuid: "a", status: "queued" }, { client_uuid: "b", status: "queued" }]);
    const { waiting, follow } = useSentForm(vi.fn());
    expect(waiting.value).toBe(false);
    follow({ entries }, "a");
    expect(waiting.value).toBe(true);
    entries.value = [{ client_uuid: "b", status: "queued" }];
    expect(waiting.value).toBe(false);
  });

  it("reports a form the server refuses later", async () => {
    const refused = vi.fn();
    const entries = ref([{ client_uuid: "a", status: "queued" }]);
    useSentForm(refused).follow({ entries }, "a");
    await nextTick();
    entries.value = [{ client_uuid: "a", status: "failed" }];
    await nextTick();
    expect(refused).toHaveBeenCalledOnce();
  });
});
