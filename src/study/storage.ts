import { fresh, validate, type Session } from "./model.ts";
let connection: IDBDatabase | undefined;
function open() {
  return new Promise<IDBDatabase>((resolve, reject) => {
    const r = indexedDB.open("ananthu-study", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("sessions");
    r.onblocked = () => reject(Error("Storage blocked"));
    r.onerror = () => reject(r.error);
    r.onsuccess = () => {
      connection = r.result;
      connection.onversionchange = () => {
        r.result.close();
        connection = undefined;
      };
      connection.onclose = () => {
        connection = undefined;
      };
      resolve(r.result);
    };
  });
}
// Keep transactions in submission order, including while opening IndexedDB.
// Start an idle write synchronously so pagehide can enqueue it immediately.
const writes = new Map<string, Promise<void>>();
export function save(s: Session) {
  const prior = writes.get(s.key);
  const next = prior ? prior.catch(() => {}).then(() => write(s)) : write(s);
  writes.set(s.key, next);
  const clear = () => {
    if (writes.get(s.key) === next) writes.delete(s.key);
  };
  void next.then(clear, clear);
  return next;
}
export async function load(key: string, pages: number) {
  if (writes.has(key)) await writes.get(key);
  const db = connection ?? (await open());
  const value = await new Promise<unknown>((resolve, reject) => {
    const request = db.transaction("sessions").objectStore("sessions").get(key);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
  return value === undefined ? fresh(key) : validate(value, key, pages);
}
async function write(s: Session) {
  const db = connection ?? (await open());
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction("sessions", "readwrite");
    tx.oncomplete = () => resolve();
    tx.onabort = () => reject(tx.error);
    tx.onerror = () => reject(tx.error);
    tx.objectStore("sessions").put(s, s.key);
  });
}
