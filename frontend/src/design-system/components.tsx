import {
  useState,
  type ButtonHTMLAttributes,
  type ReactNode,
} from "react";
import "./components.css";

export interface SidebarItem {
  id: string;
  label: string;
  icon?: ReactNode;
  trailing?: ReactNode;
  active?: boolean;
  disabled?: boolean;
  onSelect: () => void;
}

export function Sidebar({
  brand,
  navigationLabel,
  items,
  footer,
  ariaLabel = "Navigazione principale",
  className,
}: {
  brand?: ReactNode;
  navigationLabel?: ReactNode;
  items: readonly SidebarItem[];
  footer?: ReactNode;
  ariaLabel?: string;
  className?: string;
}) {
  return (
    <aside className={["ds-sidebar", className].filter(Boolean).join(" ")}>
      {brand != null && <div className="ds-sidebar__brand">{brand}</div>}
      {navigationLabel != null && (
        <div className="ds-sidebar__label">{navigationLabel}</div>
      )}
      <nav className="ds-sidebar__nav" aria-label={ariaLabel}>
        {items.map((item) => (
          <button
            key={item.id}
            className="ds-sidebar__item"
            type="button"
            aria-current={item.active ? "page" : undefined}
            disabled={item.disabled}
            onClick={item.onSelect}
          >
            {item.icon != null && <span aria-hidden="true">{item.icon}</span>}
            <span>{item.label}</span>
            {item.trailing != null && (
              <span className="ds-sidebar__trailing" aria-hidden="true">
                {item.trailing}
              </span>
            )}
          </button>
        ))}
      </nav>
      {footer != null && <div className="ds-sidebar__footer">{footer}</div>}
    </aside>
  );
}

export function MetricCard({
  label,
  value,
  description,
}: {
  label: ReactNode;
  value: ReactNode;
  description?: ReactNode;
}) {
  return (
    <article className="ds-metric-card">
      <span className="ds-metric-card__label">{label}</span>
      <strong className="ds-metric-card__value">{value}</strong>
      {description != null && (
        <span className="ds-metric-card__description">{description}</span>
      )}
    </article>
  );
}

export interface DataTableColumn<Row> {
  key: string;
  header: ReactNode;
  render: (row: Row, index: number) => ReactNode;
}

export function DataTable<Row>({
  label,
  rows,
  columns,
  getRowKey,
  emptyMessage,
  unavailableMessage,
}: {
  label: string;
  rows: readonly Row[] | undefined;
  columns: readonly DataTableColumn<Row>[];
  getRowKey: (row: Row, index: number) => string;
  emptyMessage: ReactNode;
  unavailableMessage: ReactNode;
}) {
  if (rows === undefined) {
    return (
      <p className="ds-table-message" role="status">
        {unavailableMessage}
      </p>
    );
  }

  if (rows.length === 0) {
    return (
      <p className="ds-table-message" role="status">
        {emptyMessage}
      </p>
    );
  }

  return (
    <div className="ds-table-scroll">
      <table className="ds-data-table" aria-label={label}>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.key} scope="col">
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={getRowKey(row, index)}>
              {columns.map((column) => (
                <td key={column.key}>{column.render(row, index)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Button({
  variant = "secondary",
  className,
  type = "button",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary";
}) {
  return (
    <button
      {...props}
      className={[
        "ds-button",
        `ds-button--${variant}`,
        className,
      ]
        .filter(Boolean)
        .join(" ")}
      type={type}
    />
  );
}

export function StatusBadge({
  children,
  tone = "neutral",
  title,
}: {
  children: ReactNode;
  tone?: "neutral" | "positive" | "warning" | "negative";
  title?: string;
}) {
  return (
    <span
      className={`ds-status-badge ds-status-badge--${tone}`}
      title={title}
    >
      {children}
    </span>
  );
}

export function CollapsiblePanel({
  title,
  children,
  defaultOpen = false,
  open: controlledOpen,
  onOpenChange,
  id,
}: {
  title: ReactNode;
  children: ReactNode | (() => ReactNode);
  defaultOpen?: boolean;
  /** Controlled mode: the host decides when the panel is open (e.g. a link that opens it). */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  id?: string;
}) {
  const [ownOpen, setOwnOpen] = useState(defaultOpen);
  const open = controlledOpen ?? ownOpen;

  return (
    <details
      id={id}
      className="ds-collapsible"
      open={open}
      onToggle={(event) => {
        const next = event.currentTarget.open;
        setOwnOpen(next);
        if (next !== open) onOpenChange?.(next);
      }}
    >
      <summary className="ds-collapsible__summary">{title}</summary>
      {open && (
        <div className="ds-collapsible__content">
          {typeof children === "function" ? children() : children}
        </div>
      )}
    </details>
  );
}

export function SafetyBar({
  start,
  end,
  ariaLabel = "Informazioni di sicurezza",
  className,
}: {
  start: ReactNode;
  end?: ReactNode;
  ariaLabel?: string;
  className?: string;
}) {
  return (
    <aside
      className={["ds-safety-bar", className].filter(Boolean).join(" ")}
      aria-label={ariaLabel}
    >
      <div className="ds-safety-bar__start">{start}</div>
      {end != null && <div className="ds-safety-bar__end">{end}</div>}
    </aside>
  );
}
