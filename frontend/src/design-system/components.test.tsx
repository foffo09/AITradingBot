import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  Button,
  CollapsiblePanel,
  DataTable,
  MetricCard,
  SafetyBar,
  Sidebar,
  StatusBadge,
} from "./components";

describe("componenti base del design system", () => {
  it("espone una navigazione accessibile e inoltra la selezione", () => {
    const onSelect = vi.fn();
    render(
      <Sidebar
        brand="Sample"
        items={[
          { id: "home", label: "Home", active: true, onSelect },
          { id: "settings", label: "Settings", onSelect },
        ]}
      />,
    );

    expect(screen.getByRole("navigation", { name: "Navigazione principale" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Home" })).toHaveAttribute("aria-current", "page");
    fireEvent.click(screen.getByRole("button", { name: "Settings" }));
    expect(onSelect).toHaveBeenCalledOnce();
  });

  it("renderizza card, badge e tabella con valori forniti dal chiamante", () => {
    render(
      <>
        <MetricCard label="Records" value="42 items" description="Source: local" />
        <StatusBadge tone="positive">Ready</StatusBadge>
        <DataTable
          label="Records"
          rows={[{ id: "one", name: "Alpha" }]}
          columns={[
            { key: "name", header: "Name", render: (row) => row.name },
          ]}
          getRowKey={(row) => row.id}
          emptyMessage="No rows"
          unavailableMessage="N/D · data non disponibile"
        />
      </>,
    );

    expect(screen.getByText("42 items")).toBeInTheDocument();
    expect(screen.getByText("Ready")).toHaveClass("ds-status-badge--positive");
    expect(screen.getByRole("table", { name: "Records" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Alpha" })).toBeInTheDocument();
  });

  it("fornisce stati distinti per dati assenti e nessuna riga", () => {
    const { rerender } = render(
      <DataTable
        label="Records"
        rows={undefined}
        columns={[]}
        getRowKey={() => "row"}
        emptyMessage="No rows"
        unavailableMessage="N/D · fonte non disponibile"
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent("N/D · fonte non disponibile");

    rerender(
      <DataTable
        label="Records"
        rows={[]}
        columns={[]}
        getRowKey={() => "row"}
        emptyMessage="No rows"
        unavailableMessage="N/D · fonte non disponibile"
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent("No rows");
  });

  it("monta il contenuto differito del pannello solo quando viene aperto", async () => {
    const renderContent = vi.fn(() => <p>Deferred content</p>);
    render(
      <CollapsiblePanel title="More">
        {renderContent}
      </CollapsiblePanel>,
    );

    expect(renderContent).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("More"));
    expect(await screen.findByText("Deferred content")).toBeVisible();
    expect(renderContent).toHaveBeenCalled();
  });

  it("in modalità controllata il pannello si apre su richiesta dell'host e notifica le modifiche", () => {
    const onOpenChange = vi.fn();
    const { rerender } = render(
      <CollapsiblePanel id="p" title="Host" open={false} onOpenChange={onOpenChange}>{() => "Contenuto"}</CollapsiblePanel>,
    );
    expect(screen.queryByText("Contenuto")).not.toBeInTheDocument();
    rerender(<CollapsiblePanel id="p" title="Host" open onOpenChange={onOpenChange}>{() => "Contenuto"}</CollapsiblePanel>);
    expect(screen.getByText("Contenuto")).toBeInTheDocument();
    expect(document.getElementById("p")).toHaveAttribute("open");
    fireEvent.click(screen.getByText("Host"));
    fireEvent(document.getElementById("p")!, new Event("toggle"));
    expect(onOpenChange).toHaveBeenLastCalledWith(false);
  });

  it("mantiene semantica nativa per pannello, barra e pulsante", () => {
    const onClick = vi.fn();
    render(
      <>
        <Button variant="primary" onClick={onClick}>Continue</Button>
        <CollapsiblePanel title="More" defaultOpen>
          Additional information
        </CollapsiblePanel>
        <SafetyBar start="Status" end="Details" />
      </>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(onClick).toHaveBeenCalledOnce();
    expect(screen.getByText("Additional information")).toBeVisible();
    expect(screen.getByRole("complementary", { name: "Informazioni di sicurezza" })).toBeInTheDocument();
  });
});
