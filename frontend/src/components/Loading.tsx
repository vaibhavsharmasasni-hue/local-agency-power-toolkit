// Loading state component
export function Loading({ message = "Loading…" }: { message?: string }) {
  return (
    <div className="module" role="status" aria-live="polite">
      <p className="text-muted">{message}</p>
    </div>
  );
}

