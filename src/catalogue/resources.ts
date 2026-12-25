import type {
  Board,
  Grade,
  Stream,
  Subject,
  exams,
  media,
  types,
} from "./taxonomy.ts";
export interface Resource {
  id: string;
  slug: string;
  title: string;
  board: Board;
  class: Grade;
  streams: Stream[];
  subject: Subject;
  exam: keyof typeof exams;
  year: number;
  session: string;
  medium: keyof typeof media;
  type: keyof typeof types;
  status: "available" | "pending" | "unavailable";
  documentRef?: string;
  answerKeyId?: string;
  solutionId?: string;
  source: string;
  licence: string;
  added: string;
  updated: string;
}
export const resources: readonly Resource[] = [];
export function resolveDocument(id: string, records = resources) {
  const item = records.find((r) => r.id === id);
  return item?.status === "available" ? item.documentRef : undefined;
}
