import type { PDFDocumentProxy } from "pdfjs-dist";
export type Result = { page: number; index: number };
export async function find(
  doc: PDFDocumentProxy,
  q: string,
  signal: AbortSignal,
) {
  let text = false;
  const hits: Result[] = [];
  for (let page = 1; page <= doc.numPages && !signal.aborted; page++) {
    const content = await (await doc.getPage(page)).getTextContent();
    let index = 0;
    for (const item of content.items) {
      if (!("str" in item)) continue;
      if (item.str.trim()) text = true;
      const count = item.str.toLowerCase().split(q).length - 1;
      for (let j = 0; j < count; j++) hits.push({ page, index: index++ });
    }
  }
  return { hits, text };
}
export async function outline(doc: PDFDocumentProxy) {
  const list: { title: string; page: number }[] = [];
  type Entry = {
    title: string;
    dest: string | unknown[] | null;
    items: Entry[];
  };
  async function visit(entries: Entry[]) {
    for (const e of entries) {
      try {
        const dest =
          typeof e.dest === "string"
            ? await doc.getDestination(e.dest)
            : e.dest;
        if (dest) {
          const n =
            typeof dest[0] === "number"
              ? dest[0]
              : await doc.getPageIndex(
                  dest[0] as Parameters<typeof doc.getPageIndex>[0],
                );
          if (n >= 0 && n < doc.numPages)
            list.push({ title: e.title, page: n + 1 });
        }
      } catch {
        /* Ignore invalid internal destinations. */
      }
      if (e.items) await visit(e.items);
    }
  }
  await visit((await doc.getOutline()) ?? []);
  return list;
}
