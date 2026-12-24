import type { TaskPriority } from "~/types";
import { addDaysIso, parseIsoDate, startOfWeekIso } from "~/utils/date";
import { fold } from "~/utils/fold";

/**
 * One typed line such as "tomorrow @Sam #winter call the clinic !" becomes a task. Understood words are taken out of the
 * title and shown as chips while typing; anything not understood stays in the title, so nothing typed is lost. A clock
 * ("15:00") stays in the title too: a task has a due day, not a time.
 *
 * - day: today / tomorrow / a weekday (the next one after today) / next week (its Monday) / "19.12", "19/12" (this year,
 *   or next year once the day has passed); the Turkish words for these too
 * - `@name`: the first person whose name has a word starting with it (accents and case ignored)
 * - `#board`: the first board whose name contains it
 * - `!`, "urgent" or "acil": high; `!!`: urgent
 */
export interface SentencePerson { id: string; name: string }
export interface SentenceBoard { id: string; name: string }
export interface TaskSentence {
  title: string;
  dueDate: string | null;
  priority: TaskPriority | null;
  person: SentencePerson | null;
  board: SentenceBoard | null;
}

const WEEKDAYS: Record<string, number> = {
  pazartesi: 1, sali: 2, carsamba: 3, persembe: 4, cuma: 5, cumartesi: 6, pazar: 0,
  monday: 1, tuesday: 2, wednesday: 3, thursday: 4, friday: 5, saturday: 6, sunday: 0,
};
const PHRASES: Record<string, (today: string) => string> = {
  "obur gun": (today) => addDaysIso(today, 2),
  "gelecek hafta": (today) => addDaysIso(startOfWeekIso(parseIsoDate(today)), 7),
  "next week": (today) => addDaysIso(startOfWeekIso(parseIsoDate(today)), 7),
};
const WORDS: Record<string, (today: string) => string> = {
  bugun: (today) => today,
  today: (today) => today,
  yarin: (today) => addDaysIso(today, 1),
  tomorrow: (today) => addDaysIso(today, 1),
  haftaya: PHRASES["gelecek hafta"]!,
};

/** A word without the punctuation around it, folded ("Tomorrow," → "tomorrow"). */
function bare(word: string): string {
  return fold(word).replace(/^[^\p{L}\p{N}@#!]+|[^\p{L}\p{N}!]+$/gu, "");
}

function weekday(target: number, today: string): string {
  const from = parseIsoDate(today).getDay();
  return addDaysIso(today, ((target - from + 7) % 7) || 7);
}

function dayMonth(word: string, today: string): string | null {
  const m = /^(\d{1,2})[./](\d{1,2})$/.exec(word);
  if (!m) return null;
  const day = Number(m[1]);
  const month = Number(m[2]);
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  let year = Number(today.slice(0, 4));
  const iso = (y: number) => `${y}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
  const check = parseIsoDate(iso(year));
  if (check.getMonth() + 1 !== month) return null; // 31.02
  if (iso(year) < today) year += 1;
  return iso(year);
}

export function parseTaskSentence(text: string, today: string, people: SentencePerson[] = [], boards: SentenceBoard[] = []): TaskSentence {
  const words = (text ?? "").split(/\s+/).filter(Boolean);
  const keep: string[] = [];
  const out: TaskSentence = { title: "", dueDate: null, priority: null, person: null, board: null };
  for (let i = 0; i < words.length; i++) {
    const word = words[i]!;
    const b = bare(word);
    const pair = i + 1 < words.length ? `${b} ${bare(words[i + 1]!)}` : "";
    if (!out.dueDate && pair && PHRASES[pair]) {
      out.dueDate = PHRASES[pair]!(today);
      i++;
      continue;
    }
    if (!out.dueDate && (WORDS[b] || b in WEEKDAYS || dayMonth(b, today))) {
      out.dueDate = WORDS[b] ? WORDS[b]!(today) : b in WEEKDAYS ? weekday(WEEKDAYS[b]!, today) : dayMonth(b, today);
      continue;
    }
    if (!out.priority && (b === "!" || b === "!!" || b === "acil" || b === "urgent")) {
      out.priority = b === "!!" ? "urgent" : "high";
      continue;
    }
    if (!out.person && b.startsWith("@") && b.length > 1) {
      const q = b.slice(1);
      const hit = people.find((p) => fold(p.name).split(/\s+/).some((part) => part.startsWith(q)));
      if (hit) {
        out.person = hit;
        continue;
      }
    }
    if (!out.board && b.startsWith("#") && b.length > 1) {
      const q = b.slice(1);
      const hit = boards.find((board) => fold(board.name).includes(q));
      if (hit) {
        out.board = hit;
        continue;
      }
    }
    keep.push(word);
  }
  const title = keep.join(" ").trim();
  out.title = title ? title.charAt(0).toLocaleUpperCase() + title.slice(1) : "";
  return out;
}
