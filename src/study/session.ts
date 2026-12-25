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
  const flush = useCallback(() => {
    clearTimeout(timer.current);
    const value = pending.current;
    if (!value || blocked) return;
    pending.current = null;
    void save(value).then(
      () => {
        if (latest.current === value) message("Saved locally");
      },
      () => {
        if (latest.current === value) {
          pending.current = value;
          message("Save failed · back up JSON");
        }
      },
    );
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
  return { s, update, status, flush };
}
