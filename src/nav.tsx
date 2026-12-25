"use client";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";
import { useState, useRef } from "react";
import { pages } from "./data";
export default function Nav() {
  const path = usePathname();
  const [open, toggle] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  return (
    <nav
      aria-label="Main"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) toggle(false);
      }}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          toggle(false);
          button.current?.focus();
        }
      }}
    >
      <button
        ref={button}
        className="p-3 md:hidden"
        aria-controls="links"
        aria-label={open ? "Close menu" : "Open menu"}
        aria-expanded={open}
        onClick={() => toggle(!open)}
      >
        {open ? <X /> : <Menu />}
      </button>
      <div id="links" className={(open ? "flex" : "hidden") + " md:flex"}>
        {pages.map(([href, name]) => (
          <a
            key={href}
            href={href}
            aria-current={path === href ? "page" : undefined}
            onClick={() => toggle(false)}
          >
            {name}
          </a>
        ))}
      </div>
    </nav>
  );
}
