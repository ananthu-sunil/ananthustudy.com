import { resources } from "../catalogue/resources";
import { Classes, Resources, Steps } from "../sections";
import { meta } from "../data";
import { ArrowRight, LibraryBig } from "lucide-react";
import Illustration from "../illustration";
export const metadata = meta(0);
export default function Home() {
  return (
    <>
      <section className="hero">
        <div className="wrap spread">
          <div>
            <span className="label">
              Kerala State Syllabus <span> / </span> Classes 10–12
            </span>
            <h1>
              Your next exam
              <br />
              starts <em>here.</em>
            </h1>
            <p>
              {resources.length
                ? "Browse Kerala study materials by class and subject. Open a paper to read, annotate and revisit important questions."
                : "We’re bringing Kerala question papers, answer keys and revision notes together, organised by class and subject."}
            </p>
            <div className="actions">
              <a href="/question-papers">
                Explore Question Papers <ArrowRight size={18} />
              </a>
              <a href="/resources">
                <LibraryBig size={18} /> Browse Study Resources
              </a>
            </div>
          </div>
          <Illustration />
        </div>
      </section>
      <Classes />
      <Resources home />
      <Steps />
    </>
  );
}
