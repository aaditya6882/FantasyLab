import { Link, useSearchParams } from "react-router-dom";

export function ComingSoonPage() {
  const [params] = useSearchParams();
  const pageName = params.get("page") ?? "This module";

  return (
    <div className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-8">
      <p className="text-xs font-medium text-[var(--fl-accent)]">In progress</p>
      <h1 className="font-heading mt-1.5 text-3xl text-[var(--fl-text)]">{pageName}</h1>
      <p className="mt-3 max-w-lg text-sm leading-relaxed text-[var(--fl-secondary)]">
        {pageName} is not yet built in this prototype. The player analysis screen is available to
        explore in the meantime.
      </p>
      <div className="mt-6 flex flex-wrap gap-3">
        <Link
          to="/player-analysis"
          className="rounded border border-[var(--fl-accent)] bg-[var(--fl-accent)] px-4 py-2 text-sm font-medium text-white no-underline hover:opacity-95"
        >
          Open Player analysis
        </Link>
      </div>
    </div>
  );
}
