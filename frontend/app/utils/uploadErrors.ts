/**
 * What went wrong with an upload, from the server's refusal (the backend's shared pipeline, `apps.uploads.pipeline`):
 * the bytes decide the type (sniffing), then the size, and a virus scan that fails closed.
 * Routes keep their own historic codes for size/type/empty (`error.files.too_large`, `error.volunteer.invalid_file_type`…),
 * so those are recognised by their endings. The message itself always comes from `api.resolveError`.
 */
export type UploadIssueKind =
  | "infected"
  | "unscannable"
  | "unreadable"
  | "type"
  | "size"
  | "empty"
  | "network"
  | "other";

export const UPLOAD_ERROR_CODES = {
  infected: "error.uploads.infected",
  scanUnavailable: "error.uploads.scan_unavailable",
  imageUnreadable: "error.uploads.image_unreadable",
  typeNotAllowed: "error.uploads.file_type_not_allowed",
  tooLarge: "error.uploads.file_too_large",
  empty: "error.uploads.empty_file",
} as const;

const EXACT: Record<string, UploadIssueKind> = {
  [UPLOAD_ERROR_CODES.infected]: "infected",
  [UPLOAD_ERROR_CODES.scanUnavailable]: "unscannable",
  [UPLOAD_ERROR_CODES.imageUnreadable]: "unreadable",
  [UPLOAD_ERROR_CODES.typeNotAllowed]: "type",
  [UPLOAD_ERROR_CODES.tooLarge]: "size",
  [UPLOAD_ERROR_CODES.empty]: "empty",
};

const ENDINGS: [RegExp, UploadIssueKind][] = [
  [/\.(\w+_)?too_large$/, "size"],
  [/\.(file_type|invalid_type|invalid_image_type|invalid_file_type|unsupported_file|logo_invalid_type)$/, "type"],
  [/\.(empty_file|file_empty|attachment_empty)$/, "empty"],
];

/** Sending the same file again cannot help with these; it can after a scanner outage or a dropped connection. */
const FINAL: ReadonlySet<UploadIssueKind> = new Set(["infected", "unreadable", "type", "size", "empty"]);

interface RefusalLike {
  detail?: unknown;
  status?: number;
}

export function uploadErrorCode(err: unknown): string {
  const detail = (err as RefusalLike | null)?.detail;
  return typeof detail === "string" ? detail : "";
}

export function uploadIssueKind(err: unknown): UploadIssueKind {
  const code = uploadErrorCode(err);
  const exact = EXACT[code];
  if (exact) return exact;
  for (const [pattern, kind] of ENDINGS) if (pattern.test(code)) return kind;
  const status = (err as RefusalLike | null)?.status;
  if (code === "errors.network" || status === 0) return "network";
  return "other";
}

export function isRetryableUpload(err: unknown): boolean {
  return !FINAL.has(uploadIssueKind(err));
}
