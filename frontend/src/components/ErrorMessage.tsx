// Error state component with optional retry
export type ErrorMessageProps = {
  error: unknown;
  onRetry?: () => void;
  retryLabel?: string;
};

export function ErrorMessage({ error, onRetry, retryLabel = "Try again" }: ErrorMessageProps) {
  const detail =
    error instanceof Error ? error.message : String(error ?? "An unknown error occurred");

  return (
    <div className="card" role="alert" aria-live="polite">
      <p style={{ color: "var(--danger)", fontWeight: 600, marginBottom: "0.5rem" }}>
        Error
      </p>
      <p style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>{detail}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="btn"
          style={{ color: "var(--accent)", border: "1px solid var(--border)" }}
        >
          {retryLabel}
        </button>
      )}
    </div>
  );
}

