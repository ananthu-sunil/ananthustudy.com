"use client";
import { useEffect, useState } from "react";
import { BookOpen } from "lucide-react";
import type { PDFDocumentProxy } from "pdfjs-dist";
import { source, back, type Source } from "./source";
import "./study.css";
import Workspace from "./workspace";
export type Loaded = {
  doc: PDFDocumentProxy;
  info: Source;
  bytes: Uint8Array<ArrayBuffer>;
  key: string;
  from: string | null;
  initial: string | null;
};
export default function Reader() {
  const [loaded, set] = useState<Loaded>();
  const [message, show] = useState("Opening document…");
  const [url, returnTo] = useState("/question-papers");
  useEffect(() => {
    const params = new URLSearchParams(location.search),
      from = params.get("from"),
      id = params.get("id") ?? "";
    const abort = new AbortController();
    let destroy: (() => void) | undefined;
    async function open() {
      returnTo(back(from));
      let info = source(id);
      if (
        process.env.STUDY_FIXTURES_ENABLED === "1" &&
        /^test-(text|scan|large|rotated|broken|missing)$/.test(id)
      )
        info = {
          id,
          path: "/papers/" + id + ".pdf",
          title: "Geometry · Study lab",
          details: "Synthetic test document · " + id.slice(5),
        };
      if (!info) {
        show("Document unavailable");
        return;
      }
      const response = await fetch(info.path, {
        redirect: "error",
        signal: abort.signal,
        credentials: "omit",
      });
      if (!response.ok) throw Error();
      const bytes = new Uint8Array(await response.arrayBuffer());
      if (abort.signal.aborted) return;
      const hash = Array.from(
        new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
        (n) => n.toString(16).padStart(2, "0"),
      ).join("");
      if (abort.signal.aborted) return;
      const pdf = await import("pdfjs-dist/legacy/build/pdf.mjs");
      if (abort.signal.aborted) return;
      const base = location.origin + "/pdfjs/" + pdf.version + "/";
      pdf.GlobalWorkerOptions.workerSrc = base + "pdf.worker.min.mjs";
      const task = pdf.getDocument({
        data: bytes.slice(),
        cMapUrl: base + "cmaps/",
        standardFontDataUrl: base + "standard_fonts/",
        wasmUrl: base + "wasm/",
        enableXfa: false,
        maxImageSize: 32000000,
      });
      destroy = () => {
        destroy = undefined;
        void task.destroy().catch(() => {});
      };
      const doc = await task.promise;
      if (!abort.signal.aborted)
        set({
          doc,
          info,
          bytes,
          key: id + ":" + hash,
          from,
          initial: params.get("page"),
        });
    }
    open().catch(() => {
      destroy?.();
      if (!abort.signal.aborted)
        show(
          "This PDF could not be opened. It may be missing, damaged or password protected.",
        );
    });
    return () => {
      abort.abort();
      destroy?.();
    };
  }, []);
  return loaded ? (
    <Workspace loaded={loaded} />
  ) : (
    <div className="study splash">
      <BookOpen size={44} />
      <b>Ananthu Study</b>
      <h1 role="status">{message}</h1>
      <a className="status" href={url}>
        Return to catalogue
      </a>
    </div>
  );
}
