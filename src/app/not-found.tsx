import Link from "next/link";
export default function NotFound() {
  return (
    <div className="wrap blockspace">
      <span className="label">Ananthu Study / 404</span>
      <h1>Page not found</h1>
      <p>This address may have changed. Start again with your class.</p>
      <div className="actions">
        <Link href="/">Return home</Link>
      </div>
    </div>
  );
}
