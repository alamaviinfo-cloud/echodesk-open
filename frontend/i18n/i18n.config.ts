import { arabicPlural } from "./pluralRules";

// Arabic has six plural forms; see pluralRules.ts for how messages with fewer forms stay unchanged.
export default defineI18nConfig(() => ({
  fallbackLocale: "en",
  pluralRules: { ar: arabicPlural },
}));
