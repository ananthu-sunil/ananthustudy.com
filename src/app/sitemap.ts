export const dynamic = "force-static";
import { pages, origin } from "../data";
export default function sitemap() {
  return origin
    ? pages.map(([path]) => ({ url: new URL(path, origin).href }))
    : [];
}
