import {
  resources,
  resolveDocument,
  type Resource,
} from "../catalogue/resources.ts";
import { grades, subjects, types } from "../catalogue/taxonomy.ts";
export type Source = {
  id: string;
  title: string;
  details: string;
  path: string;
};
export function source(
  id: string,
  records: readonly Resource[] = resources,
): Source | null {
  const path = resolveDocument(id, records);
  const item = records.find((r) => r.id === id);
  if (
    !item ||
    !path ||
    !/^\/papers\/(?:[a-zA-Z0-9_-]+\/)*[a-zA-Z0-9_-]+\.pdf$/.test(path)
  )
    return null;
  return {
    id,
    path,
    title: item.title,
    details: [
      grades[item.class].name,
      subjects[item.subject],
      item.year,
      types[item.type],
      ...(item.attribution ? [item.attribution] : []),
    ].join(" · "),
  };
}
export function related(id: string, records = resources) {
  const parent =
    records.find((r) => r.answerKeyId === id || r.solutionId === id) ??
    records.find((r) => r.id === id);
  if (!parent) return [];
  return [parent.id, parent.answerKeyId, parent.solutionId].flatMap((key) => {
    const doc = key && key !== id && source(key, records);
    return doc ? [doc] : [];
  });
}
export function back(query: string | null) {
  return (
    "/question-papers" +
    (query ? "?" + new URLSearchParams(query).toString() : "")
  );
}
export function pageNumber(value: string | null, total: number, fallback = 1) {
  const n = Number(value);
  return value && /^\d+$/.test(value) && n >= 1 && n <= total
    ? n
    : Math.min(total, Math.max(1, fallback));
}
