import { Intro, Resources } from "../../sections";
import { meta } from "../../data";
export const metadata = meta(2);
export default function Page() {
  return (
    <>
      <Intro index={2} />
      <Resources />
    </>
  );
}
