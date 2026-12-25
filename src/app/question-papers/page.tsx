import { Intro, Note, Classes } from "../../sections";
import { meta } from "../../data";
export const metadata = meta(1);
export default function Page() {
  return (
    <>
      <Intro index={1} />
      <Classes library />
      <Note kind="papers" />
    </>
  );
}
