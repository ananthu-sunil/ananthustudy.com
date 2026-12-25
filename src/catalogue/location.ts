import { useSyncExternalStore } from "react";
import { parse, serialize, type Filters } from "./filters";
function subscribe(refresh: () => void) {
  window.addEventListener("popstate", refresh);
  window.addEventListener("catalogue", refresh);
  return () => {
    window.removeEventListener("popstate", refresh);
    window.removeEventListener("catalogue", refresh);
  };
}
export function link(f: Filters) {
  const query = serialize(f);
  return "/question-papers" + (query ? "?" + query : "");
}
export function useLocation() {
  const query = useSyncExternalStore(
    subscribe,
    () => window.location.search,
    () => "",
  );
  function navigate(next: Filters, replace = false) {
    const url = link(next);
    if (url === location.pathname + location.search) return;
    window.history[replace ? "replaceState" : "pushState"](null, "", url);
    window.dispatchEvent(new Event("catalogue"));
  }
  return {
    ...parse(query),
    navigate,
    raw: new URLSearchParams(query).get("q")?.slice(0, 120) ?? "",
  };
}
