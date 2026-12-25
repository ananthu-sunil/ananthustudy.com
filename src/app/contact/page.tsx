import { Intro } from "../../sections";
import { meta } from "../../data";
export const metadata = meta(4);
export default function Page() {
  return (
    <>
      <Intro index={4} />
      <section className="wrap">
        <h2>Contact details coming soon</h2>
        <p>
          We’ll publish a verified contact channel here for resource requests,
          corrections and feedback. We’re unable to accept messages through the
          site yet.
        </p>
      </section>
    </>
  );
}
