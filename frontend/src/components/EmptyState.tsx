// Empty state component
export function EmptyState({
  title,
  description,
  actionLabel,
  onAction,
}: {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <div className="card" style={{ textAlign: "center", padding: "3rem 1rem" }}>
      <p style={{ fontSize: "1.1rem", color: "var(--text-muted)", marginBottom: "0.5rem" }}>
        {title}
      </p>
      <p style={{ color: "var(--text-muted)", marginBottom: "1.5rem" }}>{description}</p>
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="btn"
          style={{ color: "var(--accent)", border: "1px solid var(--border)" }}
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}

