import Catalogue from "../../catalogue/catalogue";
import { meta } from "../../data";
export const metadata = meta(1);
export default function Page() {
  return <Catalogue />;
}
