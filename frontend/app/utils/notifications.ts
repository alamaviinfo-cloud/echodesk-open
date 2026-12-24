import { AlarmClock, Bell, CheckCheck, ClipboardList, FileClock, Inbox, MessageSquare, type LucideIcon } from "lucide-vue-next";
import type { AppNotification } from "~/types";
import { daysBetween, parseIsoDate, toIsoDate } from "~/utils/date";

/** How an in-app notification reads and where it leads: shared by the header bell and `/notifications`. */
type Translate = (key: string, named?: Record<string, unknown>, plural?: number) => string;

/** The types the server sends (backend `Notification.Type`). */
const ICONS: Record<string, LucideIcon> = {
  task_assigned: ClipboardList,
  task_commented: MessageSquare,
  task_completed: CheckCheck,
  task_due: AlarmClock,
  file_expiring: FileClock,
  volunteer_application: Inbox,
  beneficiary_application: Inbox,
};

/** Sent by the server itself, not by a person. */
const SYSTEM_TYPES = new Set(["task_due", "file_expiring"]);
/** Sent when someone outside the organization fills in a public form. */
const APPLICATION_TYPES = new Set(["volunteer_application", "beneficiary_application"]);

const str = (value: unknown) => (value == null ? "" : String(value));

export function notificationIcon(n: AppNotification): LucideIcon {
  return ICONS[n.type] ?? Bell;
}

/** Where a tap leads: the task on its board, the application, or the files. */
export function notificationTarget(n: AppNotification): string | null {
  if (n.board_id) return n.task_id ? `/tasks/board/${n.board_id}?task=${n.task_id}` : `/tasks/board/${n.board_id}`;
  if (APPLICATION_TYPES.has(n.type)) return n.payload.submission_id ? `/forms/applications/${str(n.payload.submission_id)}` : "/forms";
  return n.type === "file_expiring" ? "/files" : null;
}

export function notificationActor(n: AppNotification, t: Translate): string {
  if (APPLICATION_TYPES.has(n.type)) return t("notifications.publicForm");
  return n.actor_name || (SYSTEM_TYPES.has(n.type) ? t("notifications.system") : "—");
}

/** What happened, after the actor's name. */
export function notificationAction(n: AppNotification, t: Translate): string {
  return t(`notifications.type.${n.type}`);
}

function shortDate(iso: string, locale: string): string {
  if (!/^\d{4}-\d{2}-\d{2}/.test(iso)) return "";
  return new Intl.DateTimeFormat(locale, { day: "numeric", month: "short" }).format(parseIsoDate(iso.slice(0, 10)));
}

const join = (...parts: string[]) => parts.filter(Boolean).join(" · ");

/** Second line: the task title, or what the payload names for the other types. */
export function notificationSubject(n: AppNotification, t: Translate, locale: string): string {
  const p = n.payload;
  switch (n.type) {
    case "task_due":
      return `${n.task_title} · ${t(`notifications.taskDue.${str(p.state)}`, { days: p.days }, Number(p.days ?? 0))}`;
    case "volunteer_application":
    case "beneficiary_application":
      return join(str(p.name), str(p.form_title), str(p.reference_code), p.duplicate ? t("notifications.applicationMatched") : "");
    case "file_expiring":
      return join(str(p.file_name), t("notifications.expiresOn", { date: shortDate(str(p.expires_at), locale) }));
    default:
      return n.task_title || str(p.title);
  }
}

/** "just now", "5 min ago", "3 h ago", then the date. */
export function formatNotificationTime(value: string, t: Translate, locale: string, now: number = Date.now()): string {
  const minutes = Math.floor((now - new Date(value).getTime()) / 60_000);
  if (minutes < 1) return t("notifications.justNow");
  if (minutes < 60) return t("notifications.minutesAgo", { n: minutes });
  if (minutes < 24 * 60) return t("notifications.hoursAgo", { n: Math.floor(minutes / 60) });
  return new Intl.DateTimeFormat(locale, { day: "numeric", month: "short" }).format(new Date(value));
}

export interface NotificationDay {
  /** Local calendar day (YYYY-MM-DD). */
  day: string;
  items: AppNotification[];
}

/** Consecutive runs per local day, in the order the list arrives (newest first). */
export function groupNotificationsByDay(items: AppNotification[]): NotificationDay[] {
  const groups: NotificationDay[] = [];
  for (const n of items) {
    const day = toIsoDate(new Date(n.created_at));
    const last = groups[groups.length - 1];
    if (last?.day === day) last.items.push(n);
    else groups.push({ day, items: [n] });
  }
  return groups;
}

/** Today, yesterday, else the weekday and date. */
export function dayHeading(day: string, today: string, t: Translate, locale: string): string {
  const diff = daysBetween(day, today);
  if (diff === 0) return t("notifications.today");
  if (diff === 1) return t("notifications.yesterday");
  const date = parseIsoDate(day);
  const sameYear = day.slice(0, 4) === today.slice(0, 4);
  return new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long", ...(sameYear ? {} : { year: "numeric" }) }).format(date);
}
