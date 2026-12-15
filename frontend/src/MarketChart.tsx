import { useEffect, useRef, useState } from "react";
import {
  CandlestickSeries,
  ColorType,
  createChart,
  HistogramSeries,
  LineSeries,
  type IChartApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { Bar, Indicator } from "./api";
import { instant, number, price, priceDigits } from "./format";

const CHART_HEIGHT = 390;
const EMPTY_BARS: Bar[] = [];

// shortcut: exponent notation (e.g. 1.5e-7) counts only mantissa decimals; fine while MT5/demo declare digits.
const decimals = (value: number) => {
  const [, fraction = ""] = String(value).split("e")[0].split(".");
  return Number.isFinite(value) ? fraction.length : 0;
};
const EMPTY_INDICATORS: Indicator[] = [];
export default function MarketChart({
  bars,
  identity,
  theme,
  priceUnit = "USD",
  priceDigits: declaredDigits = null,
  volumeUnit = "unità",
  indicators = EMPTY_INDICATORS,
  levels = null,
  loading = false,
  loadingMessage,
  unavailableReason = null,
}: {
  /** Theoretical proposal levels (never an order); omitted when the proposal is not actionable. */
  levels?: { side: string; entry: unknown; stop_loss: unknown; take_profit: unknown } | null;
  bars: Bar[];
  indicators?: Indicator[];
  identity: string;
  theme: string;
  priceUnit?: string;
  priceDigits?: unknown;
  volumeUnit?: string;
  loading?: boolean;
  loadingMessage?: string;
  unavailableReason?: string | null;
}) {
  const visibleBars = loading || unavailableReason ? EMPTY_BARS : bars;
  const host = useRef<HTMLDivElement>(null),
    chart = useRef<IChartApi | null>(null),
    ranges = useRef(new Map<string, { from: number; to: number }>());
  const [hover, setHover] = useState<{ identity: string; time: number } | null>(
    null,
  );
  const [enabled, setEnabled] = useState<string[]>([]);
  // Declared instrument precision; otherwise the decimals actually present in the closes (max 8).
  const digits = priceDigits(declaredDigits) ?? Math.min(8, Math.max(0, ...visibleBars.map((b) => decimals(b.close))));
  useEffect(() => {
    if (!host.current || !visibleBars.length) return;
    const light = theme === "light";
    const c = createChart(host.current, {
      height: CHART_HEIGHT,
      autoSize: true,
      layout: {
        background: {
          type: ColorType.Solid,
          color: light ? "#ffffff" : "#121a29",
        },
        textColor: light ? "#43516b" : "#8997af",
        attributionLogo: true,
      },
      grid: {
        vertLines: { color: light ? "#edf0f5" : "#1b2638" },
        horzLines: { color: light ? "#edf0f5" : "#1b2638" },
      },
      rightPriceScale: { borderColor: "#29354a" },
      timeScale: { timeVisible: true, borderColor: "#29354a" },
      crosshair: { mode: 0 },
    });
    chart.current = c;
    const candle = c.addSeries(CandlestickSeries, {
      priceFormat: { type: "price", precision: digits, minMove: 10 ** -digits },
      upColor: "#35c6a4",
      downColor: "#f3778d",
      wickUpColor: "#35c6a4",
      wickDownColor: "#f3778d",
      borderVisible: false,
    });
    candle.setData(visibleBars.map((b) => ({ ...b, time: b.time as UTCTimestamp })));
    if (levels) {
      for (const [key, title, color] of [["entry", `Proposta ${levels.side} · ingresso`, "#60a5fa"], ["stop_loss", "Stop loss teorico", "#f3778d"], ["take_profit", "Take profit teorico", "#35c6a4"]] as const) {
        const value = levels[key];
        if (typeof value === "number" && Number.isFinite(value) && value > 0)
          candle.createPriceLine({ price: value, color, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title });
      }
    }
    const volume = c.addSeries(
      HistogramSeries,
      { priceFormat: { type: "volume" } },
      1,
    );
    volume.setData(
      visibleBars.map((b) => ({
        time: b.time as UTCTimestamp,
        value: b.volume,
        color: b.close >= b.open ? "#35c6a46b" : "#f3778d6b",
      })),
    );
    // Price overlays share pane 0 (volume is pane 1); each enabled oscillator group gets the next free pane.
    const paneIndex = new Map<string, number>([["price", 0]]);
    for (const [index, indicator] of indicators.entries()) {
      if (!enabled.includes(indicator.id)) continue;
      if (!paneIndex.has(indicator.pane)) paneIndex.set(indicator.pane, paneIndex.size + 1);
      const line = c.addSeries(LineSeries, { color: ["#a78bfa", "#60a5fa", "#f6c85f", "#fa9fb5", "#8dd3c7", "#b3a2cf"][index % 6], lineWidth: 2, title: indicator.label }, paneIndex.get(indicator.pane));
      line.setData(indicator.points.map(p => p.value === null ? {time:p.time as UTCTimestamp} : {time:p.time as UTCTimestamp,value:p.value}));
    }
    for (const pane of c.panes().slice(2)) pane.setHeight(100);
    c.panes()[0]?.setHeight(290);
    c.panes()[1]?.setHeight(100);
    const rangeCache = ranges.current;
    const saved = rangeCache.get(identity);
    if (saved) c.timeScale().setVisibleLogicalRange(saved);
    else c.timeScale().fitContent();
    c.subscribeCrosshairMove((p) => {
      const point = p.seriesData.get(candle);
      setHover(
        point && "close" in point
          ? { identity, time: Number(point.time) }
          : null,
      );
    });
    return () => {
      const range = c.timeScale().getVisibleLogicalRange();
      if (range) rangeCache.set(identity, range);
      c.remove();
      chart.current = null;
    };
  }, [visibleBars, identity, theme, indicators, enabled, digits, levels]);
  const current =
    (hover?.identity === identity
      ? visibleBars.find((bar) => bar.time === hover.time)
      : undefined) ?? visibleBars.at(-1);
  const zoom = (factor: number) => {
    const scale = chart.current?.timeScale(),
      range = scale?.getVisibleLogicalRange();
    if (scale && range) {
      const middle = (range.from + range.to) / 2,
        width = ((range.to - range.from) * factor) / 2;
      scale.setVisibleLogicalRange({
        from: middle - width,
        to: middle + width,
      });
    }
  };
  const chartMessage = loading
    ? loadingMessage ?? "Caricamento delle candele in corso. Nessuna candela viene inventata."
    : unavailableReason
      ? `Dati non disponibili: ${unavailableReason}`
      : visibleBars.length
        ? null
        : "Nessuna barra disponibile. Nessun grafico sintetico di fallback.";
  const visibleChartMessage = chartMessage || null;
  const chartMessageRole = loading ? "status" : unavailableReason ? "alert" : "status";
  const indicatorUnit = (indicator: Indicator) => {
    const declared = indicator.unit.trim();
    if (declared && declared !== "N/D") return declared;
    return indicator.pane === "price" ||
      indicator.pane === "macd" ||
      indicator.pane === "atr"
      ? priceUnit
      : "N/D";
  };
  return (
    <div className="chart-section">
      <fieldset className="chart-toolbar"><legend>Indicatori Python · solo analisi</legend>
        {indicators.map(i => <label key={i.id}><input type="checkbox" checked={enabled.includes(i.id)} onChange={e=>setEnabled(current=>e.target.checked ? [...current,i.id] : current.filter(id=>id!==i.id))}/>{i.label} · {i.method} · {indicatorUnit(i)}</label>)}
        {!indicators.length && <span>Indicatori N/D</span>}
      </fieldset>
      <div className="chart-toolbar">
        <div className="ohlc" aria-live="off">
          <span>
            O <b>{price(current?.open, digits)}</b>
          </span>
          <span>
            H <b>{price(current?.high, digits)}</b>
          </span>
          <span>
            L <b>{price(current?.low, digits)}</b>
          </span>
          <span>
            C <b>{price(current?.close, digits)}</b>
          </span>
          <span>
            Vol <b>{number(current?.volume)}</b>
          </span>
        </div>
        <div className="button-group">
          <button
            onClick={() => zoom(0.7)}
            disabled={!visibleBars.length}
            aria-label="Ingrandisci grafico"
          >
            ＋
          </button>
          <button
            onClick={() => zoom(1.4)}
            disabled={!visibleBars.length}
            aria-label="Riduci grafico"
          >
            −
          </button>
          <button
            onClick={() => chart.current?.timeScale().fitContent()}
            disabled={!visibleBars.length}
          >
            Adatta
          </button>
        </div>
      </div>
      <div className="chart-frame" style={{ height: CHART_HEIGHT }}>
        <div
          ref={host}
          className="chart"
          role="img"
          aria-hidden={visibleChartMessage ? true : undefined}
          aria-label={`Candlestick e volume. Ultima barra ${instant(current?.time)}. Prezzi ${priceUnit}; volume ${volumeUnit}. Zoom con rotella e trascinamento.`}
        />
        {visibleChartMessage && <p className="chart-state" role={chartMessageRole}>{visibleChartMessage}</p>}
      </div>
      <div className="chart-foot">
        <span>
          Prezzi {priceUnit} · Volume in {volumeUnit} · Trascina per navigare
        </span>
        <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">
          Grafici TradingView Lightweight Charts™
        </a>
      </div>
    </div>
  );
}
