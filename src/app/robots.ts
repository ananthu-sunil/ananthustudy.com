export const dynamic = "force-static";
import { origin } from "../data";
export default function robots() {
  return {
    rules: origin
      ? { userAgent: "*", allow: "/" }
      : { userAgent: "*", disallow: "/" },
    sitemap: origin ? origin + "/sitemap.xml" : undefined,
  };
}
