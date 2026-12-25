export const categories = {
  Important: "#f6bb16",
  Difficult: "#dc2626",
  Completed: "#15803d",
  "Revise again": "#2563eb",
  Doubt: "#8738cb",
};
export type Category = keyof typeof categories;
export const kinds = [
  "Pen",
  "Highlighter",
  "Highlight text",
  "Underline",
  "Strike",
  "Rectangle",
  "Ellipse",
  "Text",
  "Note",
  "Revision",
] as const;
export type Kind = (typeof kinds)[number];
export type Tool = Kind | "Read" | "Pan" | "Select" | "Erase";
export type Point = [number, number, number?];
export type Mark = {
  id: string;
  document: string;
  page: number;
  kind: Kind;
  points: Point[];
  color: string;
  width: number;
  category: Category;
  label: string;
  note: string;
  created: number;
  modified: number;
  angle: number;
};
export type Session = {
  schema: 1;
  key: string;
  marks: Mark[];
  bookmarks: number[];
  page: number;
  offset: number;
  zoom: number;
  fit: "Width" | "Page" | "Custom";
  turn: number;
  single: boolean;
  dark: boolean;
};
export function fresh(key: string): Session {
  return {
    schema: 1,
    key,
    marks: [],
    bookmarks: [],
    page: 1,
    offset: 0,
    zoom: 1,
    fit: "Width",
    turn: 0,
    single: false,
    dark: false,
  };
}
export const clamp = (x: number, min: number, max: number) =>
  Math.min(max, Math.max(min, x));
export function project([x, y]: Point, turn: number): Point {
  switch (turn) {
    case 90:
      return [1 - y, x];
    case 180:
      return [1 - x, 1 - y];
    case 270:
      return [y, 1 - x];
    default:
      return [x, y];
  }
}
export function local(
  x: number,
  y: number,
  box: { left: number; top: number; width: number; height: number },
  angle: number,
): Point {
  return project(
    [
      clamp((x - box.left) / box.width, 0, 1),
      clamp((y - box.top) / box.height, 0, 1),
    ],
    (360 - angle) % 360,
  );
}
export function replace(marks: Mark[], id: string, mark?: Mark) {
  return mark
    ? marks.some((m) => m.id === id)
      ? marks.map((m) => (m.id === id ? mark : m))
      : [...marks, mark]
    : marks.filter((m) => m.id !== id);
}
export type History = { past: Mark[][]; marks: Mark[]; future: Mark[][] };
export function history(h: History, action: Mark[] | "undo" | "redo"): History {
  if (action === "undo")
    return h.past.length
      ? {
          marks: h.past.at(-1)!,
          past: h.past.slice(0, -1),
          future: [h.marks, ...h.future],
        }
      : h;
  if (action === "redo")
    return h.future.length
      ? {
          past: [...h.past, h.marks],
          marks: h.future[0],
          future: h.future.slice(1),
        }
      : h;
  return { past: [...h.past.slice(-39), h.marks], marks: action, future: [] };
}
export function revisions(marks: Mark[], category?: string) {
  return marks
    .filter(
      (m) => m.kind === "Revision" && (!category || m.category === category),
    )
    .sort((a, b) => a.page - b.page || a.created - b.created);
}
// Additional limits apply to external input, not existing local sessions.
export function importBackup(
  text: string,
  key: string,
  count: number,
): Session {
  if (text.length > 16000000) throw Error("Backup too large");
  const v = JSON.parse(text) as Session;
  const fail = () => {
    throw Error("Unsupported backup complexity");
  };
  const fields = new Set(Object.keys(fresh(key)));
  if (
    !v ||
    Object.keys(v).some((k) => !fields.has(k)) ||
    !Array.isArray(v.bookmarks) ||
    v.bookmarks.length > Math.min(count, 10000) ||
    new Set(v.bookmarks).size !== v.bookmarks.length ||
    !Array.isArray(v.marks) ||
    v.marks.length > 10000
  )
    fail();
  const allowed = new Set([
    "id",
    "document",
    "page",
    "kind",
    "points",
    "color",
    "width",
    "category",
    "label",
    "note",
    "created",
    "modified",
    "angle",
  ]);
  let points = 0,
    chars = 0;
  for (const m of v.marks) {
    if (
      !m ||
      Object.keys(m).some((k) => !allowed.has(k)) ||
      !Array.isArray(m.points) ||
      typeof m.label !== "string" ||
      typeof m.note !== "string"
    )
      fail();
    points += m.points.length;
    chars += m.label.length + m.note.length;
    if (points > 250000 || chars > 1000000) fail();
  }
  return validate(v, key, count);
}
export function validate(value: unknown, key: string, count: number): Session {
  const v = value as Session;
  const page = (n: number) => Number.isInteger(n) && n > 0 && n <= count;
  const bounded = (n: number, min = 0, max = 1) =>
    Number.isFinite(n) && n >= min && n <= max;
  const ids = new Set<string>();
  const bad = () => {
    throw Error("Invalid backup or different document version");
  };
  if (
    !v ||
    v.schema !== 1 ||
    v.key !== key ||
    !page(v.page) ||
    !bounded(v.offset) ||
    !bounded(v.zoom, 0.05, 6) ||
    !["Width", "Page", "Custom"].includes(v.fit) ||
    ![0, 90, 180, 270].includes(v.turn) ||
    typeof v.dark !== "boolean" ||
    typeof v.single !== "boolean" ||
    !Array.isArray(v.bookmarks) ||
    !v.bookmarks.every(page) ||
    !Array.isArray(v.marks) ||
    v.marks.length > 20000
  )
    bad();
  for (const m of v.marks) {
    if (
      !m ||
      m.document !== key ||
      !page(m.page) ||
      typeof m.id !== "string" ||
      !/^[-\w]{1,80}$/.test(m.id) ||
      ids.has(m.id) ||
      !kinds.includes(m.kind) ||
      !Object.hasOwn(categories, m.category) ||
      typeof m.category !== "string" ||
      typeof m.color !== "string" ||
      !/^#[\da-f]{6}$/i.test(m.color) ||
      !bounded(m.width, 1, 16) ||
      typeof m.note !== "string" ||
      m.note.length > 4000 ||
      typeof m.label !== "string" ||
      m.label.length > 120 ||
      !Number.isFinite(m.created) ||
      !Number.isFinite(m.modified) ||
      ![0, 90, 180, 270].includes(m.angle) ||
      !Array.isArray(m.points) ||
      !m.points.length ||
      m.points.length > 50000 ||
      !m.points.every(
        (p) =>
          Array.isArray(p) &&
          [2, 3].includes(p.length) &&
          p.every((n) => bounded(n as number)),
      )
    )
      bad();
    ids.add(m.id);
  }
  return v;
}
