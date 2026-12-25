import { Intro, Why } from "../../sections";
import { meta } from "../../data";
export const metadata = meta(3);
export default function Page() {
  return (
    <>
      <Intro index={3} />
      <section className="wrap">
        <h2>From syllabus to study session</h2>
        <p>
          Our goal is to bring past papers, solutions and revision notes
          together by class and subject. We’re starting with Kerala Classes
          10–12 and hope to support more boards across India over time.
        </p>
      </section>
      <Why />
    </>
  );
}
