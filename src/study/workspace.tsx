import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  PanelLeft,
  Search,
  ZoomIn,
  ZoomOut,
  RotateCw,
  Maximize2,
  Minimize2,
  Bookmark,
  BookMarked,
  MoreHorizontal,
  Undo2,
  Redo2,
  Highlighter,
  PenLine,
  Hand,
  MousePointer2,
  Scan,
  Square,
  Circle,
  Type,
  StickyNote,
  Flag,
  Eraser,
  Underline,
  Strikethrough,
  Sun,
  Moon,
  X,
  Download,
  CheckCircle,
  Star,
  HelpCircle,
  RefreshCw,
  TriangleAlert,
  ChevronDown,
  Trash2,
} from "lucide-react";
import type { PDFPageProxy } from "pdfjs-dist";
import type { Loaded } from "./reader";
import { Sheet } from "./sheet";
import { useSession } from "./session";
import { load } from "./storage";
import { back, pageNumber, related } from "./source";
import { find, outline, type Result } from "./search";
import {
  categories,
  clamp,
  fresh,
  history,
  local,
  project,
  replace,
  revisions,
  importBackup,
  type Mark,
  type Kind,
  type Tool,
  type Session,
  type History,
  type Point,
  type Category,
} from "./model";
const icons = {
  Read: MousePointer2,
  Pan: Hand,
  Pen: PenLine,
  Highlighter,
  Revision: Flag,
  Select: Scan,
  Erase: Eraser,
  Rectangle: Square,
  Ellipse: Circle,
  Text: Type,
  Note: StickyNote,
  "Highlight text": Highlighter,
  Underline,
  Strike: Strikethrough,
};
const badges = {
  Important: Star,
  Difficult: TriangleAlert,
  Completed: CheckCircle,
  "Revise again": RefreshCw,
  Doubt: HelpCircle,
};
type Ready = { pages: PDFPageProxy[]; initial: Session; blocked: boolean };
function download(blob: Blob, name: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
export default function Workspace({ loaded }: { loaded: Loaded }) {
  const [ready, set] = useState<Ready>();
  const [error, fail] = useState(false);
  useEffect(() => {
    let active = true;
    async function init() {
      const { doc, key } = loaded;
      let initial = fresh(key),
        blocked = false;
      try {
        initial = await load(key, doc.numPages);
      } catch {
        blocked = true;
      }
      if (loaded.initial) {
        const sessionPage = String(initial.page);
        initial.page = pageNumber(loaded.initial, doc.numPages, initial.page);
        if (String(initial.page) !== sessionPage) initial.offset = 0;
      }
      const pages: PDFPageProxy[] = [];
      for (let i = 1; i <= doc.numPages && active; i += 12) {
        pages.push(
          ...(await Promise.all(
            Array.from({ length: Math.min(12, doc.numPages - i + 1) }, (_, j) =>
              doc.getPage(i + j),
            ),
          )),
        );
      }
      if (active) set({ pages, initial, blocked });
    }
    init().catch(() => {
      if (active) fail(true);
    });
    return () => {
      active = false;
    };
  }, [loaded]);
  return ready ? (
    <Desk loaded={loaded} {...ready} />
  ) : (
    <div className="study splash">
      <h1>{error ? "Unable to read the pages" : "Preparing pages…"}</h1>
      <a href={back(loaded.from)}>Return to catalogue</a>
    </div>
  );
}
function Desk({ loaded, pages, initial, blocked }: Ready & { loaded: Loaded }) {
  const { doc, bytes, info, key, from } = loaded;
  const { s, update, status, leave } = useSession(initial, blocked);
  const [h, commit] = useState<History>({
    past: [],
    marks: s.marks,
    future: [],
  });
  const [tool, choose] = useState<Tool>("Read"),
    [picked, ink] = useState<string>(),
    [width, stroke] = useState(3);
  const [panel, open] = useState(""),
    [focus, expand] = useState(false),
    [notice, tell] = useState("");
  const [filter, category] = useState("");
  const [editing, edit] = useState<Mark>();
  const [size, resize] = useState([0, 0]);
  const [toc, outlineSet] = useState<{ page: number; title: string }[]>([]);
  const [results, hits] = useState<Result[]>([]),
    [query, search] = useState(""),
    [index, current] = useState(0),
    [finding, report] = useState("");
  const area = useRef<HTMLDivElement>(null),
    dialog = useRef<HTMLDialogElement>(null),
    aside = useRef<HTMLDivElement>(null);
  const restore = useRef(true),
    jumping = useRef(false);
  const range = useRef<Range | null>(null);
  const color = picked ?? (tool === "Highlighter" ? "#ffca28" : "#373bce");
  const total = pages.length;
  const left = panel === "Pages";
  const matches = revisions(s.marks, filter);
  const selected = results[index];
  const angle = (page: PDFPageProxy) => (page.rotate + s.turn) % 360;
  function scale(page: PDFPageProxy) {
    const v = page.getViewport({ scale: 1, rotation: angle(page) });
    const width = Math.max(60, size[0] - 32) / v.width;
    return s.fit === "Custom"
      ? s.zoom
      : s.fit === "Width"
        ? Math.min(1.65, width)
        : Math.min(width, (size[1] - 28) / v.height);
  }
  function change(action: Mark[] | "undo" | "redo") {
    const next = history(h, action);
    commit(next);
    update({ marks: next.marks });
  }
  function create(
    kind: Kind,
    page: number,
    angle: number,
    points: Point[],
  ): Mark {
    return {
      id: crypto.randomUUID(),
      document: key,
      page,
      kind,
      points,
      color:
        picked ??
        (kind === "Highlighter" || kind === "Highlight text"
          ? "#ffca28"
          : color),
      width,
      category: "Important",
      label: "",
      note: "",
      created: Date.now(),
      modified: Date.now(),
      angle,
    };
  }
  function add(items: Mark[]) {
    const m = items[0];
    if (!m) return;
    if (["Revision", "Note", "Text"].includes(m.kind)) {
      edit(m);
      return;
    }
    change([...s.marks, ...items]);
  }
  function seek(page: number, offset = 0, push = true) {
    if (page < 1 || page > total || !Number.isInteger(page)) return;
    restore.current = true;
    jumping.current = true;
    update({ page, offset });
    const url = new URL(location.href);
    url.searchParams.set("page", String(page));
    if (push && url.href !== location.href) historyPush(url);
  }
  function historyPush(url: URL) {
    window.history.pushState(null, "", url);
  }
  function toMark(m: Mark) {
    const [x, y] = project(m.points[0], angle(pages[m.page - 1]));
    seek(m.page, Math.max(0, y - 0.16));
    if (window.innerWidth < 900) open("");
    requestAnimationFrame(() => {
      const el = area.current;
      if (el) el.scrollLeft = x * el.scrollWidth - el.clientWidth / 2;
    });
  }
  useEffect(() => {
    const el = area.current!;
    const observer = new ResizeObserver(() => {
      restore.current = true;
      resize([el.clientWidth, el.clientHeight]);
    });
    observer.observe(el);
    const pop = () =>
      seek(
        pageNumber(
          new URLSearchParams(location.search).get("page"),
          total,
          initial.page,
        ),
        0,
        false,
      );
    const selection = () => {
      const sel = getSelection();
      if (sel?.rangeCount && !sel.isCollapsed && el.contains(sel.anchorNode))
        range.current = sel.getRangeAt(0).cloneRange();
    };
    window.addEventListener("popstate", pop);
    document.addEventListener("selectionchange", selection);
    void outline(doc)
      .then(outlineSet)
      .catch(() => {});
    return () => {
      observer.disconnect();
      window.removeEventListener("popstate", pop);
      document.removeEventListener("selectionchange", selection);
    };
    // The loaded document and initial history entry are fixed for this mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useLayoutEffect(() => {
    if (!size[0]) return;
    const el = area.current!;
    const target = el.querySelector<HTMLElement>(
      '[data-page="' + s.page + '"]',
    );
    if (target && restore.current) {
      restore.current = false;
      jumping.current = true;
      el.scrollTop = target.offsetTop - 12 + target.offsetHeight * s.offset;
      requestAnimationFrame(() => {
        jumping.current = false;
      });
    }
  }, [size, s]);
  function scroll() {
    const el = area.current!;
    if (jumping.current) return;
    const sheets = el.children;
    let lo = 0,
      hi = sheets.length - 1;
    while (lo < hi) {
      const mid = Math.ceil((lo + hi) / 2);
      if (
        (sheets[mid] as HTMLElement).offsetTop <=
        el.scrollTop + el.clientHeight * 0.32
      )
        lo = mid;
      else hi = mid - 1;
    }
    const entry = sheets[lo] as HTMLElement;
    if (!entry) return;
    const page = Number(entry.dataset.page);
    if (page !== s.page) {
      const url = new URL(location.href);
      url.searchParams.set("page", String(page));
      window.history.replaceState(null, "", url);
    }
    update({
      page,
      offset: clamp(
        (el.scrollTop - entry.offsetTop + 12) / entry.offsetHeight,
        0,
        1,
      ),
    });
  }
  function view(patch: Partial<Session>) {
    restore.current = true;
    update(patch);
  }
  function zoom(factor: number) {
    view({
      fit: "Custom",
      zoom: clamp(scale(pages[s.page - 1]) * factor, 0.1, 5),
    });
  }
  function annotate(kind: Tool) {
    if (
      kind === "Highlight text" ||
      kind === "Underline" ||
      kind === "Strike"
    ) {
      const selected = range.current;
      const layer =
        selected?.startContainer.parentElement?.closest<HTMLElement>(".sheet");
      if (
        !selected ||
        !layer?.isConnected ||
        !layer.contains(selected.endContainer)
      ) {
        tell("Select text on one page in Read mode first.");
        return;
      }
      const box = layer.getBoundingClientRect(),
        angle = Number(layer.dataset.angle);
      const marks = Array.from(selected.getClientRects())
        .filter((r) => r.width > 1 && r.height > 1)
        .map((r) =>
          create(kind, Number(layer.dataset.page), angle, [
            local(r.left, r.top, box, angle),
            local(r.right, r.bottom, box, angle),
          ]),
        );
      add(marks);
      range.current = null;
      getSelection()?.removeAllRanges();
      choose("Read");
    } else {
      choose(kind);
    }
    if (panel === "Tools") open("");
  }
  const signal = useRef<AbortController | null>(null);
  function goHit(items: Result[], i: number) {
    if (!items.length) return;
    const idx = (i + items.length) % items.length;
    current(idx);
    seek(items[idx].page);
  }
  useEffect(() => {
    if (!selected) return;
    const el = area.current!;
    function locate() {
      const found = el.querySelector(".currentHit");
      if (!found) return;
      watcher.disconnect();
      found.scrollIntoView({
        block: "center",
        inline: "center",
      });
    }
    const watcher = new MutationObserver(locate);
    watcher.observe(el, {
      attributes: true,
      attributeFilter: ["class"],
      subtree: true,
    });
    locate();
    return () => watcher.disconnect();
  }, [selected]);
  async function runSearch(value: string) {
    signal.current?.abort();
    const controller = new AbortController();
    signal.current = controller;
    const q = value.trim().toLowerCase();
    search(q);
    hits([]);
    report("");
    if (!q) return;
    report("Searching…");
    try {
      const result = await find(doc, q, controller.signal);
      if (controller.signal.aborted) return;
      hits(result.hits);
      goHit(result.hits, 0);
      report(
        !result.text
          ? "No searchable text. You can still draw on scans."
          : result.hits.length
            ? ""
            : "No matches",
      );
    } catch {
      report("Search failed");
    }
  }
  useEffect(() => () => signal.current?.abort(), []);
  useEffect(() => {
    if (editing) dialog.current?.showModal();
    else dialog.current?.close();
  }, [editing]);
  useEffect(() => {
    function keys(e: KeyboardEvent) {
      if (
        editing ||
        (e.target as HTMLElement)?.closest(
          "input,textarea,select,[contenteditable]",
        )
      )
        return;
      if (e.key === "Escape") {
        open("");
        expand(false);
        choose("Read");
        tell("");
      } else if ((e.ctrlKey || e.metaKey) && e.key === "z") {
        e.preventDefault();
        change(e.shiftKey ? "redo" : "undo");
      } else if (e.key === "ArrowRight") seek(s.page + 1);
      else if (e.key === "ArrowLeft") seek(s.page - 1);
      else if (e.key === "+") zoom(1.2);
      else if (e.key === "-") zoom(1 / 1.2);
    }
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  });
  const prior = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (panel) {
      if (!prior.current) prior.current = document.activeElement as HTMLElement;
      const target =
        panel === "Find"
          ? aside.current?.querySelector("input")
          : aside.current;
      target?.focus({ preventScroll: true });
    } else if (prior.current) {
      prior.current.focus({ preventScroll: true });
      prior.current = null;
    }
  }, [panel]);
  const drag = useRef<number[]>([]);
  const button = (
    name: string,
    icon: ReactNode,
    action: () => void,
    pressed?: boolean,
    disabled = false,
  ) => (
    <button
      key={name}
      type="button"
      title={name}
      aria-label={name}
      aria-pressed={pressed}
      disabled={disabled}
      onClick={action}
    >
      {icon}
    </button>
  );
  const tools = (list: Tool[]) =>
    list.map((t) => {
      const Icon = icons[t];
      return button(
        t,
        <>
          <Icon />
          <span>{t}</span>
        </>,
        () => annotate(t),
        tool === t,
      );
    });
  const drawer = (name: string) => () => open(panel === name ? "" : name);
  const mark = s.bookmarks.includes(s.page);
  const palette = (
    value: string,
    set: (c: string) => void,
    n: number,
    weight: (w: number) => void,
  ) => (
    <div className="palette">
      <label>
        Colour
        <input
          type="color"
          value={value}
          onChange={(e) => set(e.target.value)}
        />
      </label>
      <label>
        Thickness
        <select value={n} onChange={(e) => weight(Number(e.target.value))}>
          {[1, 2, 3, 5, 8, 12].map((w) => (
            <option key={w}>{w}</option>
          ))}
        </select>
      </label>
      {["#373bce", "#dc2626", "#ffca28", "#15803d", "#171929"].map((c) =>
        button(
          "Use " + c,
          <i style={{ background: c }} />,
          () => set(c),
          value === c,
        ),
      )}
    </div>
  );
  const listing = panel === "Revision" ? matches : s.marks;
  const [busy, working] = useState(false);
  async function exportCopy() {
    working(true);
    tell("Preparing copy…");
    try {
      const { annotated } = await import("./export");
      const file = await annotated(bytes, s.marks, tell);
      download(new Blob([file], { type: "application/pdf" }), "study-copy.pdf");
      tell("Annotated copy prepared. Notes stay in your JSON backup.");
    } catch {
      tell("Export failed. Save a JSON backup instead.");
    } finally {
      working(false);
    }
  }
  async function importJSON(file?: File) {
    if (!file) return;
    try {
      if (file.size > 16000000) throw Error();
      const data = importBackup(await file.text(), key, total);
      if (confirm("Replace marks, bookmarks and settings for this document?")) {
        commit({ marks: data.marks, past: [], future: [] });
        view(data);
        tell("Backup restored");
      }
    } catch {
      tell("Cannot restore. Check the file, size and document version.");
    }
  }
  return (
    <div
      className={"study" + (s.dark ? " night" : "") + (focus ? " focused" : "")}
    >
      {!focus && (
        <div className="docbar">
          <a aria-label="Back to catalogue" href={back(from)} onClick={leave}>
            <ArrowLeft />
          </a>
          <span className="mark" />
          <div className="docname">
            <h1>{info.title}</h1>
            <span>{info.details}</span>
          </div>
          <span className="save" role="status">
            {status}
          </span>
          {button("Find text", <Search />, drawer("Find"), panel === "Find")}
          {button(
            "Downloads and settings",
            <MoreHorizontal />,
            drawer("Files"),
            panel === "Files",
          )}
        </div>
      )}
      <div className="controls">
        {button("Pages and bookmarks", <PanelLeft />, drawer("Pages"), left)}
        {button(
          "Previous page",
          <ChevronLeft />,
          () => seek(s.page - 1),
          undefined,
          s.page === 1,
        )}
        <form
          key={s.page}
          onSubmit={(e) => {
            e.preventDefault();
            seek(
              pageNumber(
                String(new FormData(e.currentTarget).get("page")),
                total,
                s.page,
              ),
            );
          }}
        >
          <input
            aria-label="Page number"
            type="number"
            min="1"
            max={total}
            name="page"
            defaultValue={s.page}
            onFocus={(e) => e.target.select()}
          />{" "}
          / {total}
        </form>
        {button(
          "Next page",
          <ChevronRight />,
          () => seek(s.page + 1),
          undefined,
          s.page === total,
        )}
        {button("Zoom out", <ZoomOut />, () => zoom(1 / 1.2))}
        <span className="wide">
          {size[0] ? Math.round(scale(pages[s.page - 1]) * 100) : 100}%
        </span>
        {button("Zoom in", <ZoomIn />, () => zoom(1.2))}
        <div className="wide">
          {button("Rotate clockwise", <RotateCw />, () =>
            view({ turn: (s.turn + 90) % 360 }),
          )}
          {button(
            "Bookmark",
            <Bookmark fill={mark ? "currentColor" : "none"} />,
            () =>
              update({
                bookmarks: mark
                  ? s.bookmarks.filter((x) => x !== s.page)
                  : [...s.bookmarks, s.page],
              }),
            mark,
          )}
          {button(
            "Dark reader",
            s.dark ? <Sun /> : <Moon />,
            () => update({ dark: !s.dark }),
            s.dark,
          )}
        </div>
        {button(
          "Focus mode",
          focus ? <Minimize2 /> : <Maximize2 />,
          () => {
            open("");
            choose("Read");
            expand(!focus);
          },
          focus,
        )}
        {!focus &&
          button(
            "Revision panel",
            <>
              <BookMarked />
              <span>Revision</span>
            </>,
            drawer("Revision"),
            panel === "Revision",
          )}
      </div>
      <progress aria-label="Reading progress" value={s.page} max={total} />
      {!focus && (
        <div className="tools" role="group" aria-label="Annotation tools">
          {tools(["Read", "Pen", "Highlighter", "Revision"])}
          <div className="wide">
            {tools([
              "Select",
              "Erase",
              "Note",
              "Text",
              "Rectangle",
              "Ellipse",
              "Pan",
            ])}
          </div>
          {button(
            "Undo",
            <Undo2 />,
            () => change("undo"),
            undefined,
            !h.past.length,
          )}
          {button(
            "Redo",
            <Redo2 />,
            () => change("redo"),
            undefined,
            !h.future.length,
          )}
          {button(
            "More tools",
            <>
              <ChevronDown />
              <span>Tools</span>
            </>,
            drawer("Tools"),
            panel === "Tools",
          )}
        </div>
      )}
      {notice && (
        <div className="message" role="status">
          {notice}
          {!busy && button("Dismiss", <X />, () => tell(""))}
        </div>
      )}
      <div className="stage">
        <div
          ref={area}
          className={"paperArea " + tool}
          tabIndex={0}
          role="region"
          aria-label="Document pages"
          onScroll={scroll}
          onPointerDown={(e) => {
            if (tool === "Pan") {
              e.currentTarget.setPointerCapture(e.pointerId);
              drag.current = [e.clientX, e.clientY];
            }
          }}
          onPointerMove={(e) => {
            if (tool === "Pan" && drag.current.length) {
              e.currentTarget.scrollBy(
                drag.current[0] - e.clientX,
                drag.current[1] - e.clientY,
              );
              drag.current = [e.clientX, e.clientY];
            }
          }}
          onLostPointerCapture={() => (drag.current = [])}
        >
          {size[0] > 0 &&
            pages.map(
              (page) =>
                (!s.single || page.pageNumber === s.page) && (
                  <Sheet
                    key={page.pageNumber}
                    page={page}
                    angle={angle(page)}
                    scale={scale(page)}
                    ink={{
                      tool,
                      marks: s.marks.filter((m) => m.page === page.pageNumber),
                      selected: editing?.id,
                      color,
                      width,
                      create,
                      add,
                      select: (m, erase) =>
                        erase ? change(replace(s.marks, m.id)) : edit(m),
                      query,
                      result:
                        selected?.page === page.pageNumber
                          ? selected.index
                          : -1,
                    }}
                  />
                ),
            )}
        </div>
        {panel && (
          <div
            role="region"
            ref={aside}
            tabIndex={-1}
            aria-label={panel}
            className={"drawer " + (left ? "left" : "") + " " + panel}
          >
            <div className="drawerTitle">
              <h2>{panel}</h2>
              {button("Close panel", <X />, () => open(""))}
            </div>
            {left && (
              <>
                {button(
                  mark ? "Remove bookmark" : "Bookmark page",
                  <>
                    <Bookmark />
                    {mark ? "Remove bookmark" : "Bookmark page"}
                  </>,
                  () =>
                    update({
                      bookmarks: mark
                        ? s.bookmarks.filter((n) => n !== s.page)
                        : [...s.bookmarks, s.page],
                    }),
                  mark,
                )}
                {s.bookmarks.map((n) => (
                  <button
                    key={n}
                    onClick={() => {
                      seek(n);
                      open("");
                    }}
                  >
                    <Bookmark /> Page {n}
                  </button>
                ))}
                {toc.length > 0 && (
                  <details>
                    <summary>Document outline</summary>
                    {toc.map((entry, i) => (
                      <button
                        key={i}
                        onClick={() => {
                          seek(entry.page);
                          open("");
                        }}
                      >
                        {entry.title}
                      </button>
                    ))}
                  </details>
                )}
                <div className="thumbs">
                  {pages.map((page) => (
                    <button
                      key={page.pageNumber}
                      aria-label={"Go to page " + page.pageNumber}
                      aria-current={
                        page.pageNumber === s.page ? "page" : undefined
                      }
                      onClick={() => {
                        seek(page.pageNumber);
                        if (innerWidth < 900) open("");
                      }}
                    >
                      <Sheet
                        page={page}
                        angle={angle(page)}
                        scale={
                          108 /
                          page.getViewport({ scale: 1, rotation: angle(page) })
                            .width
                        }
                      />
                      {page.pageNumber}
                    </button>
                  ))}
                </div>
              </>
            )}
            {panel === "Find" && (
              <>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void runSearch(
                      String(new FormData(e.currentTarget).get("q")),
                    );
                  }}
                >
                  <input
                    aria-label="Search in document"
                    type="search"
                    name="q"
                    defaultValue={query}
                    placeholder="Find text"
                  />
                  <button>Find</button>
                </form>
                <div role="status">
                  {finding ||
                    (results.length
                      ? index + 1 + " of " + results.length
                      : "Enter a word or phrase.")}
                </div>
                {results.length > 0 && (
                  <div className="line">
                    {button("Previous match", <ChevronLeft />, () =>
                      goHit(results, index - 1),
                    )}
                    Page {selected.page}
                    {button("Next match", <ChevronRight />, () =>
                      goHit(results, index + 1),
                    )}
                    <button onClick={() => void runSearch("")}>Clear</button>
                  </div>
                )}
              </>
            )}
            {panel === "Tools" && (
              <>
                <p>
                  Choose a tool, then draw on the page. Use Read to scroll or
                  select text.
                </p>
                <div className="toolGrid">
                  {tools([
                    "Pan",
                    "Select",
                    "Erase",
                    "Text",
                    "Note",
                    "Rectangle",
                    "Ellipse",
                  ])}
                </div>
                <h3>Selected text</h3>
                <div className="toolGrid">
                  {tools(["Highlight text", "Underline", "Strike"])}
                </div>
                {palette(color, ink, width, stroke)}
                <button onClick={() => open("")}>Done · {tool}</button>
              </>
            )}
            {(panel === "Revision" || panel === "Annotations") && (
              <>
                <div className="line">
                  <button
                    aria-pressed={panel === "Revision"}
                    onClick={() => open("Revision")}
                  >
                    Revision ({revisions(s.marks).length})
                  </button>
                  <button
                    aria-pressed={panel === "Annotations"}
                    onClick={() => open("Annotations")}
                  >
                    All notes & marks
                  </button>
                </div>
                {panel === "Revision" && (
                  <select
                    aria-label="Category filter"
                    value={filter}
                    onChange={(e) => category(e.target.value)}
                  >
                    <option value="">All categories</option>
                    {Object.keys(categories).map((c) => (
                      <option key={c} value={c}>
                        {c} ({revisions(s.marks, c).length})
                      </option>
                    ))}
                  </select>
                )}
                {!listing.length && (
                  <p>
                    Choose the flag tool and drag around a question to add a
                    revision mark.
                  </p>
                )}
                {listing.map((m) => {
                  const Icon =
                    m.kind === "Revision" ? badges[m.category] : icons[m.kind];
                  return (
                    <div className="entry" key={m.id}>
                      <button onClick={() => toMark(m)}>
                        <Icon
                          color={
                            m.kind === "Revision"
                              ? categories[m.category]
                              : m.color
                          }
                        />
                        {m.kind === "Revision" ? m.category : m.kind} · p.{" "}
                        {m.page}
                      </button>
                      <b>{m.label}</b>
                      <p>{m.note}</p>
                      <button onClick={() => edit(m)}>Edit mark</button>
                    </div>
                  );
                })}
              </>
            )}
            {panel === "Files" && (
              <>
                <p>{info.details}</p>
                <b>{status}</b>
                <p>
                  Notes stay in this browser on this device. No cloud sync. Back
                  up before clearing browser data.
                </p>
                <h3>Reading</h3>
                <div className="line">
                  <button
                    aria-pressed={s.fit === "Width"}
                    onClick={() => view({ fit: "Width" })}
                  >
                    Fit width
                  </button>
                  <button
                    aria-pressed={s.fit === "Page"}
                    onClick={() => view({ fit: "Page" })}
                  >
                    Fit page
                  </button>
                  <button onClick={() => view({ turn: (s.turn + 90) % 360 })}>
                    <RotateCw />
                    Rotate
                  </button>
                  <button onClick={() => view({ single: !s.single })}>
                    {s.single ? "Continuous scroll" : "Single page"}
                  </button>
                  <button onClick={() => update({ dark: !s.dark })}>
                    {s.dark ? "Light reader" : "Dark reader"}
                  </button>
                </div>
                {related(info.id).map((r) => (
                  <a
                    key={r.id}
                    onClick={leave}
                    href={
                      "/study?" +
                      new URLSearchParams({ id: r.id, from: from ?? "" })
                    }
                  >
                    {r.title} · {r.details}
                  </a>
                ))}
                <h3>Keep a copy</h3>
                <button
                  onClick={() =>
                    download(
                      new Blob([bytes], { type: "application/pdf" }),
                      "original.pdf",
                    )
                  }
                >
                  <Download />
                  Original PDF
                </button>
                <button disabled={busy || !s.marks.length} onClick={exportCopy}>
                  Export annotated PDF
                </button>
                <p>
                  PDF copies include visible marks and note pins. Private note
                  text and bookmarks stay in the JSON backup.
                </p>
                <button
                  onClick={() =>
                    download(
                      new Blob([JSON.stringify(s)], {
                        type: "application/json",
                      }),
                      "study-backup.json",
                    )
                  }
                >
                  Back up JSON
                </button>
                <label>
                  Restore JSON
                  <input
                    type="file"
                    accept=".json"
                    onChange={(e) => {
                      void importJSON(e.target.files?.[0]);
                      e.target.value = "";
                    }}
                  />
                </label>
                <h3>Shortcuts</h3>
                <p>
                  ← / → change page · + / − zoom · Ctrl or ⌘ Z undo · Shift with
                  undo to redo · Esc return to reading.
                </p>
              </>
            )}
          </div>
        )}
      </div>
      {!focus && (
        <div className="local">
          {tool} · {status} · This browser only
        </div>
      )}
      <dialog
        ref={dialog}
        aria-label="Edit annotation"
        onCancel={() => edit(undefined)}
      >
        {editing && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              change(
                replace(s.marks, editing.id, {
                  ...editing,
                  modified: Date.now(),
                }),
              );
              edit(undefined);
            }}
          >
            <h2>{editing.kind}</h2>
            {editing.kind === "Revision" && (
              <label>
                Category
                <select
                  value={editing.category}
                  onChange={(e) =>
                    edit({ ...editing, category: e.target.value as Category })
                  }
                >
                  {Object.keys(categories).map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
            )}
            <label>
              {editing.kind === "Text" ? "Text" : "Question label"}
              <input
                required={editing.kind === "Text"}
                maxLength={120}
                value={editing.label}
                onChange={(e) => edit({ ...editing, label: e.target.value })}
              />
            </label>
            <label>
              Personal note
              <textarea
                required={editing.kind === "Note"}
                maxLength={4000}
                value={editing.note}
                onChange={(e) => edit({ ...editing, note: e.target.value })}
              />
            </label>
            {editing.kind !== "Revision" &&
              palette(
                editing.color,
                (c) => edit({ ...editing, color: c }),
                editing.width,
                (n) => edit({ ...editing, width: n }),
              )}
            <div className="line">
              {s.marks.some((m) => m.id === editing.id) &&
                button("Delete mark", <Trash2 />, () => {
                  change(replace(s.marks, editing.id));
                  edit(undefined);
                })}
              <button type="button" onClick={() => edit(undefined)}>
                Cancel
              </button>
              <button className="primary">Save mark</button>
            </div>
          </form>
        )}
      </dialog>
    </div>
  );
}
