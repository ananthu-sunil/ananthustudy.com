import manifest from "../../public/papers/approved/manifest.json" with { type: "json" };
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
  status: "available" | "pending" | "unavailable" | "external";
  publisher?: string;
  attribution?: string;
  sourceUrl?: string;
  pageCount?: number;
  fileSize?: number;
  sha256?: string;
  paperId?: string;
  documentRef?: string;
  answerKeyId?: string;
  solutionId?: string;
  source: string;
  licence: string;
  added: string;
  updated: string;
}
export const resources: readonly Resource[] = manifest as Resource[];
export function resolveDocument(id: string, records = resources) {
  const item = records.find((r) => r.id === id);
  return item?.status === "available" ? item.documentRef : undefined;
}
