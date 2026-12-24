import type { Component } from "vue";
import { File as FileIcon, FileSpreadsheet, FileText, Image as ImageIcon } from "lucide-vue-next";
import type { CharityFile } from "~/types";
import { daysBetween, todayIso } from "~/utils/date";

// Shared by the files table row and the phone card so both read a file the same way.

export function fileMimeIcon(mime: string): Component {
  if (mime.startsWith("image/")) return ImageIcon;
  if (mime.includes("spreadsheet") || mime.includes("excel") || mime.includes("csv")) return FileSpreadsheet;
  if (mime.includes("document") || mime.includes("pdf") || mime.includes("word") || mime.startsWith("text/")) return FileText;
  return FileIcon;
}

/** Days until the file expires (negative = expired), or null without an expiry date. */
export function fileExpiryDays(file: CharityFile): number | null {
  return file.expires_at ? daysBetween(todayIso(), file.expires_at) : null;
}

/** The expiry ladder as a status family (past = problem, within a month = waiting). */
export function fileExpiryFamily(days: number | null): "problem" | "waiting" | "draft" {
  const left = days ?? Number.POSITIVE_INFINITY;
  if (left < 0) return "problem";
  if (left <= 30) return "waiting";
  return "draft";
}
