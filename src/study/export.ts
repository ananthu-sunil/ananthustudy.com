import { paint } from "./paint";
import type { Mark } from "./model";
export async function annotated(
  bytes: Uint8Array,
  marks: Mark[],
  progress: (s: string) => void,
) {
  const { PDFDocument } = await import("@cantoo/pdf-lib");
  const pdf = await PDFDocument.load(bytes.slice(), { updateMetadata: false });
  for (const number of new Set(marks.map((m) => m.page))) {
    progress("Adding marks to page " + number);
    const page = pdf.getPage(number - 1);
    const crop = page.getCropBox(),
      media = page.getMediaBox();
    const x = Math.max(crop.x, media.x),
      y = Math.max(crop.y, media.y);
    const width = Math.min(crop.x + crop.width, media.x + media.width) - x,
      height = Math.min(crop.y + crop.height, media.y + media.height) - y;
    if (width <= 0 || height <= 0) throw Error();
    const canvas = document.createElement("canvas"),
      s = Math.min(
        3,
        3200 / Math.max(width, height),
        Math.sqrt(4500000 / (width * height)),
      );
    canvas.width = Math.ceil(width * s);
    canvas.height = Math.ceil(height * s);
    paint(
      canvas.getContext("2d")!,
      marks.filter((m) => m.page === number),
      canvas.width,
      canvas.height,
    );
    const png = await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob((b) => (b ? resolve(b) : reject(Error()))),
    );
    canvas.width = 0;
    page.drawImage(await pdf.embedPng(await png.arrayBuffer()), {
      x,
      y,
      width,
      height,
    });
  }
  progress("Preparing copy…");
  return new Uint8Array(await pdf.save());
}
