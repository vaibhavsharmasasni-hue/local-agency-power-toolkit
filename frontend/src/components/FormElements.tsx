// Reusable form input
export function FormInput({
  id,
  label,
  type = "text",
  value,
  onChange,
  required = false,
  disabled = false,
  placeholder,
  min,
  max,
  step,
}: {
  id: string;
  label: string;
  type?: string;
  value: string;
  onChange: React.ChangeEventHandler<HTMLInputElement>;
  required?: boolean;
  disabled?: boolean;
  placeholder?: string;
  min?: string;
  max?: string;
  step?: string;
}) {
  return (
    <div style={{ marginBottom: "1rem" }}>
      <label
        htmlFor={id}
        style={{
          display: "block",
          marginBottom: "0.35rem",
          fontSize: "0.875rem",
          color: "var(--text-muted)",
          fontWeight: 500,
        }}
      >
        {label}{required ? " *" : ""}
      </label>
      <input
        id={id}
        type={type}
        value={value}
        onChange={onChange}
        required={required}
        disabled={disabled}
        placeholder={placeholder}
        min={min}
        max={max}
        step={step}
        style={{
          width: "100%",
          padding: "0.5rem 0.75rem",
          background: "var(--bg)",
          border: "1px solid var(--border)",
          borderRadius: "var(--radius)",
          color: "var(--text)",
          fontSize: "0.95rem",
        }}
      />
    </div>
  );
}

// Reusable form textarea
export function FormTextarea({
  id,
  label,
  value,
  onChange,
  rows = 3,
}: {
  id: string;
  label: string;
  value: string;
  onChange: React.ChangeEventHandler<HTMLTextAreaElement>;
  rows?: number;
}) {
  return (
    <div style={{ marginBottom: "1rem" }}>
      <label
        htmlFor={id}
        style={{
          display: "block",
          marginBottom: "0.35rem",
          fontSize: "0.875rem",
          color: "var(--text-muted)",
          fontWeight: 500,
        }}
      >
        {label}
      </label>
      <textarea
        id={id}
        value={value}
        onChange={onChange}
        rows={rows}
        style={{
          width: "100%",
          padding: "0.5rem 0.75rem",
          background: "var(--bg)",
          border: "1px solid var(--border)",
          borderRadius: "var(--radius)",
          color: "var(--text)",
          fontSize: "0.95rem",
        }}
      />
    </div>
  );
}

// Reusable form select
export function FormSelect({
  id,
  label,
  value,
  onChange,
  options,
  required = false,
}: {
  id: string;
  label: string;
  value: string;
  onChange: React.ChangeEventHandler<HTMLSelectElement>;
  options: { label: string; value: string }[];
  required?: boolean;
}) {
  return (
    <div style={{ marginBottom: "1rem" }}>
      <label
        htmlFor={id}
        style={{
          display: "block",
          marginBottom: "0.35rem",
          fontSize: "0.875rem",
          color: "var(--text-muted)",
          fontWeight: 500,
        }}
      >
        {label}{required ? " *" : ""}
      </label>
      <select
        id={id}
        value={value}
        onChange={onChange}
        required={required}
        style={{
          width: "100%",
          padding: "0.5rem 0.75rem",
          background: "var(--bg)",
          border: "1px solid var(--border)",
          borderRadius: "var(--radius)",
          color: "var(--text)",
          fontSize: "0.95rem",
        }}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

// Primary button
export function Button({
  children,
  onClick,
  disabled = false,
  variant = "primary",
  style,
  type = "button",
}: {
  children: React.ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  variant?: "primary" | "secondary" | "danger";
  style?: React.CSSProperties;
  type?: "button" | "submit" | "reset";
}) {
  const baseStyle: React.CSSProperties = {
    padding: "0.5rem 1rem",
    borderRadius: "var(--radius)",
    fontSize: "0.9rem",
    fontWeight: 500,
    cursor: "pointer",
  };
  const variantStyle: React.CSSProperties =
    variant === "primary"
      ? { background: "var(--accent)", color: "#000", border: "none" }
      : variant === "danger"
      ? {
          background: "transparent",
          color: "var(--danger)",
          border: "1px solid var(--danger)",
        }
      : {
          background: "transparent",
          color: "var(--accent)",
          border: "1px solid var(--border)",
        };

  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      style={{
        ...baseStyle,
        ...variantStyle,
        opacity: disabled ? 0.5 : 1,
        ...style,
      }}
    >
      {children}
    </button>
  );
}
