"use client";
import Link from "next/link";
import { useRef, useState } from "react";
import {
  Search,
  SlidersHorizontal,
  FolderClock,
  ChevronRight,
  X,
  BookOpen,
} from "lucide-react";
import {
  options,
  boards,
  defaultBoard,
  grades,
  streams,
  subjects,
  exams,
  media,
  types,
} from "./taxonomy";
import {
  change,
  discover,
  years,
  subjectMatches,
  type Filters,
} from "./filters";
import { resources } from "./resources";
import { source } from "../study/source";
import { serialize } from "./filters";
import { ResourceCard } from "./card";
import { link, useLocation } from "./location";
import "./library.css";
export default function Catalogue() {
  const { filters: f, invalid, navigate, raw } = useLocation();
  const [expanded, toggle] = useState(false);
  const editing = useRef(false);
  const [limit, setLimit] = useState(24);
  const board = f.board ?? defaultBoard;
  const available = options(board, f.class, f.stream);
  const rows = discover(resources, f);
  const visible = available.subjects.filter(
    (id) => (!f.subject || id === f.subject) && subjectMatches(id, f.q, f),
  );
  const titles = {
    board: boards[board].name,
    class: f.class && grades[f.class].name,
    stream: f.stream && streams[f.stream],
    subject: f.subject && subjects[f.subject],
    exam: f.exam && exams[f.exam],
    medium: f.medium && media[f.medium],
    type: f.type && types[f.type],
    year: f.year,
    q: f.q,
  };
  const active = (Object.keys(titles) as (keyof Filters)[]).filter((k) => f[k]);
  const crumbs: [string, Filters][] = [["Question Papers", {}]];
  if (f.class)
    crumbs.push([grades[f.class].name, { class: f.class, board: f.board }]);
  if (f.stream)
    crumbs.push([
      streams[f.stream],
      { class: f.class, stream: f.stream, board: f.board },
    ]);
  if (f.subject)
    crumbs.push([
      subjects[f.subject],
      { class: f.class, stream: f.stream, subject: f.subject, board: f.board },
    ]);
  function update(patch: Filters) {
    setLimit(24);
    navigate(change(f, patch));
  }
  function field(
    key: keyof Filters,
    label: string,
    ids: string[],
    names: Record<string, string>,
  ) {
    return (
      <label>
        {label}
        <select
          value={f[key] ?? ""}
          onChange={(e) => update({ [key]: e.target.value || undefined })}
        >
          <option value="">Any {label.toLowerCase()}</option>
          {ids.map((id) => (
            <option key={id} value={id}>
              {names[id] ?? id}
            </option>
          ))}
        </select>
      </label>
    );
  }
  return (
    <div className="wrap library">
      <nav aria-label="Breadcrumb">
        <ol className="crumb">
          <li>
            <Link href="/">Home</Link>
          </li>
          {crumbs.map(([label, state], i) => (
            <li key={label}>
              <ChevronRight size={14} />
              {i === crumbs.length - 1 ? (
                <span aria-current="page">{label}</span>
              ) : (
                <a href={link(state)}>{label}</a>
              )}
            </li>
          ))}
        </ol>
      </nav>
      <div className="row">
        <h1>Question Papers</h1>
        <span className="status">{boards[board].name}</span>
      </div>
      <label className="lookup">
        <Search aria-hidden="true" />
        <span className="sr-only">Search subjects and papers</span>
        <input
          type="search"
          maxLength={120}
          placeholder="Subject, exam or year"
          value={raw}
          onChange={(e) => {
            const value = e.target.value;
            navigate({ ...f, q: value || undefined }, editing.current);
            editing.current = true;
          }}
          onBlur={() => (editing.current = false)}
        />
      </label>
      <div className="picks">
        {boards[board].classes.map((id) => (
          <button
            key={id}
            aria-pressed={f.class === id}
            onClick={() => update({ class: id === f.class ? undefined : id })}
          >
            {grades[id].name}
            <small>Class {grades[id].grade}</small>
          </button>
        ))}
      </div>
      {available.streams.length > 0 && (
        <div className="choices" role="group" aria-label="Stream">
          {available.streams.map((id) => (
            <button
              key={id}
              aria-pressed={f.stream === id}
              onClick={() =>
                update({ stream: f.stream === id ? undefined : id })
              }
            >
              {streams[id]}
            </button>
          ))}
        </div>
      )}
      {invalid && (
        <p role="alert">
          Some selections in this link are invalid. Only compatible filters are
          shown.
        </p>
      )}
      <div className="rail">
        <aside aria-label="Catalogue filters">
          <button
            className="filterToggle"
            aria-expanded={expanded}
            aria-controls="fields"
            onClick={() => toggle(!expanded)}
          >
            <SlidersHorizontal size={18} />
            {expanded ? "Hide filters" : "Show filters"}
          </button>
          <div id="fields" className={expanded ? "expanded" : ""}>
            <h2>
              <SlidersHorizontal size={18} /> Filters
            </h2>
            {Object.keys(boards).length > 1 &&
              field(
                "board",
                "Board",
                Object.keys(boards),
                Object.fromEntries(
                  Object.entries(boards).map(([id, b]) => [id, b.name]),
                ),
              )}
            {field("subject", "Subject", available.subjects, subjects)}
            {field("exam", "Exam", available.exams, exams)}
            {field("year", "Year", years(board), {})}
            {field("medium", "Medium", Object.keys(media), media)}
            {field("type", "Resource type", Object.keys(types), types)}
          </div>
        </aside>
        <section aria-label="Browse catalogue">
          {(active.length > 0 || invalid) && (
            <div className="chips">
              {active.map((k) => (
                <button
                  key={k}
                  aria-label={"Remove " + k + " " + titles[k]}
                  onClick={() => update({ [k]: undefined })}
                >
                  {titles[k]}
                  <X size={14} />
                </button>
              ))}
              <button onClick={() => navigate({})}>Clear all</button>
            </div>
          )}
          <h2>Browse subjects</h2>
          <p className="hint">
            Provisional subjects and exams. Options vary by school and
            combination.
          </p>
          <div className="subjects">
            {visible.map((id) => (
              <button
                key={id}
                aria-pressed={f.subject === id}
                onClick={() =>
                  update({
                    subject: id === f.subject ? undefined : id,
                    q: undefined,
                  })
                }
              >
                <BookOpen size={17} />
                {subjects[id]}
              </button>
            ))}
          </div>
          <div role="status" className="feedback">
            {rows.length ? (
              <p>
                {rows.length} matching{" "}
                {rows.length === 1 ? "resource" : "resources"}
              </p>
            ) : (
              <>
                <FolderClock />
                <div>
                  <h3>
                    {f.q && !visible.length
                      ? "No search results"
                      : !resources.length
                        ? "Collection in preparation"
                        : "No matching resources"}
                  </h3>
                  <p>
                    {!resources.length
                      ? "No documents are published yet. Browse subjects or save this filtered link for later."
                      : "Try another subject or clear the filters."}
                  </p>
                </div>
              </>
            )}
          </div>
          {rows.slice(0, limit).map((item) => (
            <ResourceCard
              key={item.id}
              item={item}
              records={resources}
              actions={(id) =>
                source(id) ? (
                  <a
                    className="status"
                    href={
                      "/study?" +
                      new URLSearchParams({ id, from: serialize(f) })
                    }
                  >
                    Open study workspace
                  </a>
                ) : null
              }
            />
          ))}
          {rows.length > limit && (
            <button onClick={() => setLimit(limit + 24)}>Show more</button>
          )}
        </section>
      </div>
    </div>
  );
}
