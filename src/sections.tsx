import {
  ArrowUpRight,
  BookOpen,
  GraduationCap,
  Files,
  ClipboardList,
  FileCheck,
  NotebookPen,
  Check,
  LibraryBig,
} from "lucide-react";
import { pages, classes } from "./data";
export function Intro({ index }: { index: number }) {
  return (
    <section className="tint">
      <div className="wrap">
        <span className="label">Ananthu Study</span>
        <h1>{pages[index][1]}</h1>
        <p>{pages[index][2]}</p>
      </div>
    </section>
  );
}
export function Classes({ library = false }) {
  return (
    <section className="wrap">
      <h2>
        {library ? "Upcoming collections" : "Find Resources for Your Class"}
      </h2>
      <div className="grid md:grid-cols-3 gap-5">
        {classes.map(([name, description, exam], i) => {
          const Icon = [BookOpen, LibraryBig, GraduationCap][i];
          const id = "class-" + (10 + i);
          const content = (
            <>
              <div className="flex items-center gap-4">
                <Icon className="tile" />
                <div>
                  <span className="label">Class {10 + i}</span>
                  <h3>{name}</h3>
                </div>
                {!library && <ArrowUpRight className="ml-auto" />}
              </div>
              <p>
                {library
                  ? exam + " papers will be listed by subject and year."
                  : description + " resources."}
              </p>
            </>
          );
          return library ? (
            <article key={id} className="card" id={id} tabIndex={-1}>
              {content}
              <b className="status">Coming soon</b>
            </article>
          ) : (
            <a key={id} className="card" href={"/question-papers#" + id}>
              {content}
            </a>
          );
        })}
      </div>
    </section>
  );
}
const resources = [
  [
    "Previous-Year Question Papers",
    "Get familiar with the exam format and practise pacing yourself.",
  ],
  [
    "Model Examination Papers",
    "Try a full practice paper under timed conditions.",
  ],
  [
    "Answer Keys and Solutions",
    "Check your reasoning and revisit difficult steps.",
  ],
  [
    "Study Notes and Learning Resources",
    "Review key concepts before your next practice session.",
  ],
];
export function Resources() {
  return (
    <section className="tint">
      <div className="wrap">
        <span className="label">Library in preparation</span>
        <h2>Everything for Smarter Preparation</h2>
        <div className="grid md:grid-cols-2 gap-4">
          {resources.map(([name, detail], i) => {
            const Icon = [Files, ClipboardList, FileCheck, NotebookPen][i];
            return (
              <article key={name} className="card">
                <Icon className="mb-4 text-indigo-600" />
                <h3>{name}</h3>
                <p>{detail}</p>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
export function Why() {
  return (
    <section className="wrap">
      <h2>Why Ananthu Study?</h2>
      <ul className="grid sm:grid-cols-2 md:grid-cols-3 gap-6">
        {[
          "Designed around students",
          "Distraction-free reading",
          "Easy to use on a phone",
          "Materials grouped by class",
          "Quick subject discovery",
          "Kerala syllabus focus",
        ].map((item) => (
          <li key={item} className="flex gap-3 font-bold">
            <Check className="text-indigo-600" />
            {item}
          </li>
        ))}
      </ul>
    </section>
  );
}
export function Soon() {
  return (
    <section className="wrap">
      <div className="banner">
        <Files size={36} />
        <h2>Question papers coming soon</h2>
        <p>
          We’re building the library one subject at a time. Past papers will
          arrive first, followed by answer keys and revision notes. No files are
          available yet.
        </p>
      </div>
    </section>
  );
}
