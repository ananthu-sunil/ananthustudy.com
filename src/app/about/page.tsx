import { Intro, Note, Steps } from "../../sections";
import { meta } from "../../data";
export const metadata = meta(3);
export default function Page() {
  return (
    <>
      <Intro index={3} />
      <Note kind="about" />
      <Steps />
    </>
  );
}
