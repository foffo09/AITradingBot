import { act, render, screen } from "@testing-library/react";
import { it, expect, vi } from "vitest";
import MarketChart from "./MarketChart";
const stub = vi.hoisted(() => ({
  move: undefined as
    | ((event: {
        seriesData: Map<unknown, { time: number; close: number }>;
      }) => void)
    | undefined,
  createChart: vi.fn(),
  panes: [{ setHeight: vi.fn() }, { setHeight: vi.fn() }],
  candle: { setData: vi.fn(), createPriceLine: vi.fn() },
}));
vi.mock("lightweight-charts", () => ({
  ColorType: { Solid: "solid" },
  CandlestickSeries: "candles",
  HistogramSeries: "volume",
  LineSeries: "line",
  createChart: (...args: unknown[]) => {
    stub.createChart(...args);
    return {
      addSeries: () => stub.candle,
      panes: () => stub.panes,
      timeScale: () => ({
        fitContent() {},
        getVisibleLogicalRange: () => null,
        setVisibleLogicalRange() {},
      }),
      subscribeCrosshairMove: (callback: typeof stub.move) => {
        stub.move = callback;
      },
      remove() {},
    };
  },
}));
const bar = {
  time: 1700000000,
  open: 101,
  high: 105,
  low: 99,
  close: 102,
  volume: 500,
};
it("non conserva OHLC del crosshair dopo indisponibilità o cambio contesto", () => {
  const { rerender } = render(
    <MarketChart bars={[bar]} identity="demo/AAPL/1Day" theme="dark" />,
  );
  act(() =>
    stub.move?.({
      seriesData: new Map([
        [stub.candle, { time: bar.time, close: bar.close }],
      ]),
    }),
  );
  rerender(<MarketChart bars={[]} identity="paper/AAPL/1Day" theme="dark" />);
  expect(screen.queryByText("101")).not.toBeInTheDocument();
  expect(screen.queryByText("102")).not.toBeInTheDocument();
  expect(screen.getAllByText("N/D")).toHaveLength(5);
  rerender(
    <MarketChart
      bars={[{ ...bar, open: 201, high: 205, low: 199, close: 202 }]}
      identity="simulation/AAPL/1Day"
      theme="dark"
    />,
  );
  expect(screen.getByText("201")).toBeInTheDocument();
  expect(screen.queryByText("101")).not.toBeInTheDocument();
});
it("rilegge il valore del crosshair dalle barre aggiornate", () => {
  const { rerender } = render(
    <MarketChart bars={[bar]} identity="demo/AAPL/1Day" theme="dark" />,
  );
  act(() =>
    stub.move?.({
      seriesData: new Map([
        [stub.candle, { time: bar.time, close: bar.close }],
      ]),
    }),
  );
  rerender(
    <MarketChart
      bars={[{ ...bar, close: 103 }]}
      identity="demo/AAPL/1Day"
      theme="dark"
    />,
  );
  expect(screen.getByText("103")).toBeInTheDocument();
  expect(screen.queryByText("102")).not.toBeInTheDocument();
});

it('mostra e disattiva le serie ricevute dal backend senza ricalcolarle', async () => {
  const {default: userEvent} = await import('@testing-library/user-event');
  render(<MarketChart bars={[bar]} identity="demo/AAPL/1Day" theme="dark" indicators={[{id:'sma10',label:'SMA 10',pane:'price',unit:'USD',method:'SMA',parameters:{window:10},points:[{time:bar.time,value:101.25}]}]} />);
  const toggle = screen.getByRole('checkbox',{name:/SMA 10/});
  expect(toggle).not.toBeChecked();
  await userEvent.click(toggle);
  expect(stub.candle.setData).toHaveBeenCalledWith([{time:bar.time,value:101.25}]);
  expect(toggle).toBeChecked();
  await userEvent.click(toggle);
  expect(toggle).not.toBeChecked();
});

it("usa la valuta prezzo dichiarata per indicatori prezzo senza unità specificata", () => {
  render(
    <MarketChart
      bars={[bar]}
      identity="mt5/XAUUSD/1Day"
      theme="dark"
      priceUnit="GBP"
      indicators={[
        {id:"sma10",label:"SMA 10",pane:"price",unit:"N/D",method:"SMA",parameters:{window:10},points:[]},
        {id:"rsi14",label:"RSI 14",pane:"rsi",unit:"index",method:"EWM",parameters:{window:14},points:[]},
      ]}
    />,
  );

  expect(screen.getByRole("checkbox", { name: /SMA 10 · SMA · GBP/ })).toBeInTheDocument();
  expect(screen.getByRole("checkbox", { name: /RSI 14 · EWM · index/ })).toBeInTheDocument();
});

it("mantiene il riquadro fisso e nasconde barre obsolete in caricamento o timeout", () => {
  stub.createChart.mockClear();
  const { container, rerender } = render(
    <MarketChart
      bars={[bar]}
      identity="mt5/XAUUSD/1Day"
      theme="dark"
      loading
    />,
  );
  const frame = container.querySelector(".chart-frame");

  expect(frame).toHaveStyle({ height: "390px" });
  expect(screen.getByRole("status")).toHaveTextContent("Caricamento delle candele");
  expect(screen.queryByText("102")).not.toBeInTheDocument();
  expect(stub.createChart).not.toHaveBeenCalled();

  rerender(
    <MarketChart
      bars={[bar]}
      identity="mt5/XAUUSD/1Day"
      theme="dark"
      unavailableReason="Timeout del servizio locale."
    />,
  );

  expect(frame).toHaveStyle({ height: "390px" });
  expect(screen.getByRole("alert")).toHaveTextContent("Dati non disponibili: Timeout del servizio locale.");
  expect(screen.queryByText("102")).not.toBeInTheDocument();
  expect(stub.createChart).not.toHaveBeenCalled();
});

it("disegna ingresso, stop e target teorici solo se la proposta è passata", () => {
  stub.candle.createPriceLine.mockClear();
  const { rerender } = render(<MarketChart bars={[bar]} identity="demo/AAPL/1Day" theme="dark" />);
  expect(stub.candle.createPriceLine).not.toHaveBeenCalled();
  rerender(<MarketChart bars={[bar]} identity="demo/AAPL/1Day" theme="dark"
    levels={{ side: "BUY", entry: 102, stop_loss: 99.5, take_profit: Number.NaN }} />);
  const titles = stub.candle.createPriceLine.mock.calls.map(([line]) => line.title);
  expect(titles).toEqual(["Proposta BUY · ingresso", "Stop loss teorico"]);
});

it.each([
  ["M1", "1Min"],
  ["M5", "5Min"],
  ["M15", "15Min"],
  ["M30", "30Min"],
  ["H1", "1Hour"],
  ["H4", "4Hour"],
  ["D1", "1Day"],
  ["W1", "1Week"],
  ["MN1", "1Month"],
] as const)(
  "mantiene dimensioni e auto-size del grafico su %s",
  (_label, timeframe) => {
    stub.createChart.mockClear();
    stub.panes.forEach((pane) => pane.setHeight.mockClear());
    const { container, unmount } = render(
      <MarketChart
        bars={[bar]}
        identity={`demo/AAPL/${timeframe}`}
        theme="dark"
      />,
    );

    expect(stub.createChart).toHaveBeenCalledTimes(1);
    expect(stub.createChart.mock.calls[0]?.[1]).toMatchObject({
      height: 390,
      autoSize: true,
    });
    expect(container.querySelector(".chart-frame")).toHaveStyle({ height: "390px" });
    expect(stub.panes[0].setHeight).toHaveBeenLastCalledWith(290);
    expect(stub.panes[1].setHeight).toHaveBeenLastCalledWith(100);
    unmount();
  },
);
