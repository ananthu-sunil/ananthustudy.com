import {
  boards,
  defaultBoard,
  types,
  media,
  options,
  grades,
  streams,
  subjects,
  exams,
  aliases,
  type Board,
  type Grade,
  type Stream,
  type Subject,
} from "./taxonomy.ts";
import type { Resource } from "./resources.ts";
export type Filters = {
  board?: Board;
  class?: Grade;
  stream?: Stream;
  subject?: Subject;
  exam?: keyof typeof exams;
  year?: string;
  medium?: keyof typeof media;
  type?: keyof typeof types;
  q?: string;
};
export const normalize = (s: string) => s.trim().replace(/\s+/g, " ");
export function years(board: Board) {
  const last = new Date().getFullYear();
  return Array.from({ length: last - boards[board].firstYear + 1 }, (_, i) =>
    String(last - i),
  );
}
export function serialize(f: Filters) {
  const p = new URLSearchParams();
  for (const key of [
    "board",
    "class",
    "stream",
    "subject",
    "exam",
    "year",
    "medium",
    "type",
    "q",
  ] as const) {
    const v = f[key];
    if (v) p.set(key, v);
  }
  return p.toString();
}
export function parse(query: string) {
  const params = new URLSearchParams(query);
  let invalid = false;
  function pick<T extends string>(key: keyof Filters, choices: readonly T[]) {
    const raw = params.get(key);
    if (!raw) return;
    if (params.getAll(key).length === 1 && choices.includes(raw as T))
      return raw as T;
    invalid = true;
  }
  const board = pick("board", Object.keys(boards) as Board[]);
  const current = board ?? defaultBoard;
  const grade = pick("class", boards[current].classes);
  const stream = pick("stream", options(current, grade).streams);
  const available = options(current, grade, stream);
  const filters: Filters = {
    board,
    class: grade,
    stream,
    subject: pick("subject", available.subjects),
    exam: pick("exam", available.exams),
    year: pick("year", years(current)),
    medium: pick("medium", Object.keys(media) as (keyof typeof media)[]),
    type: pick("type", Object.keys(types) as (keyof typeof types)[]),
    q: normalize(params.get("q") ?? "").slice(0, 120) || undefined,
  };
  return { filters, invalid };
}
export function change(f: Filters, patch: Filters) {
  return parse(serialize({ ...f, ...patch })).filters;
}
function matches(
  query: string | undefined,
  fields: (string | number | undefined)[],
) {
  if (!query) return true;
  const words = normalize(fields.join(" "))
    .toLowerCase()
    .split(/[^\p{L}\p{N}]+/u);
  return normalize(query ?? "")
    .toLowerCase()
    .split(/[^\p{L}\p{N}]+/u)
    .every((token) => words.some((w) => w.startsWith(token)));
}
export function subjectMatches(id: Subject, q?: string, f: Filters = {}) {
  if (!q) return true;
  const board = f.board ?? defaultBoard;
  return (f.class ? [f.class] : boards[board].classes).some((c) => {
    const g = grades[c];
    const eligible = options(board, c, f.stream);
    if (!eligible.subjects.includes(id)) return false;
    const groups = eligible.streams.filter(
      (s) =>
        (!f.stream || s === f.stream) &&
        options(board, c, s).subjects.includes(id),
    );
    return matches(q, [
      subjects[id],
      aliases[id],
      g.name,
      "class",
      g.grade,
      ...groups.map((s) => streams[s]),
    ]);
  });
}
export function discover(records: readonly Resource[], f: Filters) {
  const seen = new Set<string>();
  return records
    .filter((r) => {
      if (seen.has(r.id) || r.board !== (f.board ?? defaultBoard)) return false;
      for (const k of ["class", "subject", "exam", "medium", "type"] as const)
        if (f[k] && r[k] !== f[k]) return false;
      if (f.year && String(r.year) !== f.year) return false;
      const group = r.streams.length
        ? r.streams
        : options(r.board, r.class).streams;
      if (f.stream && !group.includes(f.stream)) return false;
      const grade = grades[r.class];
      if (
        !matches(f.q, [
          r.title,
          subjects[r.subject],
          aliases[r.subject],
          grade.name,
          "class",
          grade.grade,
          ...group.map((s) => streams[s]),
          exams[r.exam],
          r.year,
          r.session,
          media[r.medium],
          types[r.type],
        ])
      )
        return false;
      seen.add(r.id);
      return true;
    })
    .sort((a, b) => b.year - a.year || a.id.localeCompare(b.id, "en"));
}
