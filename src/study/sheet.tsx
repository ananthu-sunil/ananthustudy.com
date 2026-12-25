import { useEffect, useRef, useState, type PointerEvent } from "react";
import type { PDFPageProxy } from "pdfjs-dist";
import { hit, paint } from "./paint";
import { local, type Mark, type Tool, type Point, type Kind } from "./model";

export type Interaction = {
  tool: Tool;
  marks: Mark[];
  selected?: string;
  color: string;
  width: number;
  select: (m: Mark, erase: boolean) => void;
  add: (items: Mark[]) => void;
  create: (kind: Kind, page: number, angle: number, points: Point[]) => Mark;
  query: string;
  result: number;
};
export function Sheet({
  page,
  scale,
  angle,
  ink,
}: {
  page: PDFPageProxy;
  scale: number;
  angle: number;
  ink?: Interaction;
}) {
  const paper = useRef<HTMLDivElement>(null),
    text = useRef<HTMLDivElement>(null),
    overlay = useRef<HTMLCanvasElement>(null);
  const draft = useRef<Mark | null>(null);
  const [visible, show] = useState(false);
  const [error, fail] = useState(false);
  const viewport = page.getViewport({ scale, rotation: angle });
  const { width: w, height: h } = viewport;
  const [cw, ch] = angle % 180 ? [h, w] : [w, h];
  const thumb = !ink;
  const ratio = Math.min(
    thumb ? 1 : devicePixelRatio,
    2,
    Math.sqrt((thumb ? 40000 : 2800000) / (w * h)),
    4096 / Math.max(w, h),
  );
  const tool = ink?.tool;
  const query = ink?.query,
    result = ink?.result;
  useEffect(() => {
    const root = paper.current!;
    const observer = new IntersectionObserver(
      ([entry]) => show(entry.isIntersecting),
      { rootMargin: thumb ? "80px" : "240px" },
    );
    observer.observe(root);
    return () => observer.disconnect();
  }, [thumb]);
  useEffect(() => {
    if (!visible) return;
    const root = paper.current!,
      layer = text.current!;
    const view = page.getViewport({ scale, rotation: angle });
    const canvas = document.createElement("canvas");
    canvas.width = Math.ceil(view.width * ratio);
    canvas.height = Math.ceil(view.height * ratio);
    root.prepend(canvas);
    let active = true;
    const task = page.render({
      canvas,
      viewport: view,
      transform: [ratio, 0, 0, ratio, 0, 0],
      annotationMode: 0,
    });
    let tl: import("pdfjs-dist").TextLayer | undefined;
    async function run() {
      await task.promise;
      if (thumb || !active) return;
      const { TextLayer } = await import("pdfjs-dist/legacy/build/pdf.mjs");
      if (!active) return;
      layer.style.setProperty(
        "--total-scale-factor",
        String(view.scale * page.userUnit),
      );
      tl = new TextLayer({
        container: layer,
        viewport: view,
        textContentSource: page.streamTextContent(),
      });
      await tl.render();
      if (active) layer.dispatchEvent(new Event("rendered"));
    }
    run().catch(() => {
      if (active) fail(true);
    });
    return () => {
      active = false;
      task.cancel();
      tl?.cancel();
      layer.replaceChildren();
      canvas.remove();
      canvas.width = 0;
      page.cleanup();
    };
  }, [page, scale, angle, visible, ratio, thumb]);
  useEffect(() => {
    const layer = text.current!;
    function mark() {
      let index = 0;
      for (const el of layer.querySelectorAll("span")) {
        el.classList.remove("found", "currentHit");
        if (!query) continue;
        const count =
          (el.textContent ?? "").toLowerCase().split(query).length - 1;
        if (count) {
          el.classList.add("found");
          if (result !== undefined && result >= index && result < index + count)
            el.classList.add("currentHit");
          index += count;
        }
      }
    }
    mark();
    layer.addEventListener("rendered", mark);
    return () => layer.removeEventListener("rendered", mark);
  }, [query, result]);
  useEffect(() => {
    const canvas = overlay.current;
    if (!canvas || !ink || !visible || draft.current) return;
    const ctx = canvas.getContext("2d")!;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    paint(ctx, ink.marks, canvas.width, canvas.height, ink.selected);
  }, [visible, ink, cw, ch, ratio]);
  function point(e: PointerEvent<HTMLCanvasElement>) {
    const p = local(
      e.clientX,
      e.clientY,
      paper.current!.getBoundingClientRect(),
      angle,
    );
    if (e.pointerType === "pen" && e.pressure) p.push(e.pressure);
    return p;
  }
  function start(e: PointerEvent<HTMLCanvasElement>) {
    if (
      !ink ||
      !tool ||
      tool === "Read" ||
      tool === "Pan" ||
      !e.isPrimary ||
      e.button !== 0
    )
      return;
    const p = point(e);
    if (tool === "Select" || tool === "Erase") {
      const m = ink.marks
        .slice()
        .reverse()
        .find((m) => hit(m, p, cw, ch));
      if (m) ink.select(m, tool === "Erase");
      return;
    }
    e.currentTarget.setPointerCapture(e.pointerId);
    draft.current = ink.create(tool, page.pageNumber, angle, [p]);
  }
  function move(e: PointerEvent<HTMLCanvasElement>) {
    const m = draft.current;
    if (!ink || !m || !e.isPrimary) return;
    const c = e.currentTarget,
      ctx = c.getContext("2d")!,
      p = point(e);
    if (m.kind === "Pen" || m.kind === "Highlighter") {
      if (m.points.length < 50000) m.points.push(p);
    } else m.points[1] = p;
    ctx.clearRect(0, 0, c.width, c.height);
    paint(ctx, [...ink.marks, m], c.width, c.height);
  }
  const read = tool === "Read" || tool === "Pan";
  return (
    <div
      ref={paper}
      role={thumb ? undefined : "group"}
      className={"sheet" + (thumb ? " mini" : "")}
      style={{ width: w, height: h }}
      data-page={page.pageNumber}
      data-angle={angle}
      aria-label={thumb ? undefined : "Page " + page.pageNumber}
    >
      <div className="textLayer" ref={text} />
      {visible && ink && (
        <canvas
          className="ink"
          ref={overlay}
          width={Math.ceil(cw * ratio)}
          height={Math.ceil(ch * ratio)}
          style={{
            width: cw,
            height: ch,
            transform: "translate(-50%,-50%) rotate(" + angle + "deg)",
            pointerEvents: read ? "none" : "auto",
          }}
          onPointerDown={start}
          onPointerMove={move}
          onPointerCancel={(e) => {
            if (e.isPrimary) {
              draft.current = null;
              const c = e.currentTarget;
              const ctx = c.getContext("2d")!;
              ctx.clearRect(0, 0, c.width, c.height);
              paint(ctx, ink.marks, c.width, c.height);
            }
          }}
          onPointerUp={(e) => {
            if (e.isPrimary && draft.current) {
              const m = draft.current;
              draft.current = null;
              ink.add([m]);
            }
          }}
        />
      )}
      {error && (
        <p role="alert">Page could not render. Try the original PDF.</p>
      )}
    </div>
  );
}
