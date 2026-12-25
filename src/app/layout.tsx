import Link from "next/link";
import "@fontsource-variable/manrope/index.css";
import "./globals.css";
import Nav from "../nav";
import { pages, classes } from "../data";
export const metadata = { applicationName: "Ananthu Study" };
function Brand() {
  return (
    <Link href="/" className="brand">
      <span className="mark" aria-hidden="true" />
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
        <a className="skip" href="#main">
          Skip to content
        </a>
        <header>
          <div className="wrap flex justify-between items-center">
            <Brand />
            <Nav />
          </div>
        </header>
        <main id="main" tabIndex={-1}>
          {children}
        </main>
        <footer>
          <div className="wrap footgrid">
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
              {classes.map(([name, , id], i) => (
                <a key={name} href={"/question-papers?class=" + id}>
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
