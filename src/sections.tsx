import {
  ArrowUpRight,
  BookOpen,
  GraduationCap,
  Files,
  ClipboardList,
  FileCheck,
  NotebookPen,
  LibraryBig,
  FolderClock,
  Mail,
  MapPin,
} from "lucide-react";
import { pages, classes } from "./data";
export function Intro({ index }: { index: number }) {
  return (
    <div className="wrap intro">
      <span className="label">
        {index < 3 ? "Kerala State Syllabus" : "Ananthu Study"}
      </span>
      <h1>{pages[index][1]}</h1>
      <p>{pages[index][2]}</p>
    </div>
  );
}
export function Classes({ library = false }) {
  return (
    <section className="wrap blockspace">
      <h2>{library ? "Collections by class" : "Choose your class"}</h2>
      <div className="cards grades">
        {classes.map(([name, description, exam], i) => {
          const Icon = [BookOpen, LibraryBig, GraduationCap][i];
          const id = "class-" + (10 + i);
          const content = (
            <>
              <div className="flex items-center gap-3">
                <Icon size={21} />
                <b>Class {10 + i}</b>
                {!library && <ArrowUpRight className="ml-auto" />}
              </div>
              <h3>{name}</h3>
              <p>{library ? exam + " papers" : description}</p>
            </>
          );
          return library ? (
            <article key={id} className="card" id={id} tabIndex={-1}>
              {content}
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
    "Previous-year papers",
    "Practise with past exam questions and plan your time.",
  ],
  ["Model exam papers", "Try a full paper under timed conditions."],
  [
    "Answer keys and solutions",
    "Check your reasoning and revisit difficult steps.",
  ],
  ["Study notes", "Review key concepts by chapter before your exam."],
];
export function Resources({ home = false }: { home?: boolean }) {
  return (
    <section className={home ? "tint" : ""}>
      <div className="wrap blockspace">
        <div className="row">
          <h2>{home ? "Study resources" : "Resource types"}</h2>
          <span className="status">In preparation</span>
        </div>
        <div className="cards">
          {resources.map(([name, detail], i) => {
            const Icon = [Files, ClipboardList, FileCheck, NotebookPen][i];
            return (
              <article key={name} className="card item">
                <Icon />
                <div>
                  <h3>{name}</h3>
                  <p>{detail}</p>
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
export function Steps() {
  return (
    <section className="wrap blockspace">
      <h2>How the library will work</h2>
      <ol className="cards grades">
        {[
          "Choose your class",
          "Find your subject",
          "Open a paper or study note",
        ].map((step, i) => (
          <li key={step}>
            <strong>0{i + 1}</strong> {step}
          </li>
        ))}
      </ol>
    </section>
  );
}
export function Note({ kind }: { kind: "about" | "contact" | "papers" }) {
  const [Icon, title, body] = (
    {
      about: [
        MapPin,
        "Starting with Kerala",
        "We’re organising exam materials for SSLC, Plus One and Plus Two so students can move from a past paper to the notes they need on a phone or laptop. Over time, we hope to include more Indian boards.",
      ],
      contact: [
        Mail,
        "Contact details coming soon",
        "Once our address is verified, we’ll publish it here for resource requests, corrections and feedback. We can’t receive messages through this website yet.",
      ],
      papers: [
        FolderClock,
        "Past papers coming soon",
        "We’re preparing the first collection. No papers are available to view or download yet.",
      ],
    } as const
  )[kind];
  return (
    <section className="wrap note item">
      <Icon />
      <div>
        <h2>{title}</h2>
        <p>{body}</p>
      </div>
    </section>
  );
}
