"use client";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";
import { useState, useRef, useEffect } from "react";
import { pages } from "./data";
export default function Nav() {
  const path = usePathname();
  const [open, toggle] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const nav = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!open) return;
    function dismiss(e: PointerEvent) {
      if (!nav.current?.contains(e.target as Node)) toggle(false);
    }
    const desktop = matchMedia("(min-width:64rem)");
    const close = () => toggle(false);
    desktop.addEventListener("change", close);
    document.addEventListener("pointerdown", dismiss);
    return () => {
      desktop.removeEventListener("change", close);
      document.removeEventListener("pointerdown", dismiss);
    };
  }, [open]);
  return (
    <nav
      ref={nav}
      aria-label="Main"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) toggle(false);
      }}
      onKeyDown={(e) => {
        if (open && e.key === "Escape") {
          toggle(false);
          button.current?.focus();
        }
      }}
    >
      <button
        ref={button}
        className="p-3 lg:hidden"
        aria-controls="links"
        aria-label={open ? "Close menu" : "Open menu"}
        aria-expanded={open}
        onClick={() => toggle(!open)}
      >
        {open ? <X /> : <Menu />}
      </button>
      <div id="links" className={(open ? "flex" : "hidden") + " lg:flex"}>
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
