import { setSharedDevice } from "~/utils/deviceStorage";

interface DeviceAnswer {
  device: { shared: boolean };
}

/**
 * "Shared device": the person says they collect on a device others use too. The answer lives on the server, so it
 * holds on every device they sign in on, and while it is on the offline queues keep nothing on the device
 * (utils/deviceStorage.ts). It is asked through a module the person collects with.
 */
export function useSharedDevice() {
  const api = useApi();
  const charity = useCharity();
  const { access, canOpen } = usePageAccess();

  const route = computed(() => {
    if (canOpen("/assessments")) return { read: "assessments/device", write: "assessments/device" };
    if (access.hasModule("surveys") && access.hasPermission("surveys.collect")) return { read: "surveys/mine", write: "surveys/device" };
    return null;
  });
  const available = computed(() => !!charity.current.value && !!route.value);
  const url = (path: string) => `/charities/${charity.current.value?.id}/${path}`;

  async function read(): Promise<boolean> {
    const { device } = await api.get<DeviceAnswer>(url(route.value!.read));
    setSharedDevice(device.shared);
    return device.shared;
  }

  async function write(shared: boolean): Promise<void> {
    await api.put(url(route.value!.write), { shared });
    setSharedDevice(shared);
  }

  return { available, read, write };
}
