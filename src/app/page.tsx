import { Classes, Resources, Why, Soon } from "../sections";
import { meta } from "../data";
import { ArrowRight, BookOpen, GraduationCap } from "lucide-react";
import Illustration from "../illustration";
export const metadata = meta(0);
export default function Home() {
  return (
    <>
      <section className="hero">
        <div className="wrap grid items-center lg:grid-cols-[55%_45%]">
          <div>
            <span className="pill">
              <GraduationCap size={18} />
              Kerala State Syllabus · Classes 10–12
            </span>
            <h1>
              Everything You
              <br />
              Need to{" "}
              <em>
                Ace Your
                <br />
                Exams.
              </em>
            </h1>
            <p>
              Your smarter destination for previous-year question papers, study
              resources and exam preparation. Built for students who want to
              learn better and achieve more.
            </p>
            <div className="actions">
              <a href="/question-papers">
                Explore Question Papers <ArrowRight size={18} />
              </a>
              <a href="/resources">
                <BookOpen size={18} /> Discover Resources
              </a>
            </div>
          </div>
          <Illustration />
        </div>
      </section>
      <Classes />
      <Resources />
      <Why />
      <section className="tint">
        <div className="wrap">
          <span className="label">When the library opens</span>
          <h2>How It Works</h2>
          <ol className="grid md:grid-cols-3 gap-6">
            {[
              "Choose Your Class",
              "Find Your Subject",
              "Access Learning Resources",
            ].map((step, i) => (
              <li key={step}>
                <strong>0{i + 1}</strong>
                <h3>{step}</h3>
              </li>
            ))}
          </ol>
        </div>
      </section>
      <Soon />
    </>
  );
}
