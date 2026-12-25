import { Intro, Note } from "../../sections";
import { meta } from "../../data";
export const metadata = meta(4);
export default function Page() {
  return (
    <>
      <Intro index={4} />
      <Note kind="contact" />
    </>
  );
}
