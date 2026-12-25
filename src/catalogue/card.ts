import { createElement as h, type ReactNode } from "react";
import { grades, subjects, exams, media, types } from "./taxonomy.ts";
import { resolveDocument, type Resource } from "./resources.ts";
export function ResourceCard({
  item,
  records,
  actions,
}: {
  item: Resource;
  records: readonly Resource[];
  actions?: (id: string) => ReactNode;
}) {
  const available = Boolean(resolveDocument(item.id, records));
  const key = item.answerKeyId && resolveDocument(item.answerKeyId, records);
  return h(
    "article",
    { className: "card" },
    h("span", { className: "label" }, types[item.type]),
    h("h3", null, item.title),
    h(
      "p",
      null,
      [
        grades[item.class].name,
        subjects[item.subject],
        exams[item.exam],
        item.session,
        item.year,
        media[item.medium],
      ].join(" · "),
    ),
    h(
      "p",
      null,
      available
        ? "Available"
        : item.status === "pending"
          ? "In preparation"
          : item.status === "external"
            ? "External resource"
            : "Document unavailable",
      key ? " · Answer key available" : "",
    ),
    item.attribution &&
      h(
        "p",
        null,
        item.attribution,
        item.pageCount
          ? " · " +
              item.pageCount +
              (item.pageCount === 1 ? " page · " : " pages · ") +
              Math.ceil((item.fileSize ?? 0) / 1024) +
              " KB"
          : "",
      ),
    item.sourceUrl?.startsWith("https://") &&
      h(
        "a",
        {
          href: item.sourceUrl,
          rel: "noopener noreferrer",
          className: "underline",
        },
        item.status === "external"
          ? "Source only · visit publisher"
          : "Publisher source",
      ),
    available ? actions?.(item.id) : null,
  );
}
