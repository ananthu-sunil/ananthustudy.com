import { useCallback, useEffect, useRef, useState } from "react";
import type { Session } from "./model";
import { save } from "./storage";
export function useSession(initial: Session, blocked: boolean) {
  const [s, set] = useState(initial);
  const [status, message] = useState(
    blocked ? "Storage unavailable · back up JSON" : "Local session",
  );
  const pending = useRef<Session | null>(null);
  const timer = useRef<number>(0);
  const latest = useRef(initial);
  const active = useRef(Promise.resolve(true));
  const flush = useCallback(() => {
    clearTimeout(timer.current);
    const value = pending.current;
    if (!value || blocked) return active.current;
    pending.current = null;
    active.current = save(value).then(
      () => {
        if (latest.current === value) message("Saved locally");
        return true;
      },
      () => {
        if (latest.current === value) {
          pending.current = value;
          message("Save failed · back up JSON");
        }
        return false;
      },
    );
    return active.current;
  }, [blocked]);
  function update(patch: Partial<Session>) {
    const next = { ...latest.current, ...patch };
    latest.current = next;
    set(next);
    if (blocked) return;
    pending.current = next;
    message("Saving…");
    clearTimeout(timer.current);
    timer.current = window.setTimeout(flush, 250);
  }
  useEffect(() => {
    window.addEventListener("pagehide", flush);
    document.addEventListener("visibilitychange", flush);
    return () => {
      flush();
      window.removeEventListener("pagehide", flush);
      document.removeEventListener("visibilitychange", flush);
    };
  }, [flush]);
  async function leave(event: React.MouseEvent<HTMLAnchorElement>) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)
      return;
    const url = event.currentTarget.href;
    event.preventDefault();
    let ok = await flush();
    while (ok && pending.current) ok = await flush();
    if (
      (ok && !blocked) ||
      confirm("This session may not be saved. Leave without a backup?")
    )
      window.location.assign(url);
  }
  return { s, update, status, leave };
}
