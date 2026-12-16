import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  api,
  pendingTrade,
  restorePendingTrade,
  type Context,
  type State,
  type Market,
  type Proposal,
  type Instrument,
  type Backtest,
  type RecordData,
  type BacktestStrategy,
  type Preferences,
  type WalkForward,
  type SystemStatus,
  type Mt5Diagnostics,
} from "./api";
import { instant, money, number, text, price } from "./format";
import MarketChart from "./MarketChart";
import {
  Button,
  CollapsiblePanel,
  DataTable as DesignDataTable,
  MetricCard,
  SafetyBar,
  Sidebar,
  StatusBadge,
  type DataTableColumn,
  type SidebarItem,
} from "./design-system";
const contexts: Record<Context, string> = {
  demo: "Demo",
  simulation: "Simulazione",
  paper: "Alpaca Paper",
  mt5: "MetaTrader 5",
};
// V1.1: one page; the sidebar only scrolls to a section (and opens its panel when the section is collapsed).
const sections = [
  { id: "conto", label: "Conto", icon: "◈" },
  { id: "grafico", label: "Grafico", icon: "⌁" },
  { id: "segnali", label: "Segnali", icon: "↗" },
  { id: "rischio", label: "Rischio", icon: "▣" },
  { id: "backtest", label: "Backtest", icon: "▥", panel: "pannello-backtest" },
  { id: "stato", label: "Stato", icon: "◉" },
] as const;
type Section = (typeof sections)[number]["id"];
function saved(key: string, fallback: string) {
  try {
    return localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
}
function persist(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* Le preferenze restano attive nella sessione se lo storage è bloccato. */
  }
}
// MT5 stamps times with the server clock: show the measured offset and the PC clock skew left after correction.
function serverClock(clock: unknown): string {
  if (!clock || typeof clock !== "object") return "";
  const c = clock as RecordData;
  if (typeof c.offset_s !== "number" || typeof c.residual_s !== "number") return "";
  const hours = c.offset_s / 3600;
  const zone = `UTC${hours >= 0 ? "+" : ""}${number(hours)}`;
  if (c.verified === false) {
    const when = typeof c.measured_at === "string" ? new Date(c.measured_at).toLocaleString("it-IT") : "N/D";
    return ` Ora server MT5: ${zone} NON VERIFICATA (ultima misura dai tick: ${when}; nessun tick ora, mercato chiuso). Candele mostrate con quell'offset, segnali bloccati.`;
  }
  return ` Ora server MT5: ${zone} (misurata dai tick, convertita in UTC) · scarto orologio PC ${c.residual_s >= 0 ? "+" : ""}${number(c.residual_s)} s.`
    + " Le candele precedenti a un cambio d'ora legale del server possono risultare spostate di un'ora.";
}
function ErrorNote({ children }: { children: ReactNode }) {
  return (
    <p className="notice error" role="alert">
      {children}
    </p>
  );
}
function Metric({
  label,
  value,
  unit,
  currency,
  caption,
  missingReason = "valore assente o non valido nel dato ricevuto",
}: {
  label: string;
  value: unknown;
  unit?: string;
  /** Account currency (ISO code): amounts are formatted as money, never converted. */
  currency?: string;
  caption?: string;
  missingReason?: string;
}) {
  const formattedValue =
    currency === undefined ? number(value, unit) : money(value, currency);
  return (
    <MetricCard
      label={label}
      value={formattedValue}
      description={
        formattedValue === "N/D" && missingReason
          ? `N/D · ${missingReason}${caption ? ` · ${caption}` : ""}`
          : caption ?? "Fonte: snapshot del contesto"
      }
    />
  );
}
const columnAliases: Record<string, string[]> = {
  qty: ["quantity", "volume", "volume_initial"],
  avg_entry_price: ["average_entry", "price_open"],
  current_price: ["market_price", "price_current"],
  unrealized_pl: ["profit"],
  side: ["direction"],
  entry_fee_alloc: ["entry_fee"],
};
function DataTable({
  rows,
  columns,
  empty,
  label,
}: {
  rows: RecordData[] | undefined;
  columns: [string, string][];
  empty: string;
  label?: string;
}) {
  const designColumns: DataTableColumn<RecordData>[] = columns.map(
    ([key, header]) => ({
      key,
      header,
      render: (row) =>
        /timestamp|_at$/.test(key)
          ? instant(row[key])
          : text(
              row[key] ??
                columnAliases[key]
                  ?.map((alias) => row[alias])
                  .find((value) => value !== null && value !== undefined),
            ),
    }),
  );

  return (
    <DesignDataTable
      label={label ?? columns.map(([, header]) => header).join(" · ")}
      rows={rows}
      columns={designColumns}
      getRowKey={(row, index) =>
        typeof row.id === "string" || typeof row.id === "number"
          ? String(row.id)
          : String(index)
      }
      emptyMessage={empty}
      unavailableMessage="N/D · Snapshot non disponibile."
    />
  );
}
function ProposalPanel({
  proposal,
  error,
}: {
  proposal: Proposal | null;
  error?: string;
}) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const expiry = typeof proposal?.expires_at === "string" ? Date.parse(proposal.expires_at) : NaN;
  const actionable = proposal?.direction === "BUY" || proposal?.direction === "SELL";
  const expired = actionable && (!Number.isFinite(expiry) || expiry <= now);
  const blocked =
    !proposal || proposal.validation_state === "NO_TRADE" || expired;
  return (
    <section className="panel signal-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Motore strategico</span>
          <h2>Proposta analitica</h2>
        </div>
        <span
          className={`badge ${blocked ? "muted" : proposal.direction === "BUY" ? "positive" : "warning"}`}
        >
          {blocked ? "NO_TRADE" : proposal.direction}
        </span>
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      <p className="signal-reason">
        {expired
          ? "Proposta scaduta: richiedi un aggiornamento."
          : (proposal?.reason ?? "In attesa di dati verificabili dal motore.")}
      </p>
      <dl className="levels">
        {[
          ["entry", "Ingresso · USD"],
          ["take_profit", "Take profit · USD"],
          ["stop_loss", "Stop loss · USD"],
          ["reward_risk", "Rendimento / rischio"],
          ["quantity", "Quantità teorica"],
        ].map(([key, label]) => (
          <div key={key}>
            <dt>{label}</dt>
            <dd>{number(blocked ? null : proposal?.[key])}</dd>
          </div>
        ))}
      </dl>
      <div className="metadata">
        <span>
          Validazione <b>{text(proposal?.validation_state)}</b>
        </span>
        <span>
          Generata <b>{instant(proposal?.timestamp)}</b>
        </span>
        <span>
          Scadenza <b>{instant(proposal?.expires_at)}</b>
        </span>
        <span>
          ID <b>{text(proposal?.signal_id)}</b>
        </span>
        <span>
          Fonte <b>{sourceOf(proposal?.provenance ?? proposal)}</b>
        </span>
      </div>
      <p className="notice">
        Una proposta non è un ordine. BUY e SELL non autorizzano un invio.
        Regole non calibrate, nessuna probabilità di successo.
      </p>
    </section>
  );
}
function sourceOf(value: unknown) {
  if (value && typeof value === "object") {
    const p = value as RecordData;
    const bars = p.bars as RecordData | undefined;
    return text(p.source ?? p.data_source ?? bars?.source);
  }
  return "N/D";
}
function Equity({
  points,
  unit,
}: {
  points: Backtest["equity"];
  unit: string;
}) {
  if (points.length < 2)
    return <p className="empty">Curva equity N/D · Campione insufficiente.</p>;
  const values = points.map((p) => p.value),
    min = Math.min(...values),
    max = Math.max(...values),
    span = max - min || 1;
  return (
    <figure className="equity-figure">
      <svg
        viewBox="0 0 800 160"
        role="img"
        aria-label={`Equity del backtest, da ${number(values[0], unit)} a ${number(values.at(-1), unit)}`}
      >
        <polyline
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          points={points
            .map(
              (p, i) =>
                `${(i / (points.length - 1)) * 800},${145 - ((p.value - min) / span) * 130}`,
            )
            .join(" ")}
        />
      </svg>
      <figcaption>
        {instant(points[0].time)} → {instant(points.at(-1)?.time)} · Equity
        teorica {unit} · min {number(min)} / max {number(max)}
      </figcaption>
    </figure>
  );
}
// Backtest-only strategies: defaults and bounds mirror src/strategy/indicator_strategies.py (the backend re-validates).
const STRATEGY_FORMS: Record<Exclude<BacktestStrategy, "sma">, {label: string; rule: string; fields: [string, string, number, number, number, number][]}> = {
  rsi: {label: "RSI mean reversion", rule: "Entra quando l'RSI risale sopra la soglia di ipervenduto; esce sopra l'ipercomprato.",
    fields: [["window", "Periodo RSI", 14, 2, 100, 1], ["oversold", "Ipervenduto", 30, 1, 49, 1], ["overbought", "Ipercomprato", 70, 51, 99, 1]]},
  macd: {label: "MACD crossover", rule: "Entra quando il MACD incrocia sopra la linea di segnale; esce all'incrocio opposto.",
    fields: [["fast", "EMA veloce", 12, 2, 100, 1], ["slow", "EMA lenta", 26, 3, 200, 1], ["signal", "Segnale", 9, 2, 100, 1]]},
  bollinger: {label: "Bollinger mean reversion", rule: "Entra quando la chiusura rientra sopra la banda inferiore; esce alla media.",
    fields: [["window", "Periodo", 20, 5, 200, 1], ["width", "Deviazioni", 2, 0.5, 4, 0.1]]},
  breakout: {label: "Breakout supporti/resistenze", rule: "Entra sopra il massimo delle N barre precedenti; esce sotto il minimo delle M barre.",
    fields: [["window", "Barre resistenza", 20, 5, 200, 1], ["exit_window", "Barre supporto", 10, 2, 200, 1]]},
};
function Backtesting({
  context,
  symbol,
}: {
  context: Context;
  symbol: string;
}) {
  const [strategy, setStrategy] = useState<BacktestStrategy>("sma"),
    [params, setParams] = useState<Record<string, number>>({});
  const [short, setShort] = useState(10),
    [long, setLong] = useState(30),
    [result, setResult] = useState<Backtest | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const moneyUnit = context === "mt5" ? "valuta strumento N/D" : "USD";
  async function run(e: FormEvent) {
    e.preventDefault();
    setError("");
    setResult(null);
    if (strategy === "sma" && short >= long) {
      setError("La finestra breve deve essere inferiore alla finestra lunga.");
      return;
    }
    setBusy(true);
    try {
      setResult(await api.backtest(context, symbol, short, long, strategy, params));
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">Laboratorio storico</span>
            <h2>Backtesting · {symbol}</h2>
          </div>
          <span className="badge muted">Capitale separato</span>
        </div>
        <p>
          Calcolo nel motore esistente sui dati del contesto selezionato. Costi
          e metriche provengono dal backend; nessun ordine viene inviato.
          Intervallo del backtest: 1 giorno. Singolo campione storico; OOS non eseguito. Solo posizioni long;
          il segnale si decide sulla chiusura e si esegue all'apertura della barra successiva.
        </p>
        {strategy !== "sma" && <p className="notice">{STRATEGY_FORMS[strategy].rule} Strategia solo per backtest:
          non genera proposte operative.</p>}
        <form onSubmit={run} className="inline-form">
          <label>
            Strategia
            <select aria-label="Strategia" value={strategy} onChange={(e) => {
              const next = e.target.value as BacktestStrategy;
              setStrategy(next);
              setResult(null);
              setParams(next === "sma" ? {} : Object.fromEntries(STRATEGY_FORMS[next].fields.map(([key, , value]) => [key, value])));
            }}>
              <option value="sma">SMA crossover</option>
              {Object.entries(STRATEGY_FORMS).map(([key, form]) => <option key={key} value={key}>{form.label}</option>)}
            </select>
          </label>
          {strategy !== "sma" && STRATEGY_FORMS[strategy].fields.map(([key, label, , min, max, step]) => (
            <label key={key}>
              {label}
              <input type="number" min={min} max={max} step={step} required value={params[key] ?? ""}
                onChange={(e) => setParams({...params, [key]: Number(e.target.value)})} />
            </label>
          ))}
          {strategy === "sma" && <>
          <label>
            Finestra breve
            <input
              type="number"
              min="1"
              max="198"
              required
              value={short}
              onChange={(e) => setShort(Number(e.target.value))}
            />
          </label>
          <label>
            Finestra lunga
            <input
              type="number"
              min="2"
              max="199"
              required
              value={long}
              onChange={(e) => setLong(Number(e.target.value))}
            />
          </label>
          </>}
          <button className="primary" disabled={busy}>
            {busy ? "Calcolo in corso…" : "Esegui backtest"}
          </button>
        </form>
        {error && <ErrorNote>{error}</ErrorNote>}
      </section>
      {result && (
        <section className="panel">
          <div className="panel-heading">
            <h2>Risultato del motore</h2>
            <span className="badge muted">Fonte: {result.source}</span>
          </div>
          <div className="metrics">
            <Metric
              label="Rendimento storico"
              value={result.metrics.return_pct}
              unit="%"
              caption="Backtest · dato del motore"
            />
            <Metric
              label="Drawdown massimo"
              value={result.metrics.max_drawdown_pct}
              unit="%"
              caption="Backtest · dato del motore"
            />
            <Metric
              label="Operazioni chiuse"
              value={result.metrics.total_trades}
              caption="Backtest · dato del motore"
            />
            <Metric
              label="Costi totali"
              value={result.metrics.total_transaction_costs}
              unit={moneyUnit}
              caption="Backtest · dato del motore"
            />
          </div>
          <Equity points={result.equity} unit={moneyUnit} />
          <DataTable
            rows={result.trades}
            columns={tradeColumns(moneyUnit)}
            empty="Il motore non ha prodotto operazioni chiuse."
          />
          <p className="notice">
            Il risultato storico, anche su dati sintetici, non dimostra
            redditività futura o idoneità operativa.
          </p>
        </section>
      )}
    </>
  );
}
const tradeColumns = (currency: string): [string, string][] => [
  ["symbol", "Strumento"],
  ["side", "Lato"],
  ["quantity", "Quantità"],
  ["entry_price", `Ingresso · ${currency}`],
  ["exit_price", `Uscita · ${currency}`],
  ["net_pnl", `P/L netto · ${currency}`],
  ["entry_fee_alloc", `Fee ingresso · ${currency}`],
  ["exit_fee", `Fee uscita · ${currency}`],
  ["closed_at", "Chiusura · UTC"],
];
function message(error: unknown) {
  return error instanceof Error ? error.message : "Operazione non riuscita.";
}
function connectionMessage(reason: string | undefined) {
  if (reason === "Windows terminal read-only; account observation is not a broker timestamp.") {
    return "Lettura del conto dal terminale Windows in sola lettura; non certifica l'orario del broker.";
  }
  return reason;
}
function mt5SignalMessage(reason: string) {
  const match = /^(\d+) of (\d+) strategies signal on the last closed bar; analysis only, no order is sent\.$/.exec(reason);
  if (!match) return reason;
  const count = Number(match[1]);
  const total = Number(match[2]);
  return count === 1
    ? `1 strategia su ${total} ha generato un segnale sull'ultima candela chiusa; solo analisi, nessun ordine inviato.`
    : `${count} strategie su ${total} hanno generato un segnale sull'ultima candela chiusa; solo analisi, nessun ordine inviato.`;
}
function LocalLedger({
  context,
  symbol,
  state,
  onChanged,
}: {
  context: Context;
  symbol: string;
  state: State | null;
  onChanged: () => void;
}) {
  const [capital, setCapital] = useState("10000"),
    [quantity, setQuantity] = useState("1"),
    [side, setSide] = useState("buy"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [pending, setPending] = useState(() => pendingTrade(context));
  useEffect(() => {
    if (context !== "demo" && context !== "simulation") return;
    const controller = new AbortController();
    restorePendingTrade(context, controller.signal)
      .then(() => setPending(pendingTrade(context)))
      .catch(() => { /* Unreachable service: the existing error banner already reports it. */ });
    return () => controller.abort();
  }, [context]);
  if (context === "paper" || context === "mt5")
    return (
      <p className="notice">
        Le operazioni Paper e MT5 sono in sola lettura. Nessun invio è
        disponibile da questo terminale.
      </p>
    );
  async function act(e: FormEvent, kind: "account" | "trade") {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      if (kind === "account") await api.account(context, Number(capital));
      else await api.trade(context, pending?.symbol ?? symbol, pending?.side ?? side, pending?.quantity ?? Number(quantity));
      setNotice(
        kind === "account"
          ? "Conto virtuale disponibile. Il conto esistente non è stato azzerato."
          : "Registrazione virtuale completata nel ledger del contesto.",
      );
      onChanged();
    } catch (e) {
      setError(message(e));
    } finally {
      setPending(pendingTrade(context));
      setBusy(false);
    }
  }
  return (
    <section className="panel">
      <h2>Ledger virtuale · {contexts[context]}</h2>
      <p>
        Solo capitale fittizio e dati sintetici dichiarati. Demo e Simulazione
        conservano conti separati. Dopo un riavvio verifica lo storico prima di creare una nuova richiesta; la memoria delle richieste dipende dall’origine locale (anche dalla porta).
      </p>
      {pending && <p className="notice">Registrazione con esito incerto: {pending.symbol} · {pending.side} · quantità {number(pending.quantity)}. Riprovando si conserva lo stesso identificativo; verifica anche lo storico.</p>}
      {state === null ? (
        <p className="notice">
          Stato del conto non disponibile: nessuna operazione è possibile finché il servizio locale non risponde.
        </p>
      ) : !state.account ? (
        <form className="inline-form" onSubmit={(e) => void act(e, "account")}>
          <label>
            Capitale iniziale · USD
            <input
              type="number"
              min="1"
              step="0.01"
              required
              value={capital}
              onChange={(e) => setCapital(e.target.value)}
            />
          </label>
          <button className="primary" disabled={busy}>
            Crea conto virtuale
          </button>
        </form>
      ) : (
        <form className="inline-form" onSubmit={(e) => void act(e, "trade")}>
          <label>
            Strumento
            <input readOnly value={pending?.symbol ?? symbol} />
          </label>
          <label>
            Lato
            <select disabled={!!pending} value={pending?.side ?? side} onChange={(e) => setSide(e.target.value)}>
              <option value="buy">Acquisto virtuale</option>
              <option value="sell">Vendita virtuale</option>
            </select>
          </label>
          <label>
            Quantità
            <input
              type="number"
              min="0.000001"
              step="any"
              required
              disabled={!!pending}
              value={pending?.quantity ?? quantity}
              onChange={(e) => setQuantity(e.target.value)}
            />
          </label>
          <button className="primary" disabled={busy}>
            {pending ? "Riprova registrazione incerta" : "Registra operazione virtuale"}
          </button>
        </form>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}
      {notice && state !== null && (
        <p role="status" className="notice">
          {notice}
        </p>
      )}
    </section>
  );
}
function Mt5DiagnosticsPanel({ diagnostics }: { diagnostics: Mt5Diagnostics }) {
  const worker = diagnostics.worker;
  const rows: [string, string][] = [
    ["Stato", diagnostics.state],
    ["Fase", diagnostics.phase ?? "N/D"],
    ["Motivo", diagnostics.reason],
    ["Errore MT5", diagnostics.mt5_error ? `${diagnostics.mt5_error[0]} · ${diagnostics.mt5_error[1]}` : "N/D"],
    ["Tipo di errore", diagnostics.error_type ?? "nessuno"],
    ["Worker", worker ? `PID ${worker.pid ?? "N/D"} · Python ${worker.python ?? "N/D"}` : "non avviato"],
    ["Interprete del worker", worker?.executable ?? "N/D"],
    ["Avvio worker", worker?.startup_ms == null ? "N/D" : `${worker.startup_ms} ms`],
    ["Durata fase", diagnostics.elapsed_ms == null ? "N/D" : `${diagnostics.elapsed_ms} ms`],
    ["Richiesta", diagnostics.request_id ?? "N/D"],
  ];
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Diagnostica · nessuna credenziale</span>
          <h2>Ultimo tentativo MetaTrader 5</h2>
        </div>
        <span className="badge muted">{instant(diagnostics.at)}</span>
      </div>
      <dl className="diagnostics">
        {rows.map(([label, value]) => (
          <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
        ))}
      </dl>
    </section>
  );
}
// Manual sign-in for a terminal with no account: Demo only (the backend refuses real accounts).
function Mt5Login({ disabled, onResult }: { disabled: boolean; onResult: (state: State) => void }) {
  const [login, setLogin] = useState(""), [server, setServer] = useState(""), [password, setPassword] = useState(""),
    [remember, setRemember] = useState(false), [busy, setBusy] = useState(false), [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setError("");
    try { onResult(await api.mt5Login(Number(login), server.trim(), password, remember)); }
    catch (e) { setError(message(e)); }
    finally { setPassword(""); setBusy(false); }
  }
  return (
    <details className="collapsible">
      <summary>Accesso manuale (solo conto Demo)</summary>
      <form onSubmit={(event) => void submit(event)} className="login-form">
        <p className="notice">Da usare solo se MetaTrader 5 è aperto senza un conto attivo. Inserisci solo credenziali Demo: il tipo di conto si
          conosce solo dopo l'accesso, quindi con un conto reale il terminale resta collegato a quel conto e l'app si rifiuta di leggerlo.
          La password va solo al terminale; se scegli "Ricorda", viene salvata nel portachiavi di sistema (Gestione credenziali di Windows), mai in file o log.</p>
        <label>Numero conto<input inputMode="numeric" pattern="[0-9]{1,19}" required value={login} onChange={(e) => setLogin(e.target.value)} /></label>
        <label>Server<input required maxLength={64} value={server} onChange={(e) => setServer(e.target.value)} placeholder="es. TenTrade-Server" /></label>
        <label>Password<input type="password" autoComplete="current-password" maxLength={128} value={password} onChange={(e) => setPassword(e.target.value)}
          placeholder="vuota = usa quella salvata" /></label>
        <label className="inline"><input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} /> Ricorda nel portachiavi di sistema</label>
        <button className="secondary" type="submit" disabled={disabled || busy}>{busy ? "Accesso in corso…" : "Accedi al conto Demo"}</button>
        {error && <ErrorNote>{error}</ErrorNote>}
      </form>
    </details>
  );
}
function Connections({ onChanged, onConnected }: { onChanged: () => void; onConnected: (c: "paper" | "mt5") => void }) {
  const [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [state, setState] = useState<State | null>(null),
    [diagnostics, setDiagnostics] = useState<Mt5Diagnostics | null>(null);
  async function connect(c: "paper" | "mt5") {
    setBusy(c);
    setError("");
    setState(null);
    setDiagnostics(null);
    try {
      const result = await api.connect(c);
      setState(result);
      onChanged();
      // Show the verified broker account, not the Demo ledger that was selected before.
      if (result.connection.status === "connected") onConnected(c);
    } catch (e) {
      setError(message(e));
    } finally {
      if (c === "mt5") setDiagnostics(await api.mt5Diagnostics().catch(() => null));
      setBusy("");
    }
  }
  return (
    <>
      <div className="connection-grid">
        {(["paper", "mt5"] as const).map((c) => (
          <section className="panel" key={c}>
            <span className="eyebrow">Connettore · sola lettura</span>
            <h2>{contexts[c]}</h2>
            <p>
              {c === "paper"
                ? "Conto, posizioni e ordini del conto Alpaca Paper configurato. Solo dati reali, nessun fallback Demo."
                : "Disponibilità del bridge locale MetaTrader 5. Se assente, il backend spiega il limite di piattaforma."}
            </p>
            <p className="notice">
              {c === "paper"
                ? "Configurazione esterna al frontend. Nessuna password o chiave viene richiesta o salvata nella UI."
                : "All'avvio l'app si aggancia da sola al terminale MT5 già aperto. La password Demo serve solo per l'accesso manuale qui sotto."}
            </p>
            <button
              className="primary"
              disabled={!!busy}
              onClick={() => void connect(c)}
            >
              {busy === c ? "Verifica in corso…" : `Verifica ${contexts[c]}`}
            </button>
            {c === "mt5" && <Mt5Login disabled={!!busy} onResult={(result) => {
              setState(result); onChanged();
              if (result.connection.status === "connected") onConnected("mt5");
              void api.mt5Diagnostics().then(setDiagnostics).catch(() => null);
            }} />}
          </section>
        ))}
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      {state && (
        <p role="status" className="notice">
          {contexts[state.context]} · {state.connection.status}:{" "}
          {state.connection.reason ?? "Verifica completata dal servizio."}
        </p>
      )}
      {diagnostics && <Mt5DiagnosticsPanel diagnostics={diagnostics} />}
    </>
  );
}
function Mt5Risk({ symbol, interval }: { symbol: string; interval: string }) {
  const [risk, setRisk] = useState<Awaited<ReturnType<typeof api.mt5Risk>> | null>(null),
    [error, setError] = useState(""), [busy, setBusy] = useState(false);
  async function check() {
    setBusy(true); setError(""); setRisk(null);
    try { setRisk(await api.mt5Risk(symbol, interval)); } catch (e) { setError(message(e)); } finally { setBusy(false); }
  }
  const pct = (value: unknown) => typeof value === "number" ? `${number(value * 100)}%` : "N/D";
  const currency = typeof risk?.inputs.currency === "string" ? risk.inputs.currency : "";
  return (
    <div className="risk-check">
      <p className="notice">
        Limiti dal file <code>config/risk_limits.json</code>: {pct(risk?.limits.per_trade ?? 0.01)} per operazione,
        {" "}{pct(risk?.limits.total_open ?? 0.03)} sulle posizioni aperte, {pct(risk?.limits.daily_loss ?? 0.03)} di perdita giornaliera.
        Stop loss obbligatorio (1,5 × ATR14). È un calcolo, non un ordine.
      </p>
      <button className="secondary" onClick={() => void check()} disabled={busy}>
        {busy ? "Verifica in corso…" : `Verifica rischio ${symbol}`}
      </button>
      {error && <ErrorNote>{error}</ErrorNote>}
      {risk && (
        <p role="status" className={`notice ${risk.ok ? "" : "error"}`}>
          {risk.ok ? `Lotto massimo consentito: ${number(risk.lots)}. ` : "Proposta non dimensionabile. "}
          {risk.reason} Stop: {number(risk.inputs.stop_distance)} · lotto minimo {number(risk.inputs.volume_min)} ·
          {" "}rischio aperto {number(risk.inputs.open_risk)} {currency} · perdita oggi {number(risk.inputs.loss_today)} {currency}
        </p>
      )}
    </div>
  );
}
const MT5_STATUS: Record<string, string> = {connected: "collegato", disconnected: "non collegato", unavailable: "non disponibile",
  unsupported: "solo Windows", busy: "lettura in corso"};
const STRATEGY_LABEL: Record<string, string> = {sma: "SMA 10/30", rsi: "RSI 14", macd: "MACD 12/26/9", bollinger: "Bollinger 20", breakout: "Breakout 20/10"};
const DIRECTION_LABEL = {BUY: "ACQUISTO", SELL: "VENDITA", NEUTRAL: "NEUTRO"} as const;
function Mt5Signals({ symbol, interval, auto = false }: { symbol: string; interval: string; auto?: boolean }) {
  const [data, setData] = useState<Awaited<ReturnType<typeof api.mt5Signals>> | null>(null),
    [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    setBusy(true); setError("");
    try { setData(await api.mt5Signals(symbol, interval)); } catch (e) { setData(null); setError(message(e)); } finally { setBusy(false); }
  }, [symbol, interval]);
  useEffect(() => {
    if (!auto) return;
    const timer = window.setTimeout(() => void load(), 0);  // deferred: no state change inside the effect body
    return () => window.clearTimeout(timer);
  }, [auto, load]);
  const c = data?.costs ?? {};
  return (
    <section className="panel signals-panel" aria-label="Segnali MT5">
      <span className="eyebrow">Segnali · solo analisi</span>
      <button className="secondary" onClick={() => void load()} disabled={busy}>
        {busy ? "Calcolo in corso…" : `Segnali e costi ${symbol}`}
      </button>
      {error && <ErrorNote>{error}</ErrorNote>}
      {data && (<>
        <p className="notice">
          Costi {symbol} (da MT5): spread {number(c.spread)} ({number(c.spread_points)} punti) · lotto minimo {number(c.volume_min)}
          {" "}· passo {number(c.volume_step)} · valore di un punto per lotto {number(c.point_value_per_lot)} (valuta del conto) · ATR14 {number(c.atr14)}
        </p>
        <p role="status" className={`notice ${data.status === "ready" ? "" : "error"}`}>{mt5SignalMessage(data.reason)} Solo analisi: invio ordini disabilitato.</p>
        {data.signals.length > 0 && (
          <div className="signals-table-scroll">
            <table className="compact">
              <thead><tr><th>Strategia</th><th>Segnale</th><th>Prezzo</th><th>Stop loss</th><th>Take profit</th><th>Candela chiusa</th><th>Motivo</th></tr></thead>
              <tbody>{data.signals.map((s) => (
                <tr key={s.strategy}>
                  <td>{STRATEGY_LABEL[s.strategy] ?? s.strategy}</td><td>{DIRECTION_LABEL[s.direction]}</td>
                  <td>{number(s.price)}</td><td>{number(s.stop_loss)}</td><td>{number(s.take_profit)}</td>
                  <td>{instant(s.bar_time)}</td><td>{s.reason}</td>
                </tr>))}
              </tbody>
            </table>
          </div>
        )}
      </>)}
    </section>
  );
}
function Mt5Account({ state }: { state: State | null }) {
  const account = state?.account;
  const connected = state?.connection.status === "connected";
  const currency = typeof account?.currency === "string" ? account.currency : undefined;
  const serverName =
    typeof account?.server === "string" && account.server.trim()
      ? account.server
      : null;
  const brokerName =
    typeof account?.company === "string" && account.company.trim()
      ? account.company
      : null;
  const tradeMode =
    typeof account?.trade_mode === "string" && account.trade_mode.trim()
      ? account.trade_mode
      : null;
  const isVerifiedDemo = tradeMode?.toLowerCase() === "demo";
  // EUR display value: only from the broker's own fresh EUR<ccy> rate (backend), never a guessed one.
  const conversion = account?.eur_conversion && typeof account.eur_conversion === "object" ? account.eur_conversion as RecordData : null;
  const rate = typeof conversion?.rate === "number" && conversion.rate > 0 ? conversion.rate : null;
  const inEur = (value: unknown) =>
    currency === undefined || currency === "EUR" ? "Terminale MT5"
      : rate === null || typeof conversion?.pair !== "string" ? "Controvalore EUR: N/D (nessun cambio verificato)"
        : typeof value === "number" ? `≈ ${money(value / rate, "EUR")} · ${conversion.pair} ${price(rate, 5)} · ${instant(conversion.timestamp)}` : "Controvalore EUR: N/D";
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Terminale MetaTrader 5 · sola lettura</span>
          <h2>Conto MT5</h2>
        </div>
        <span className={`badge ${connected ? "" : "muted"}`}>{connected ? "Collegato" : `Non collegato · ${state?.connection.status ?? "N/D"}`}</span>
      </div>
      {!connected && (
        <p className="notice error" role="alert">
          {state?.connection.reason ?? "Stato MT5 non disponibile."} La lettura non è riuscita: questo non significa che il conto
          non abbia posizioni o ordini.
        </p>
      )}
      <div className="metrics">
        <MetricCard
          label="Server"
          value={serverName ?? "N/D"}
          description={
            serverName
              ? "Dato restituito dal terminale MT5"
              : "N/D · server non restituito dal terminale MT5"
          }
        />
        <MetricCard
          label="Broker"
          value={brokerName ?? "N/D"}
          description={
            brokerName
              ? "Dato restituito dal terminale MT5"
              : "N/D · broker non restituito dal terminale MT5"
          }
        />
        <MetricCard
          label="Tipo conto"
          value={isVerifiedDemo ? "Demo" : "N/D"}
          description={
            isVerifiedDemo
              ? "Modalità Demo verificata dal terminale MT5"
              : tradeMode
                ? "N/D · modalità conto non verificata come Demo dal terminale MT5"
                : "N/D · modalità conto non restituita dal terminale MT5"
          }
        />
        <Metric label="Balance" value={account?.balance ?? account?.cash} currency={currency ?? ""} caption={inEur(account?.balance ?? account?.cash)} />
        <Metric label="Equity" value={account?.equity} currency={currency ?? ""} caption={inEur(account?.equity)} />
        <Metric label="Profitto" value={account?.profit} currency={currency ?? ""} caption="Posizioni aperte" />
        <Metric label="Margine" value={account?.margin} currency={currency ?? ""} caption="Terminale MT5" />
        <Metric label="Margine libero" value={account?.margin_free} currency={currency ?? ""} caption="Terminale MT5" />
        <Metric label="Livello margine" value={account?.margin_level} unit="%" caption="Terminale MT5" />
        <Metric label="Posizioni / ordini pendenti" value={connected ? (state?.positions.length ?? null) : null}
          caption={connected ? `${state?.orders.length ?? 0} ordini pendenti` : "N/D: lettura non riuscita"} />
      </div>
      <p className="notice">Valuta del conto: {currency ?? "N/D"} · aggiornato {instant(account?.updated_at)} · nessun ordine può essere inviato.</p>
    </section>
  );
}
function Automation({ context, state, onChanged }: {
  context: Context;
  state: State | null;
  onChanged: () => void;
}) {
  const [busy, setBusy] = useState(false), [error, setError] = useState("");
  const current = state?.automation;
  const local = context === "demo" || context === "simulation";
  async function command(value: "start" | "pause" | "stop" | "cycle") {
    setBusy(true);
    setError("");
    try {
      await api.automation(context, value, crypto.randomUUID());
    } catch (e) {
      setError(message(e));
    } finally {
      onChanged();
      setBusy(false);
    }
  }
  return (
    <section className="panel">
      <h2>Automazione · dry-run</h2>
      <p>Solo cicli analitici espliciti nei contesti locali. Nessun ordine broker viene inviato. Nessun ciclo periodico è avviato dal frontend.</p>
      <strong>{text(current?.state)}</strong>
      <p>{text(current?.reason)}</p>
      <div className="button-group">
        {([
          ["start", "Avvia dry-run"],
          ["pause", "Pausa dry-run"],
          ["stop", "Arresta dry-run"],
          ["cycle", "Esegui ciclo dry-run"],
        ] as const).map(([value, label]) => (
          <button key={value}
            disabled={busy || !local || !current || current.execution_enabled !== false || current.mode !== "dry-run" || !(value === "start" ? ["STOPPED", "PAUSED"].includes(current.state) : value === "stop" ? ["RUNNING", "PAUSED", "ERROR"].includes(current.state) : current.state === "RUNNING")}
            onClick={() => void command(value)}>
            {label}
          </button>
        ))}
      </div>
      {!local && <p className="notice">Automazione broker non disponibile da questo terminale.</p>}
      {error && <ErrorNote>{error}</ErrorNote>}
      <dl className="metadata">
        {[
          ["last_start", "Ultimo avvio"], ["last_stop", "Ultimo arresto"],
          ["last_cycle", "Ultimo ciclo"], ["last_error", "Ultimo errore"],
          ["reconciliation", "Riconciliazione"],
        ].map(([key, label]) => (
          <div key={key}><dt>{label}</dt>
            <dd>{key.startsWith("last_") && key !== "last_error" ? instant(current?.[key]) : text(current?.[key])}</dd>
          </div>
        ))}
      </dl>
      <div className="metrics">
        <Metric label="Proposte" value={current?.proposals} />
        <Metric label="Intenti dry-run" value={current?.intents} />
      </div>
    </section>
  );
}
function WalkForwardPanel({ context, symbol }: { context: Context; symbol: string }) {
  const [training, setTraining] = useState(""),
    [test, setTest] = useState(""),
    [result, setResult] = useState<WalkForward | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function run(e: FormEvent) {
    e.preventDefault();
    setError("");
    setResult(null);
    setBusy(true);
    try {
      setResult(await api.walkForward(context, symbol, Number(training) || undefined, Number(test) || undefined));
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Validazione fuori campione</span>
          <h2>Walk-forward · {symbol}</h2>
        </div>
        <span className="badge muted">Nessun ordine · nessun ledger</span>
      </div>
      <p>
        Il motore sceglie le finestre SMA (2/4, 3/6, 5/10) solo sul training di ogni fold e le
        verifica sulle barre successive. Lasciare vuoti i campi per il dimensionamento automatico.
      </p>
      <form onSubmit={run} className="inline-form">
        <label>
          Barre di training
          <input type="number" min="12" step="1" placeholder="auto" value={training} onChange={(e) => setTraining(e.target.value)} />
        </label>
        <label>
          Barre di test
          <input type="number" min="12" step="1" placeholder="auto" value={test} onChange={(e) => setTest(e.target.value)} />
        </label>
        <button className="primary" disabled={busy}>{busy ? "Valutazione in corso…" : "Esegui walk-forward"}</button>
      </form>
      {error && <ErrorNote>{error}</ErrorNote>}
      {result && (
        <>
          <p className="notice">
            Fonte {result.source} · campione {result.sample.bars} barre giornaliere ({instant(result.sample.start)} →{" "}
            {instant(result.sample.end)}) · training {result.training_bars}, test {result.test_bars}, passo {result.step_bars} ·
            selezione: {result.selection_metric}.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Periodo di test</th>
                  <th scope="col">Finestre scelte</th>
                  <th scope="col">Rendimento training %</th>
                  <th scope="col">Rendimento OOS %</th>
                  <th scope="col">Operazioni OOS</th>
                  <th scope="col">Drawdown OOS %</th>
                  <th scope="col">Sharpe OOS</th>
                </tr>
              </thead>
              <tbody>
                {result.folds.map((fold) => (
                  <tr key={fold.test_start}>
                    <td>{instant(fold.test_start)} → {instant(fold.test_end)}</td>
                    <td>{fold.parameters.short_window}/{fold.parameters.long_window}</td>
                    <td>{number(fold.in_sample_return_pct)}</td>
                    <td>{number(fold.out_of_sample.return_pct)}</td>
                    <td>{number(fold.out_of_sample.total_trades)}</td>
                    <td>{number(fold.out_of_sample.max_drawdown_pct)}</td>
                    <td>{number(fold.out_of_sample.sharpe_ratio)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {result.folds.length === 0 && <p className="notice">Nessun fold valido: nessun risultato fuori campione.</p>}
          {result.excluded.map((item) => (
            <p className="notice" key={item.test_start}>
              Fold escluso ({instant(item.test_start)} → {instant(item.test_end)}): {item.reason}
            </p>
          ))}
          <p className="notice">I risultati fuori campione su dati storici o sintetici non dimostrano redditività futura.</p>
        </>
      )}
    </section>
  );
}
interface WatchRow { market: Market | null; error: string }
function Watchlist({
  context,
  instruments,
  onOpen,
}: {
  context: Context;
  instruments: Instrument[];
  onOpen: (symbol: string) => void;
}) {
  const [symbols, setSymbols] = useState<string[] | null>(null),
    [rows, setRows] = useState<Record<string, WatchRow>>({}),
    [candidate, setCandidate] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api.watchlist(controller.signal).then(setSymbols).catch((e) => {
      if (!controller.signal.aborted) setError(message(e));
    });
    return () => controller.abort();
  }, []);
  useEffect(() => {
    if (!symbols) return;
    const controller = new AbortController();
    void Promise.allSettled(symbols.map((symbol) => api.market(context, symbol, "1Day", controller.signal))).then((results) => {
      if (controller.signal.aborted) return;
      // Keyed by context so a context switch never shows the previous context's prices.
      setRows(Object.fromEntries(symbols.map((symbol, i) => {
        const r = results[i];
        return [`${context}/${symbol}`, r.status === "fulfilled" ? { market: r.value, error: "" } : { market: null, error: message(r.reason) }];
      })));
    });
    return () => controller.abort();
  }, [symbols, context]);
  async function save(next: string[]): Promise<boolean> {
    setError("");
    setBusy(true);
    try {
      setSymbols(await api.saveWatchlist(next));
      return true;
    } catch (e) {
      setError(message(e));
      return false;
    } finally {
      setBusy(false);
    }
  }
  const available = instruments.filter((i) => !symbols?.includes(i.symbol));
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Strumenti seguiti</span>
          <h2>Watchlist · {contexts[context]}</h2>
        </div>
        <span className="badge muted">Barre giornaliere · nessun ordine</span>
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      {symbols === null && !error && <p>Caricamento watchlist…</p>}
      {symbols && (
        <>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Strumento</th>
                  <th scope="col">Ultima chiusura</th>
                  <th scope="col">Variazione %</th>
                  <th scope="col">Fonte</th>
                  <th scope="col">Aggiornato</th>
                  <th scope="col">Azioni</th>
                </tr>
              </thead>
              <tbody>
                {symbols.map((symbol) => {
                  const { market, error: rowError } = rows[`${context}/${symbol}`] ?? { market: null, error: "" };
                  const bars = market?.bars ?? [];
                  const last = bars.at(-1), previous = bars.at(-2);
                  const change = last && previous ? ((last.close - previous.close) / previous.close) * 100 : null;
                  return (
                    <tr key={symbol}>
                      <th scope="row">{symbol}</th>
                      <td>{number(last?.close)}</td>
                      <td>{number(change)}</td>
                      <td>{rowError || (market?.status === "ready" ? market.source ?? "N/D" : market?.reason ?? "Caricamento…")}</td>
                      <td>{instant(market?.as_of)}</td>
                      <td>
                        <button className="secondary" type="button" onClick={() => onOpen(symbol)}>Grafico</button>{" "}
                        <button className="secondary" type="button" disabled={busy} onClick={() => void save(symbols.filter((s) => s !== symbol))}>
                          Rimuovi
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {symbols.length === 0 && <p className="notice">Watchlist vuota.</p>}
          <form className="inline-form" onSubmit={(e) => { e.preventDefault(); if (candidate) void save([...symbols, candidate]).then((saved) => { if (saved) setCandidate(""); }); }}>
            <label>
              Aggiungi strumento
              <select value={candidate} onChange={(e) => setCandidate(e.target.value)}>
                <option value="">Seleziona…</option>
                {available.map((i) => <option key={i.symbol} value={i.symbol}>{i.symbol} · {i.name}</option>)}
              </select>
            </label>
            <button className="primary" disabled={busy || !candidate || symbols.length >= 20}>Aggiungi</button>
          </form>
          <p className="notice">La variazione confronta le ultime due chiusure giornaliere disponibili; non è una quotazione in tempo reale.</p>
          {(context === "demo" || context === "simulation") && (
            <p className="notice">
              Dati sintetici dimostrativi: ogni strumento ha una serie generata propria, che non rappresenta i suoi prezzi reali.
            </p>
          )}
        </>
      )}
    </section>
  );
}
const connectionLabels: Record<string, string> = {
  local: "Ledger locale", connected: "Collegato (sola lettura)", disconnected: "Non collegato",
  unsupported: "Non supportato su questa piattaforma", busy: "Occupato (lettura broker in corso)",
  unavailable: "Non disponibile (riconnettere)",
};
function SystemPanel({ revision }: { revision: number }) {
  const [status, setStatus] = useState<SystemStatus | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    api.system(controller.signal).then((value) => { setStatus(value); setError(""); }).catch((e) => {
      if (!controller.signal.aborted) { setStatus(null); setError(message(e)); }
    });
    return () => controller.abort();
  }, [revision]);
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Servizio locale</span>
          <h2>Stato sistema</h2>
        </div>
        <span className="badge muted">Invio ordini: disabilitato</span>
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      {!status && !error && <p>Lettura stato…</p>}
      {status && (
        <>
          <div className="metrics">
            <article className="metric">
              <span className="eyebrow">Versione servizio</span>
              <strong>{status.service_version}</strong>
              <small>Servizio locale FastAPI</small>
            </article>
            <Metric label="Attivo da" value={status.uptime_seconds} unit="s" caption={`Avvio ${instant(status.started_at)}`} />
            <article className="metric">
              <span className="eyebrow">Piattaforma</span>
              <strong>{status.platform}</strong>
              <small>Python {status.python}</small>
            </article>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Contesto</th>
                  <th scope="col">Connessione</th>
                  <th scope="col">Ledger</th>
                  <th scope="col">Automazione</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(status.contexts).map(([name, c]) => (
                  <tr key={name}>
                    <th scope="row">{contexts[name as Context] ?? name}</th>
                    <td>{connectionLabels[c.connection] ?? c.connection}</td>
                    <td>{c.ledger === "present" ? "Presente" : c.ledger === "absent" ? "Non creato" : "Non applicabile"}</td>
                    <td>{c.automation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
// Mounted only while open: hidden panels make no requests.
// Always visible: stops the context's automation. Order submission is disabled anyway; this is the last resort.
function EmergencyStop({ context, onDone }: { context: Context; onDone: () => void }) {
  const [note, setNote] = useState("");
  async function stop() {
    setNote("Arresto in corso…");
    try {
      const result = await api.automation(context, "stop", crypto.randomUUID());
      setNote(result.automation.state === "STOPPED" ? "Automazione ferma" : `Automazione ${result.automation.state}`);
      onDone();
    } catch {
      setNote("Arresto non confermato. Verifica lo stato dell'automazione prima di proseguire.");
    }
  }
  return (
    <span className="emergency">
      <button className="danger" onClick={() => void stop()} title="Ferma subito l'automazione del contesto">■ Arresto di emergenza</button>
      {note && <small role="status">{note}</small>}
    </span>
  );
}
export default function App() {
  const [active, setActive] = useState<Section>("conto"),
    [opened, setOpened] = useState<Record<string, boolean>>({}),
    [motion, setMotion] = useState(() => saved("aitb-motion", "on") === "off" ? "off" : "on"),
    [context, setContext] = useState<Context>("demo"),
    [symbol, setSymbol] = useState("AAPL"),
    [interval, setIntervalValue] = useState("1Day");
  const [theme, setTheme] = useState<Preferences["theme"]>(() =>
      saved("aitb-theme", "light") === "dark" ? "dark" : "light",
    ),
    [density, setDensity] = useState<Preferences["density"]>(() =>
      saved("aitb-density", "comfortable") === "compact"
        ? "compact"
        : "comfortable",
    );
  const [analysisShare, setAnalysisShare] = useState(() => {
    const value = Number(saved("aitb-analysis-width", "68"));
    return Number.isInteger(value) && value >= 50 && value <= 75 ? value : 68;
  });
  const currentPreferences = useRef<Preferences>({theme, density, analysis_width:analysisShare});
  const preferencesLoaded = useRef(false),
    preferencesSaving = useRef(false), preferencesAlive = useRef(true),
    pendingPreferences = useRef<Preferences | null>(null);
  const [preferencesReady, setPreferencesReady] = useState(false);
  const [preferenceError, setPreferenceError] = useState<string | null>(null);
  useEffect(() => {
    preferencesAlive.current = true;
    return () => {preferencesAlive.current = false; pendingPreferences.current = null;};
  }, []);
  const changePreferences = (change: Partial<Preferences>) => {
    if (!preferencesReady) return;
    const next = {...currentPreferences.current, ...change};
    currentPreferences.current = next;
    setTheme(next.theme); setDensity(next.density); setAnalysisShare(next.analysis_width);
    pendingPreferences.current = next;
    const flush = async () => {
      if (preferencesSaving.current) return;
      preferencesSaving.current = true;
      try {
        while (pendingPreferences.current && preferencesAlive.current) {
          const values = pendingPreferences.current;
          pendingPreferences.current = null;
          try {
            await api.savePreferences(values);
            if (preferencesAlive.current) setPreferenceError(null);
          } catch {
            if (preferencesAlive.current) setPreferenceError("Preferenze non salvate nel servizio locale; modifica attiva solo in questa sessione.");
          }
        }
      } finally {preferencesSaving.current = false;}
    };
    void flush();
  };
  const contextChosen = useRef(false);
  const contextRef = useRef(context);
  const firstMarketRequest = useRef(true);
  useEffect(() => { contextRef.current = context; }, [context]);
  const [mt5Status, setMt5Status] = useState("N/D");
  const [events, setEvents] = useState<{level: string; reason: string} | null>(null);
  const [state, setState] = useState<State | null>(null),
    [market, setMarket] = useState<Market | null>(null),
    [proposal, setProposal] = useState<Proposal | null>(null),
    [instruments, setInstruments] = useState<Instrument[]>([]);
  const [errors, setErrors] = useState<Record<string, string>>({}),
    [loading, setLoading] = useState(true),
    [revision, setRevision] = useState(0),
    [lastRefresh, setLastRefresh] = useState<string | null>(null);
  const clear = useCallback(() => {
    setState(null);
    setMarket(null);
    setProposal(null);
    setErrors({});
    setLoading(true);
    setLastRefresh(null);
  }, []);
  // MT5 reads the broker's symbols (forex); the other contexts use the fixed catalogue.
  const switchContext = (next: Context) => {
    clear();
    if ((next === "mt5") !== (context === "mt5")) setSymbol(next === "mt5" ? "XAUUSD" : "AAPL");
    setContext(next);
  };
  const refresh = useCallback(() => {
    clear();
    setRevision((v) => v + 1);
  }, [clear]);
  // MT5 status for the header (no terminal read: /system reports the last verified state). The service attaches
  // to MT5 by itself at start-up; once it is connected, the screen opens on MT5/XAUUSD unless the user chose a context.
  useEffect(() => {
    const controller = new AbortController();
    async function poll() {
      try {
        const system = await api.system(controller.signal);
        const status = system.contexts.mt5?.connection ?? "N/D";
        setMt5Status(status);
        if (status === "connected" && !contextChosen.current) {
          contextChosen.current = true;
          if (contextRef.current !== "mt5") { clear(); setSymbol("XAUUSD"); setContext("mt5"); }
        }
      } catch { setMt5Status("N/D"); }
      try { setEvents(await api.events(controller.signal)); } catch { setEvents(null); }
    }
    const first = window.setTimeout(() => void poll(), 1000);  // after the page's session handshake
    const timer = window.setInterval(() => void poll(), 5000);
    return () => { controller.abort(); window.clearTimeout(first); window.clearInterval(timer); };
  }, [clear]);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    persist("aitb-theme", theme);
  }, [theme]);
  useEffect(() => {
    document.documentElement.dataset.motion = motion;
    persist("aitb-motion", motion);
  }, [motion]);
  const panel = (id: string, title: string, children: () => ReactNode) => (
    <CollapsiblePanel id={id} title={title} open={!!opened[id]}
      onOpenChange={(open) => setOpened((all) => ({ ...all, [id]: open }))}>{children}</CollapsiblePanel>
  );
  const goTo = (id: Section, openPanel?: string) => {
    setActive(id);
    if (openPanel) setOpened((all) => ({ ...all, [openPanel]: true }));
    // Next task: React has rendered the opened panel. The sticky safety bar grows on narrow windows: land below it.
    const bar = document.querySelector<HTMLElement>(".topbar")?.offsetHeight ?? 0;
    document.documentElement.style.setProperty("--safety-bar-height", `${bar}px`);
    // scrollIntoView is missing in some test DOMs.
    window.setTimeout(() => {
      const target = document.getElementById(openPanel ?? id);
      target?.scrollIntoView?.({
        behavior: motion === "on" && !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "smooth" : "auto",
        block: "start",
      });
      // Keyboard and screen-reader users continue from the section they asked for, not from the sidebar.
      (target?.querySelector<HTMLElement>(":scope > summary") ?? target)?.focus({ preventScroll: true });
    }, 0);
  };
  // The sidebar and breadcrumb follow the section being read, not only the last click.
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver((entries) => {
      const first = entries.filter((entry) => entry.isIntersecting)
        .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
      if (first) setActive(first.target.id as Section);
    }, { rootMargin: "-140px 0px -55% 0px" });
    for (const { id } of sections) {
      const element = document.getElementById(id);
      if (element) observer.observe(element);
    }
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    document.documentElement.dataset.density = density;
    persist("aitb-density", density);
  }, [density]);
  useEffect(() => {
    persist("aitb-analysis-width", String(analysisShare));
  }, [analysisShare]);
  useEffect(() => {
    const controller = new AbortController();
    let active = true, inFlight = false;
    async function load() {
      if (inFlight) return;
      inFlight = true;
      try {
        await api.session(controller.signal);
      } catch (e) {
        if (active) {
          setState(null);
          setMarket(null);
          setProposal(null);
          setErrors({ session: message(e) });
          setLoading(false);
        }
        inFlight = false;
        return;
      }
      if (!preferencesLoaded.current) {
        preferencesLoaded.current = true;
        void api.preferences(controller.signal).then(values => {
          if (!active) {preferencesLoaded.current = false; return;}
          if (values) {
            currentPreferences.current = values;
            setTheme(values.theme); setDensity(values.density); setAnalysisShare(values.analysis_width);
          }
          setPreferenceError(null);
          setPreferencesReady(true);
        }).catch(() => {
          if (!active) {preferencesLoaded.current = false; return;}
          setPreferencesReady(true);
          setPreferenceError("Preferenze del servizio locale non disponibili; ricarica per riprovare.");
        });
      }
      const results = await Promise.allSettled([
        api.state(context, controller.signal),
        api.market(context, symbol, interval, controller.signal),
        context === "mt5" ? Promise.resolve(null) : api.proposal(context, symbol, interval, controller.signal),
        api.instruments(context, controller.signal),
      ]);
      inFlight = false;
      if (!active) return;
      const nextErrors: Record<string, string> = {};
      const [s, m, p, i] = results;
      if (s.status === "fulfilled") setState(s.value);
      else {
        setState(null);
        nextErrors.state = message(s.reason);
      }
      if (m.status === "fulfilled") setMarket(m.value);
      else {
        setMarket(null);
        nextErrors.market = message(m.reason);
      }
      if (p.status === "fulfilled") setProposal(p.value);
      else {
        setProposal(null);
        nextErrors.proposal = message(p.reason);
      }
      if (i.status === "fulfilled") setInstruments(i.value);
      else {
        setInstruments([]);
        nextErrors.instruments = message(i.reason);
      }
      setErrors(nextErrors);
      setLastRefresh(new Date().toISOString());
      setLoading(false);
    }
    const debounceDelay = firstMarketRequest.current ? 0 : 250;
    firstMarketRequest.current = false;
    const initialLoad = window.setTimeout(() => void load(), debounceDelay);
    const timer = window.setInterval(() => void load(), 15000);
    return () => {
      active = false;
      controller.abort();
      window.clearTimeout(initialLoad);
      window.clearInterval(timer);
    };
  }, [context, symbol, interval, revision]);
  const automationLabel = state?.automation.state === "stopped" || state?.automation.state === "STOPPED" ? "Automazione ferma" : `Automazione ${state?.automation.state ?? "N/D"}`;
  const offline = context === "demo" || context === "simulation";
  const account = state?.account;
  const accountCurrency =
    typeof account?.currency === "string" && account.currency.trim()
      ? account.currency
      : offline
        ? "USD"
        : "valuta N/D";
  const accountMissingReason = !state
    ? "snapshot non disponibile dal servizio locale"
    : !account
      ? "conto non restituito dal contesto"
      : "campo assente o non numerico nel dato del conto";
  const metadataPriceCurrency = market?.metadata?.price_currency;
  const verifiedPriceCurrency =
    typeof metadataPriceCurrency === "string" &&
    /^[A-Z]{3}$/.test(metadataPriceCurrency.trim())
      ? metadataPriceCurrency.trim()
      : null;
  const priceCurrency = context === "mt5" ? verifiedPriceCurrency ?? "N/D" : "USD";
  const priceCurrencyMissingReason =
    context === "mt5" && market !== null && verifiedPriceCurrency === null
      ? "Valuta del prezzo N/D: l'API MT5 non restituisce un metadata.price_currency valido; la valuta del conto non identifica quella dello strumento."
      : null;
  const marketLoading = (loading && market === null) || market?.status === "loading";
  const marketUnavailableReason =
    errors.market ??
    errors.session ??
    (market && market.status !== "ready" && market.status !== "loading"
      ? market.reason?.trim() || "Il servizio non ha restituito dati di mercato."
      : market?.status === "ready" && market.bars.length === 0
        ? market.reason?.trim() || "Il servizio non ha restituito barre."
        : null);
  const marketLoadingMessage =
    market?.status === "loading"
      ? ""
      : "Caricamento dello storico in corso. Nessuna candela viene inventata.";
  const volumeUnit = context === "mt5" ? "tick" : "unità";
  const proposalExpiry = typeof proposal?.expires_at === "string" ? Date.parse(proposal.expires_at) : NaN;
  // Same gate as the signal panel: only a live, validated BUY/SELL proposal is drawn, as dashed theoretical lines.
  const chartLevels = useMemo(() =>
    (proposal?.direction === "BUY" || proposal?.direction === "SELL") && proposal.validation_state !== "NO_TRADE"
      // shortcut: expiry checked at the last refresh (≤15 s granularity); the signal panel ticks every second.
      && Number.isFinite(proposalExpiry) && lastRefresh !== null && proposalExpiry > Date.parse(lastRefresh)
      ? { side: proposal.direction, entry: proposal.entry, stop_loss: proposal.stop_loss, take_profit: proposal.take_profit } : null,
  [proposal, proposalExpiry, lastRefresh]);
  const selectMarket = (
    <div className="market-selectors">
      <label>
        Strumento
        <select
          value={symbol}
          onChange={(e) => {
            clear();
            setSymbol(e.target.value);
          }}
        >
          {!instruments.some((i) => i.symbol === symbol) && (
            <option value={symbol}>{symbol}</option>
          )}
          {instruments.map((i) => (
            <option key={i.symbol} value={i.symbol}>
              {i.symbol} · {i.name}
            </option>
          ))}
        </select>
      </label>
      {context === "mt5" && (
        <label>
          Simbolo broker
          <input
            aria-label="Simbolo broker"
            placeholder="es. XAUUSD.m"
            maxLength={32}
            onKeyDown={(e) => {
              const next = e.currentTarget.value.trim();
              if (e.key === "Enter" && /^[A-Za-z0-9][A-Za-z0-9._#+-]{0,31}$/.test(next)) {
                clear();
                setSymbol(next);
              }
            }}
          />
        </label>
      )}
        <label>
          Intervallo
          <select
            value={interval}
            onChange={(e) => {
              clear();
              setIntervalValue(e.target.value);
            }}
          >
            {[
              ["1Min", "1 min"],
              ["5Min", "5 min"],
              ["15Min", "15 min"],
              ["30Min", "30 min"],
              ["1Hour", "1 ora"],
              ["4Hour", "4 ore"],
              ["1Day", "1 giorno"],
              ["1Week", "1 settimana"],
              ["1Month", "1 mese"],
            ].map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
    </div>
  );
  const chart = (
    <section className="panel market-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Analisi di mercato</span>
          <h2>
            {symbol} <small>/ {priceCurrency}</small>
          </h2>
        </div>
        {selectMarket}
      </div>
      {priceCurrencyMissingReason && (
        <p className="notice" role="note">{priceCurrencyMissingReason}</p>
      )}
      <div className="quote-row">
        <strong>{price(market?.bars.at(-1)?.close, market?.metadata?.price_digits, priceCurrency)}</strong>
        <span>Ultimo close storico</span>
        <span className="badge muted">{market?.source ?? "Fonte N/D"}</span>
      </div>
      <div className="quote-detail">
        <span>Bid {price(market?.quote?.bid, market?.metadata?.price_digits, priceCurrency)}</span>
        <span>Ask {price(market?.quote?.ask, market?.metadata?.price_digits, priceCurrency)}</span>
        <span>Quota: {instant(market?.quote?.timestamp)}</span>
        <span>Fonte quota: {text(market?.quote?.source)}</span>
      </div>
      {market?.status === "ready" && market.reason && <p className="notice">{market.reason}</p>}
      {market?.status === "loading" && (
        <p className="notice" role="status">
          Scaricamento dello storico in corso: {market.reason?.trim() || "attesa del servizio locale"}.
          Nessuna candela viene inventata.
        </p>
      )}
      <MarketChart
        bars={market?.bars ?? []}
        indicators={market?.indicators}
        identity={`${context}/${symbol}/${interval}`}
        theme={theme}
        priceUnit={priceCurrency}
        priceDigits={market?.metadata?.price_digits}
        volumeUnit={volumeUnit}
        levels={chartLevels}
        loading={marketLoading}
        loadingMessage={marketLoadingMessage}
        unavailableReason={marketUnavailableReason}
      />
      <p className="metadata">
        Acquisizione storico: {instant(market?.as_of)} · Qualità: {text(market?.metadata?.quality)}
        {" · "}Calendario: {text(market?.metadata?.bar_calendar)}
        {" · "}Contratto barre: {text(market?.metadata?.bar_time_contract)}.
        {serverClock(market?.metadata?.clock)}
        Le barre possono essere in formazione. Lo storico non è una quota corrente.
      </p>
    </section>
  );
  const settingsPanel = (
            <section className="panel settings">
              <span className="eyebrow">Preferenze locali</span>
              <h2>Il tuo workspace</h2>
              <label>
                Tema
                <select
                  disabled={!preferencesReady}
                  value={theme}
                  onChange={(e) => {const value=e.target.value; if (value === "dark" || value === "light") changePreferences({theme:value});}}
                >
                  <option value="dark">Scuro</option>
                  <option value="light">Chiaro</option>
                </select>
              </label>
              <label>
                Densità del layout
                <select
                  disabled={!preferencesReady}
                  value={density}
                  onChange={(e) => {const value=e.target.value; if (value === "comfortable" || value === "compact") changePreferences({density:value});}}
                >
                  <option value="comfortable">Comoda</option>
                  <option value="compact">Compatta</option>
                </select>
              </label>
              <label>
                Animazioni
                <select value={motion} onChange={(e) => setMotion(e.target.value === "off" ? "off" : "on")}>
                  <option value="on">Attive</option>
                  <option value="off">Disattivate</option>
                </select>
              </label>
              <p>Le animazioni sono solo decorative e restano spente se il sistema chiede movimento ridotto.</p>
              <p>
                Le sole preferenze grafiche sono salvate dal servizio locale su questo dispositivo, anche se cambia la porta. Nessuna
                credenziale viene conservata qui.
              </p>
              <div className="notice">
                <b>{automationLabel}</b>
                <p>
                  {state?.automation.reason ??
                    "Questo frontend non espone percorsi di avvio o invio broker."}
                </p>
              </div>
              <details>
                <summary>Licenze e attribuzioni</summary>
                <p>
                  TradingView Lightweight Charts™ · Copyright (с) 2025
                  TradingView, Inc. · Apache 2.0.
                </p>
                <a
                  href="https://www.tradingview.com/"
                  target="_blank"
                  rel="noreferrer"
                >
                  TradingView
                </a>{" "}
                ·{" "}
                <a href="/lightweight-charts-LICENSE.txt">Licenza Apache 2.0</a>{" "}
                ·{" "}
                <a href="/lightweight-charts-NOTICE.txt">
                  Avviso di attribuzione
                </a>
              </details>
            </section>
  );
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Vai al contenuto
      </a>
      <Sidebar
        brand={
          <div className="brand">
            <span className="brand-mark">AI</span>
            <div>
              TradingBot<small>TERMINALE ANALITICO</small>
            </div>
          </div>
        }
        navigationLabel="WORKSPACE"
        items={sections.map(
          ({ id, label, icon, ...rest }): SidebarItem => ({
            id,
            label,
            icon,
            trailing: id === "segnali" ? <i className="nav-dot" /> : undefined,
            active: active === id,
            onSelect: () => goTo(id, "panel" in rest ? rest.panel : undefined),
          }),
        )}
        footer={
          <div className="sidebar-bottom">
            <div className="status-line">
              <i className="status-dot" />
              {automationLabel}
            </div>
            <p>
              Modalità dry-run; nessun invio broker.
              <br />
              Analisi e contabilità separate.
            </p>
            <span className="version">AITradingBot · React / Tauri 2</span>
          </div>
        }
      />
      <div className="workspace">
        <header className="topbar">
          <div className="breadcrumb">
            Terminale <span>/</span> <b>{sections.find((item) => item.id === active)?.label}</b>
          </div>
          <SafetyBar
            ariaLabel="Stato e sicurezza dell'applicazione"
            className="top-controls"
            start={
              <>
                <label className="context-label">
                  Contesto
                  <select
                    aria-label="Contesto"
                    value={context}
                    onChange={(e) => {
                      contextChosen.current = true;
                      switchContext(e.target.value as Context);
                    }}
                  >
                    {Object.entries(contexts).map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                <span className="readonly-label">SOLA LETTURA BROKER</span>
                <StatusBadge
                  tone={mt5Status === "connected" ? "positive" : "neutral"}
                  title="Stato verificato dal servizio locale"
                >
                  MT5: {MT5_STATUS[mt5Status] ?? mt5Status}
                </StatusBadge>
                <StatusBadge
                  tone={
                    events?.level === "OPERARE"
                      ? "positive"
                      : events?.level === "PRUDENZA"
                        ? "warning"
                        : "negative"
                  }
                  title={events?.reason ?? "Semaforo eventi non disponibile"}
                >
                  Eventi: {events?.level ?? "N/D"}
                </StatusBadge>
                <StatusBadge tone="negative">
                  Invio ordini disabilitato
                </StatusBadge>
              </>
            }
            end={<EmergencyStop context={context} onDone={refresh} />}
          />
        </header>
        <main id="main-content" className="overview single-page">
          <div className="page-heading">
            <div>
              <span className="eyebrow">
                {contexts[context]} /{" "}
                {offline ? "Ambiente virtuale" : "Dati reali richiesti"}
              </span>
              <h1>Il tuo terminale</h1>
              <p>Conto, grafico, segnali, rischio, backtest e stato in una sola pagina. Ogni dato conserva la propria origine.</p>
            </div>
            <Button variant="secondary" onClick={refresh} disabled={loading}>
              {loading ? "Aggiornamento…" : "↻ Aggiorna dati"}
            </Button>
          </div>
          <div className={`environment-strip ${offline ? "synthetic" : ""}`}>
            <span className="status-dot" />
            {offline
              ? "Dati sintetici dichiarati · capitale fittizio · nessun broker"
              : "Solo dati del connettore reale · nessun fallback sintetico"}
            <span className="strip-end">Refresh 15 s</span>
          </div>
          {errors.session && <ErrorNote>{errors.session}</ErrorNote>}
          {errors.state && <ErrorNote>{errors.state}</ErrorNote>}
          {errors.instruments && <ErrorNote>{errors.instruments}</ErrorNote>}
          {preferenceError && <ErrorNote>{preferenceError}</ErrorNote>}
          <div className="connection-status" role="status">
            <span>
              {connectionMessage(state?.connection.reason) ??
                state?.connection.status ??
                (loading
                  ? "Collegamento al servizio locale…"
                  : "Stato conto N/D")}
            </span>
            <small>Ultimo tentativo UI {instant(lastRefresh)}</small>
          </div>
          {offline && state && !state.account && (
            <div className="notice first-run">
              Nessun conto virtuale in {contexts[context]}: i valori restano N/D finché non lo crei.
              <Button variant="primary" onClick={() => goTo("conto", "pannello-conto")}>
                Crea conto virtuale →
              </Button>
            </div>
          )}
          <section id="conto" tabIndex={-1} className="page-section" aria-labelledby="titolo-conto">
            <h2 id="titolo-conto" className="section-title">Conto</h2>
            {context === "mt5" ? <Mt5Account state={state} /> : (<>
            <div className="metrics">
              <Metric
                label="Equity"
                value={account?.equity}
                currency={accountCurrency}
                caption={offline ? `Conto virtuale ${contexts[context]} · non è un saldo broker` : undefined}
                missingReason={accountMissingReason}
              />
              <Metric
                label="Liquidità"
                value={account?.cash}
                currency={accountCurrency}
                caption={offline ? `Conto virtuale ${contexts[context]} · non è un saldo broker` : undefined}
                missingReason={accountMissingReason}
              />
              <Metric
                label="Capitale iniziale"
                value={account?.initial_cash}
                currency={accountCurrency}
                caption={
                  offline
                    ? "Fonte: ledger virtuale del contesto"
                    : "Solo se fornito dal conto verificato"
                }
                missingReason={accountMissingReason}
              />
              <Metric label="Buying power" value={account?.buying_power} currency={accountCurrency} missingReason={accountMissingReason} />
              <Metric label="P/L non realizzato" value={account?.unrealized_pnl} currency={accountCurrency} missingReason={accountMissingReason} />
              <Metric
                label="P/L realizzato"
                value={account?.realized_pnl}
                currency={accountCurrency}
                missingReason={accountMissingReason}
              />
            </div>
            <div className="metrics">
              <Metric label="P/L cumulativo netto stimato" value={account?.total_pnl} currency={accountCurrency} missingReason={accountMissingReason} />
              <Metric label="P/L realizzato giornaliero" value={account?.daily_realized_pnl} currency={accountCurrency} caption={`Giorno ${text(account?.pnl_day)} · ${text(account?.pnl_timezone)} · ledger`} missingReason={accountMissingReason} />
              <Metric label="Esposizione long" value={account?.market_value} currency={accountCurrency} caption="Valorizzazione mark del ledger; disponibile solo se fornita" missingReason={accountMissingReason} />
              <Metric label="Commissioni sostenute" value={account?.fees} currency={accountCurrency} missingReason={accountMissingReason} />
              <Metric label="Slippage sostenuto" value={account?.slippage} currency={accountCurrency} missingReason={accountMissingReason} />
              <Metric label="Spread sostenuto" value={account?.spread} currency={accountCurrency} missingReason={accountMissingReason} />
            </div>
            </>)}
            <section className="panel">
              <h3>Posizioni del contesto</h3>
              <DataTable
                label="Posizioni del contesto"
                rows={state?.positions}
                columns={positionColumns(
                  priceCurrency,
                  accountCurrency,
                  context === "mt5",
                )}
                empty="Nessuna posizione restituita dal contesto."
              />
            </section>
            {panel("pannello-conto", context === "mt5" ? "Ordini e storico" : "Conto virtuale, ordini e storico", () => (<>
              {context !== "mt5" && (
                <LocalLedger
                  key={context}
                  context={context}
                  symbol={symbol}
                  state={state}
                  onChanged={refresh}
                />
              )}
              <section className="panel">
                <h3>Ordini restituiti dal connettore</h3>
                <p>
                  Ordini e fill restano distinti. L'elenco broker non è una
                  riconciliazione contabile completa.
                </p>
                <DataTable
                  rows={state?.orders}
                  columns={orderColumns(priceCurrency, context === "mt5")}
                  empty="Nessun ordine restituito dal contesto."
                />
              </section>
              <section className="panel">
                <h3>Storico · {contexts[context]}</h3>
                <p>
                  Solo operazioni restituite dal contesto corrente. Costi assenti
                  restano N/D.
                </p>
                <DataTable
                  rows={state?.trades}
                  columns={tradeColumns(priceCurrency)}
                  empty="Nessuna operazione restituita. Lo storico broker può non essere disponibile."
                />
              </section>
            </>))}
          </section>
          <section className="market-section" aria-labelledby="titolo-grafico">
            <h2 id="titolo-grafico" className="section-title">Grafico e segnali</h2>
            <div className="analysis-layout">
              <label>
                Larghezza relativa del grafico
                <input type="range" disabled={!preferencesReady} min="50" max="75" step="1" value={analysisShare}
                  onChange={event => {
                    const value = Number(event.target.value);
                    if (Number.isInteger(value) && value >= 50 && value <= 75) changePreferences({analysis_width:value});
                  }} />
              </label>
              <output>{analysisShare}%</output>
            </div>
            <section className="analysis-grid" aria-label="Analisi di mercato"
              style={{"--analysis-main": `${analysisShare}fr`, "--analysis-side": `${100-analysisShare}fr`} as CSSProperties}>
              <div id="grafico" tabIndex={-1} className="page-section">{chart}</div>
              <div id="segnali" tabIndex={-1} className="page-section">
                {context === "mt5"
                  ? <Mt5Signals symbol={symbol} interval={interval} auto={state?.connection.status === "connected"} />
                  : <ProposalPanel proposal={proposal} error={errors.proposal} />}
              </div>
            </section>
            {panel("pannello-watchlist", "Watchlist", () => (
              <Watchlist
                context={context}
                instruments={instruments}
                onOpen={(next) => { clear(); setSymbol(next); goTo("grafico"); }}
              />
            ))}
          </section>
          <section id="rischio" tabIndex={-1} className="page-section panel" aria-labelledby="titolo-rischio">
            <h2 id="titolo-rischio" className="section-title">Rischio</h2>
            {context === "mt5" && state?.connection.status === "connected"
              ? <Mt5Risk symbol={symbol} interval={interval} />
              : <p className="notice">
                  La verifica del lotto massimo usa i limiti di <code>config/risk_limits.json</code> e serve un conto MT5
                  Demo collegato: {context === "mt5" ? "MT5 non è collegato." : `il contesto ${contexts[context]} non ha un conto broker.`}
                  {" "}Il rapporto rendimento / rischio di ogni proposta è nel riquadro Segnali.
                </p>}
          </section>
          <section id="backtest" tabIndex={-1} className="page-section" aria-labelledby="titolo-backtest">
            <h2 id="titolo-backtest" className="section-title">Backtest</h2>
            {panel("pannello-backtest", `Strategie e backtest · ${symbol}`, () => (<>
              <Backtesting key={`${context}/${symbol}`} context={context} symbol={symbol} />
              <WalkForwardPanel key={`wf/${context}/${symbol}`} context={context} symbol={symbol} />
            </>))}
          </section>
          <section id="stato" tabIndex={-1} className="page-section" aria-labelledby="titolo-stato">
            <h2 id="titolo-stato" className="section-title">Stato</h2>
            {panel("pannello-automazione", "Automazione", () => <Automation key={context} context={context} state={state} onChanged={refresh} />)}
            {panel("pannello-connessioni", "Connessioni e diagnostica MT5", () => <Connections onChanged={refresh} onConnected={switchContext} />)}
            {panel("pannello-sistema", "Stato sistema", () => <SystemPanel revision={revision} />)}
            {panel("pannello-impostazioni", "Impostazioni", () => settingsPanel)}
          </section>
          <footer>
            <span>
              Origine e timestamp sempre espliciti · N/D = dato non disponibile
            </span>
            <span>{contexts[context]} · {automationLabel}</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
const positionColumns = (
  priceCurrency: string,
  accountCurrency: string,
  mt5: boolean,
): [string, string][] => [
  ["symbol", "Strumento"],
  ["qty", mt5 ? "Volume · lotti" : "Quantità"],
  ["avg_entry_price", `Prezzo medio · ${priceCurrency}`],
  ["current_price", `Prezzo · ${priceCurrency}`],
  ["market_value", `Valore · ${accountCurrency}`],
  ["unrealized_pl", `P/L · ${accountCurrency}`],
];
const orderColumns = (
  priceCurrency: string,
  mt5: boolean,
): [string, string][] =>
  mt5
    ? [
        ["symbol", "Strumento"],
        ["type", "Tipo terminale (codice)"],
        ["volume_initial", "Volume iniziale · lotti"],
        ["volume_current", "Volume residuo · lotti"],
        ["state", "Stato terminale (codice)"],
        ["price_open", `Prezzo richiesto · ${priceCurrency}`],
      ]
    : [
        ["symbol", "Strumento"],
        ["side", "Lato"],
        ["qty", "Quantità"],
        ["filled_qty", "Eseguita"],
        ["status", "Stato"],
        ["filled_avg_price", `Prezzo fill · ${priceCurrency}`],
        ["submitted_at", "Invio · UTC"],
      ];
