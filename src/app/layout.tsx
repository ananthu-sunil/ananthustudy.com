import Link from "next/link";
import "@fontsource-variable/manrope/index.css";
import "./globals.css";
import Nav from "../nav";
import { pages, classes } from "../data";
import { BookOpen } from "lucide-react";
function Brand() {
  return (
    <Link href="/" className="brand">
      <BookOpen size={39} />
      <span>
        Ananthu <strong>Study</strong>
      </span>
    </Link>
  );
}
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="sr-only focus:not-sr-only" href="#main">
          Skip to content
        </a>
        <header>
          <div className="wrap flex justify-between items-center">
            <Brand />
            <Nav />
          </div>
        </header>
        <main id="main">{children}</main>
        <footer>
          <div className="wrap grid gap-8 md:grid-cols-[2fr_1fr_1fr]">
            <div>
              <Brand />
              <p>Learn Smarter. Prepare Better. Achieve More.</p>
              <small>© {new Date().getFullYear()} Ananthu Study</small>
            </div>
            <div>
              <b>Explore</b>
              {pages.map(([href, name]) => (
                <a key={href} href={href}>
                  {name}
                </a>
              ))}
            </div>
            <div>
              <b>Classes</b>
              {classes.map(([name], i) => (
                <a key={name} href={"/question-papers#class-" + (10 + i)}>
                  {name} · Class {10 + i}
                </a>
              ))}
            </div>
          </div>
        </footer>
      </body>
    </html>
  );
}
