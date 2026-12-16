import { render, screen, waitFor, fireEvent, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";
import App from "./App";
// V1.1 single page: secondary content lives in collapsible panels, opened by their title.
const openPanel = (title: string | RegExp) => userEvent.click(screen.getByText(title, { selector: "summary" }));
vi.mock("./MarketChart", () => ({ default: () => <div>Grafico test</div> }));
const state = {
  api_version: "1",
  context: "paper",
  connection: { status: "error", reason: "Paper non configurato" },
  account: null,
  positions: [],
  orders: [],
  trades: [],
  automation: { state: "stopped", reason: "Sola lettura" },
};
const fetcher = vi.fn();
beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal("fetch", fetcher);
  fetcher.mockImplementation(
    async (url: string) =>
      new Response(
        JSON.stringify(
          url.includes("/instruments")
            ? {
                api_version: "1",
                instruments: [{ symbol: "AAPL", name: "Apple" }],
              }
            : url.includes("/state")
              ? {
                  ...state,
                  context: new URL(url, "http://localhost").searchParams.get(
                    "context",
                  ),
                }
              : url.includes("/market")
                ? {
                    api_version: "1",
                    context: "demo",
                    symbol: "AAPL",
                    interval: "1Day",
                    status: "unavailable",
                    reason: "Feed non disponibile",
                    source: null,
                    as_of: null,
                    bars: [],
                    quote: null,
                  }
                : url.includes("/proposal")
                  ? {
                      api_version: "1",
                      context: "demo", symbol: "AAPL", interval: "1Day",
                      direction: "WAIT",
                      validation_state: "NO_TRADE",
                      reason: "Rischio non verificato",
                      entry: null,
                    }
                  : { api_version: "1", status: "ready" },
        ),
      ),
  );
  const fallback = fetcher.getMockImplementation()!;
  let preferences = {theme:'dark', density:'comfortable', analysis_width:68};
  let stored = false;
  fetcher.mockImplementation(async (url:string, init?:RequestInit) => {
    if (url.includes('/preferences')) {
      if (init?.method === 'POST') {preferences=JSON.parse(String(init.body)); stored=true;}
      return new Response(JSON.stringify({api_version:'1',preferences,stored}));
    }
    return fallback(url,init);
  });
});
describe("terminale senza dati inventati", () => {
  it("mostra provenienza sintetica, N/D e automazione ferma", async () => {
    render(<App />);
    expect(
      await screen.findByText("Paper non configurato"),
    ).toBeInTheDocument();
    expect(screen.getAllByText("N/D").length).toBeGreaterThan(0);
    expect(
      screen.getAllByText(/N\/D · conto non restituito dal contesto/).length,
    ).toBeGreaterThan(0);
    expect(screen.getAllByText(/Automazione ferma/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Dati sintetici dichiarati/)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Avvia automazione/ }),
    ).not.toBeInTheDocument();
  });
  it("stato non disponibile non propone di creare un conto (AUDIT-L4)", async () => {
    const base = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(async (url: string, init?: RequestInit) =>
      url.includes("/state")
        ? new Response(JSON.stringify({ detail: "Servizio occupato" }), { status: 503 })
        : base(url, init));
    render(<App />);
    await openPanel(/ordini e storico/i);
    await waitFor(() =>
      expect(screen.getByText(/Stato del conto non disponibile/)).toBeInTheDocument(),
    );
    expect(screen.queryByRole("button", { name: "Crea conto virtuale" })).not.toBeInTheDocument();
  });
  it("Paper non espone comandi di ledger locale e conserva errori", async () => {
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "paper");
    await openPanel(/ordini e storico/i);
    await waitFor(() =>
      expect(screen.getByText("Paper non configurato")).toBeInTheDocument(),
    );
    expect(
      screen.queryByRole("button", { name: "Crea conto virtuale" }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText(/Le operazioni Paper e MT5 sono in sola lettura/),
    ).toBeInTheDocument();
  });
  it("accorpa i cambi rapidi di timeframe e annulla la richiesta precedente", async () => {
    const base = fetcher.getMockImplementation()!;
    const marketRequests: { url: string; signal?: AbortSignal | null }[] = [];
    fetcher.mockImplementation((url: string, init?: RequestInit) => {
      if (url.includes("/market")) {
        const signal = init?.signal;
        marketRequests.push({ url: String(url), signal });
        if (marketRequests.length === 1) {
          return new Promise<Response>((_resolve, reject) => {
            signal?.addEventListener(
              "abort",
              () => reject(new DOMException("Aborted", "AbortError")),
              { once: true },
            );
          });
        }
      }
      return base(url, init);
    });
    render(<App />);
    const interval = screen.getByLabelText("Intervallo");
    fireEvent.change(interval, { target: { value: "5Min" } });
    fireEvent.change(interval, { target: { value: "15Min" } });
    fireEvent.change(interval, { target: { value: "30Min" } });

    await waitFor(() => expect(marketRequests).toHaveLength(1), { timeout: 2000 });
    expect(marketRequests[0].url).toContain("interval=30Min");

    fireEvent.change(interval, { target: { value: "1Hour" } });
    expect(marketRequests[0].signal?.aborted).toBe(true);
    await waitFor(() => expect(marketRequests).toHaveLength(2), { timeout: 2000 });
    expect(marketRequests[1].url).toContain("interval=1Hour");
  });
  it("invia backtest esplicito al motore senza esporre trading", async () => {
    fetcher.mockImplementation(
      async (url: string, init: RequestInit) =>
        new Response(
          JSON.stringify(
            init?.method === "POST"
              ? {
                  api_version: "1",
                  context: "demo",
                  symbol: "AAPL",
                  source: "synthetic-demo",
                  strategy: "sma",
                  parameters: { short_window: 10, long_window: 30 },
                  metrics: { total_return: 0.02 },
                  equity: [],
                  trades: [],
                }
              : url.includes("/instruments")
                ? { api_version: "1", instruments: [] }
                : url.includes("/state")
                  ? {
                      ...state,
                      context: new URL(
                        url,
                        "http://localhost",
                      ).searchParams.get("context"),
                    }
                  : url.includes("/market")
                    ? {
                        api_version: "1",
                        context: "demo",
                        symbol: "AAPL",
                        interval: "1Day",
                        status: "unavailable",
                        source: null,
                        bars: [],
                        quote: null,
                      }
                    : url.includes("/proposal")
                      ? {
                          context: "demo", symbol: "AAPL", interval: "1Day",
                      direction: "WAIT",
                          validation_state: "NO_TRADE",
                          reason: "Dati mancanti",
                        }
                      : { api_version: "1", status: "ready" },
          ),
        ),
    );
    render(<App />);
    await userEvent.click(screen.getByRole("button", { name: "Backtest" }));
    await userEvent.click(
      screen.getByRole("button", { name: "Esegui backtest" }),
    );
    await waitFor(() =>
      expect(fetcher).toHaveBeenCalledWith(
        "/api/v1/backtest",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            context: "demo",
            symbol: "AAPL",
            short_window: 10,
            long_window: 30,
          }),
        }),
      ),
    );
    expect(await screen.findByText("Risultato del motore")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Strategia"), "rsi");
    expect(screen.getByText(/risale sopra la soglia di ipervenduto/)).toBeInTheDocument();
    expect(screen.getByText(/non genera proposte operative/)).toBeInTheDocument();
    await userEvent.clear(screen.getByLabelText("Ipervenduto"));
    await userEvent.type(screen.getByLabelText("Ipervenduto"), "25");
    await userEvent.click(screen.getByRole("button", { name: "Esegui backtest" }));
    await waitFor(() =>
      expect(fetcher).toHaveBeenCalledWith("/api/v1/backtest", expect.objectContaining({
        body: JSON.stringify({ context: "demo", symbol: "AAPL", strategy: "rsi", parameters: { window: 14, oversold: 25, overbought: 70 } }),
      })),
    );
  });
});

it("invalida equity e proposta dopo un errore di refresh, senza valori precedenti", async () => {
  let failed = false;
  fetcher.mockImplementation(async (url: string) => {
    if (url.includes("/state"))
      return failed
        ? new Response(JSON.stringify({ detail: "Snapshot scaduto" }), {
            status: 503,
          })
        : new Response(
            JSON.stringify({
              ...state,
              context: "demo",
              account: { equity: 12345 },
            }),
          );
    if (url.includes("/instruments"))
      return new Response(
        JSON.stringify({ api_version: "1", instruments: [] }),
      );
    if (url.includes("/market"))
      return new Response(
        JSON.stringify({
          api_version: "1",
          context: "demo",
          symbol: "AAPL",
          interval: "1Day",
          status: "ready",
          source: "synthetic-demo",
          bars: [],
          quote: null,
        }),
      );
    if (url.includes("/proposal"))
      return failed
        ? new Response(JSON.stringify({ detail: "Proposta indisponibile" }), {
            status: 503,
          })
        : new Response(
            JSON.stringify({
              context: "demo", symbol: "AAPL", interval: "1Day", expires_at: "2099-01-01T00:00:00Z",
              direction: "BUY",
              validation_state: "PAPER_PROPOSAL",
              reason: "Fixture valida",
              entry: 120,
            }),
          );
    return new Response(JSON.stringify({ api_version: "1", status: "ready" }));
  });
  render(<App />);
  expect(await screen.findByText(/^12\.345,00\sUSD$/)).toBeInTheDocument();
  expect(screen.getByText("BUY")).toBeInTheDocument();
  failed = true;
  await userEvent.click(screen.getByRole("button", { name: /Aggiorna dati/ }));
  expect(await screen.findByText("Snapshot scaduto")).toBeInTheDocument();
  expect(screen.queryByText(/^12\.345,00\sUSD$/)).not.toBeInTheDocument();
  expect(screen.queryByText("BUY")).not.toBeInTheDocument();
});

it("rimuove snapshot quando il bootstrap di sessione fallisce nel polling", async () => {
  let failed = false;
  fetcher.mockImplementation(async (url: string) => {
    if (url.includes("/session") && failed)
      return new Response(JSON.stringify({ detail: "Sessione scaduta" }), {
        status: 401,
      });
    if (url.includes("/state"))
      return new Response(
        JSON.stringify({
          ...state,
          context: "demo",
          account: { equity: 12345 },
        }),
      );
    if (url.includes("/instruments"))
      return new Response(
        JSON.stringify({ api_version: "1", instruments: [] }),
      );
    if (url.includes("/market"))
      return new Response(
        JSON.stringify({
          api_version: "1",
          context: "demo",
          symbol: "AAPL",
          interval: "1Day",
          status: "ready",
          source: "synthetic-demo",
          bars: [],
          quote: null,
        }),
      );
    if (url.includes("/proposal"))
      return new Response(
        JSON.stringify({
          context: "demo", symbol: "AAPL", interval: "1Day",
                      direction: "WAIT",
          validation_state: "NO_TRADE",
          reason: "Fixture",
        }),
      );
    return new Response(JSON.stringify({ api_version: "1", status: "ready" }));
  });
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  try {
    render(<App />);
    expect(await screen.findByText(/^12\.345,00\sUSD$/)).toBeInTheDocument();
    failed = true;
    const { act } = await import("@testing-library/react");
    await act(async () => {
      await vi.advanceTimersByTimeAsync(15000);
    });
    expect(await screen.findByText("Sessione scaduta")).toBeInTheDocument();
    expect(screen.queryByText(/^12\.345,00\sUSD$/)).not.toBeInTheDocument();
  } finally {
    vi.useRealTimers();
  }
});

it("mostra direzione e commissione ingresso del motore senza campi inventati", async () => {
  fetcher.mockImplementation(
    async (url: string, init: RequestInit) =>
      new Response(
        JSON.stringify(
          init?.method === "POST"
            ? {
                api_version: "1",
                context: "demo",
                symbol: "AAPL",
                source: "synthetic-demo",
                strategy: "sma",
                parameters: { short_window: 10, long_window: 30 },
                metrics: {},
                equity: [],
                trades: [
                  {
                    symbol: "AAPL",
                    direction: "long",
                    quantity: 1,
                    entry_fee: 1.25,
                  },
                ],
              }
            : url.includes("/instruments")
              ? { api_version: "1", instruments: [] }
              : url.includes("/state")
                ? { ...state, context: "demo" }
                : url.includes("/market")
                  ? {
                      api_version: "1",
                      context: "demo",
                      symbol: "AAPL",
                      interval: "1Day",
                      status: "ready",
                      source: "synthetic-demo",
                      bars: [],
                      quote: null,
                    }
                  : url.includes("/proposal")
                    ? {
                        context: "demo", symbol: "AAPL", interval: "1Day",
                      direction: "WAIT",
                        validation_state: "NO_TRADE",
                        reason: "Fixture",
                      }
                    : { api_version: "1", status: "ready" },
        ),
      ),
  );
  render(<App />);
  await userEvent.click(screen.getByRole("button", { name: "Backtest" }));
  // The chart keeps its own interval selector on the single page; the backtest panel must not offer one.
  expect(within(document.getElementById("pannello-backtest")!).queryByLabelText("Intervallo")).not.toBeInTheDocument();
  expect(
    screen.getByText(/Intervallo del backtest: 1 giorno/),
  ).toBeInTheDocument();
  await userEvent.click(
    screen.getByRole("button", { name: "Esegui backtest" }),
  );
  expect(await screen.findByText("long")).toBeInTheDocument();
  expect(screen.getByText("1,25")).toBeInTheDocument();
});

it("conserva valuta e unità MT5 e mostra i campi terminale disponibili", async () => {
  fetcher.mockImplementation(async (url: string) => {
    const c =
      new URL(url, "http://localhost").searchParams.get("context") ?? "demo";
    if (url.includes("/backtest"))
      return new Response(
        JSON.stringify({
          api_version: "1",
          context: "mt5",
          symbol: "AAPL",
          source: "Terminal",
          strategy: "sma",
          parameters: { short_window: 10, long_window: 30 },
          metrics: {},
          equity: [
            { time: 1700000000, value: 100 },
            { time: 1700086400, value: 101 },
          ],
          trades: [],
        }),
      );
    return new Response(
      JSON.stringify(
        url.includes("/state")
          ? {
              ...state,
              context: c,
              account: { cash: 100, equity: 101, currency: "EUR" },
              positions: [
                {
                  symbol: "AAPL",
                  volume: 2,
                  price_open: 90,
                  price_current: 95,
                  profit: 10,
                },
              ],
              orders: [],
            }
          : url.includes("/instruments")
            ? { api_version: "1", instruments: [] }
            : url.includes("/market")
              ? {
                  api_version: "1",
                  context: c,
                  symbol: "AAPL",
                  interval: "1Day",
                  status: "ready",
                  source: "MetaTrader 5 terminal",
                  bars: [],
                  quote: null,
                }
              : url.includes("/proposal")
                ? {
                    context: "demo", symbol: "AAPL", interval: "1Day",
                      direction: "WAIT",
                    validation_state: "NO_TRADE",
                    reason: "Fixture",
                  }
                : { api_version: "1", status: "ready" },
      ),
    );
  });
  render(<App />);
  await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
  await openPanel(/ordini e storico/i);
  expect(await screen.findByText(/^101,00\s€$/)).toBeInTheDocument();
  expect(screen.getByText(/^100,00\s€$/)).toBeInTheDocument();
  expect(screen.getByText("Volume · lotti")).toBeInTheDocument();
  expect(screen.getByText("2")).toBeInTheDocument();
  expect(screen.getByText("90")).toBeInTheDocument();
  expect(screen.getByText("95")).toBeInTheDocument();
  expect(screen.getByText("10")).toBeInTheDocument();
  expect(screen.getByText("P/L · EUR")).toBeInTheDocument();
  expect(screen.getByText("Prezzo · N/D")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Backtest" }));
  await userEvent.click(
    screen.getByRole("button", { name: "Esegui backtest" }),
  );
  expect(
    await screen.findByRole("img", { name: /Equity del backtest/ }),
  ).toHaveAccessibleName(/valuta strumento N\/D/);
});

it.each([undefined, 'invalid', '2020-01-01T00:00:00Z'])('blocca BUY senza scadenza valida futura %s', async (expires_at) => {
  const original = fetcher.getMockImplementation()!;
  fetcher.mockImplementation(async (url: string, init: RequestInit) => url.includes('/proposal')
    ? new Response(JSON.stringify({ api_version: '1', context: 'demo', symbol: 'AAPL', interval: '1Day', direction: 'BUY', validation_state: 'PAPER_PROPOSAL', reason: 'fixture', expires_at, entry: 120 }))
    : original(url, init));
  render(<App />);
  expect(await screen.findByText('NO_TRADE')).toBeInTheDocument();
  expect(screen.queryByText('BUY')).not.toBeInTheDocument();
  expect(screen.queryByText('120')).not.toBeInTheDocument();
});

it('non sovrappone cicli quando il bootstrap è ancora in corso', async () => {
  const original = fetcher.getMockImplementation()!;
  let sessions = 0;
  fetcher.mockImplementation(async (url: string, init: RequestInit) => {
    if (url.includes('/session')) { sessions++; return new Promise<Response>(() => {}); }
    return original(url, init);
  });
  vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] });
  try {
    render(<App />);
    const { act } = await import('@testing-library/react');
    await act(async () => { await vi.advanceTimersByTimeAsync(45000); });
    expect(sessions).toBe(1);
  } finally { vi.useRealTimers(); }
});

it('mostra metriche contabili già disponibili e dichiara il backtest senza OOS', async () => {
  const original = fetcher.getMockImplementation()!;
  fetcher.mockImplementation(async (url: string, init: RequestInit) => url.includes('/state')
    ? new Response(JSON.stringify({ ...state, context: 'demo', account: {currency:'USD', total_pnl: 321, market_value: 456, fees: 1.2, slippage: 2.3, spread: 3.4, daily_realized_pnl: 12, pnl_day:'2026-11-16', pnl_timezone:'UTC'} }))
    : original(url, init));
  render(<App />);
  expect(await screen.findByText(/^321,00\sUSD$/)).toBeInTheDocument();
  expect(screen.getByText(/^456,00\sUSD$/)).toBeInTheDocument();
  expect(screen.getByText(/^12,00\sUSD$/)).toBeInTheDocument();
  expect(screen.getByText(/^1,20\sUSD$/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Backtest" }));
  expect(screen.getByText(/OOS non eseguito/)).toBeInTheDocument();
});

it('mostra lo stato dry-run del backend e invia un ciclo esplicito con richiesta identificata', async () => {
  const original = fetcher.getMockImplementation()!;
  let cycle = false;
  fetcher.mockImplementation(async (url: string, init: RequestInit) => {
    if (url.includes('/automation')) {
      const body = JSON.parse(init.body as string);
      expect(body.command).toBe('cycle'); expect(body.context).toBe('demo');
      expect(body.request_id).toMatch(/^[0-9a-f-]{36}$/);
      cycle = true;
    }
    if (url.includes('/state') || url.includes('/automation')) return new Response(JSON.stringify({...state, context:'demo', automation:{state:'RUNNING', mode:'dry-run', execution_enabled:false, reason:'Solo analisi offline', proposals:cycle ? 2 : 1, intents:0, reconciliation:'none'}}));
    return original(url, init);
  });
  render(<App />);
  await openPanel("Automazione");
  expect(await screen.findByText('RUNNING')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', {name:'Esegui ciclo dry-run'}));
  expect(await screen.findByText('2')).toBeInTheDocument();
  expect(cycle).toBe(true);
  expect(screen.queryByText('Automazione ferma')).not.toBeInTheDocument();
});

it('riprende una registrazione incerta dopo rimontaggio conservando quantità e chiave', async () => {
  localStorage.clear();
  localStorage.setItem('aitb-pending-trade-demo', JSON.stringify({payload:JSON.stringify({context:'demo',symbol:'MSFT',side:'sell',quantity:3}),idempotency_key:'9d18dcad-e25a-42d7-964a-e8755a3b2a42'}));
  const original=fetcher.getMockImplementation()!;
  let posted: Record<string,unknown> | null=null;
  fetcher.mockImplementation(async (url:string,init:RequestInit)=>{
    if(url.includes('/local-trades')) {posted=JSON.parse(init.body as string); return new Response(JSON.stringify({...state,context:'demo',account:{cash:100}}));}
    if(url.includes('/state')) return new Response(JSON.stringify({...state,context:'demo',account:{cash:100}}));
    return original(url,init);
  });
  render(<App/>);
  await openPanel(/ordini e storico/i);
  await userEvent.click(await screen.findByRole('button',{name:'Riprova registrazione incerta'}));
  await waitFor(()=>expect(posted).toEqual({context:'demo',symbol:'MSFT',side:'sell',quantity:3,idempotency_key:'9d18dcad-e25a-42d7-964a-e8755a3b2a42'}));
  expect(localStorage.getItem('aitb-pending-trade-demo')).toBeNull();
});

it('disabilita transizioni dry-run non ammesse dallo stato corrente', async () => {
  const original=fetcher.getMockImplementation()!;
  fetcher.mockImplementation(async (url:string,init:RequestInit)=>url.includes('/state')
    ? new Response(JSON.stringify({...state,context:'demo',automation:{state:'STOPPED',mode:'dry-run',execution_enabled:false}}))
    : original(url,init));
  render(<App/>);
  await openPanel("Automazione");
  expect(await screen.findByRole('button',{name:'Avvia dry-run'})).toBeEnabled();
  expect(screen.getByRole('button',{name:'Pausa dry-run'})).toBeDisabled();
  expect(screen.getByRole('button',{name:'Esegui ciclo dry-run'})).toBeDisabled();
});

it('mantiene il motivo NO_TRADE del gate senza inventare una scadenza', async () => {
  const original=fetcher.getMockImplementation()!;
  fetcher.mockImplementation(async (url:string,init:RequestInit)=>url.includes('/proposal')
    ? new Response(JSON.stringify({api_version:'1',context:'demo',symbol:'AAPL',interval:'1Day',direction:'WAIT',validation_state:'NO_TRADE',reason:'Synthetic data blocked by operational gate.',expires_at:null}))
    : original(url,init));
  render(<App/>);
  expect(await screen.findByText('Synthetic data blocked by operational gate.')).toBeInTheDocument();
  expect(screen.queryByText('Proposta scaduta: richiedi un aggiornamento.')).not.toBeInTheDocument();
});


describe("pannelli analisi ridimensionabili", () => {
  it("salva la ripartizione senza richieste finanziarie e la recupera al riavvio UI", async () => {
    const first = render(<App />);
    await screen.findByText("Paper non configurato");
    const slider = screen.getByRole("slider", {name: "Larghezza relativa del grafico"});
    expect(slider).toHaveAttribute("type", "range");
    fireEvent.change(slider, {target: {value: "72"}});
    expect(screen.getByRole("region", {name: "Analisi di mercato"})).toHaveStyle({"--analysis-main": "72fr", "--analysis-side": "28fr"});
    expect(localStorage.getItem("aitb-analysis-width")).toBe("72");
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "POST").every(([url]) => String(url).includes("/preferences"))).toBe(true);
    first.unmount();
    render(<App />);
    expect(screen.getByRole("slider", {name: "Larghezza relativa del grafico"})).toHaveValue("72");
  });

  it.each(["NaN", "Infinity", "", "9", "99", "70px"])("ignora una preferenza invalida: %s", (value) => {
    localStorage.setItem("aitb-analysis-width", value);
    render(<App />);
    expect(screen.getByRole("slider", {name: "Larghezza relativa del grafico"})).toHaveValue("68");
  });

  it("resta utilizzabile quando lo storage delle preferenze è indisponibile", async () => {
    const denied = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {throw new Error("Storage denied");});
    try {
      render(<App />);
      await screen.findByText("Paper non configurato");
      fireEvent.change(screen.getByRole("slider", {name: "Larghezza relativa del grafico"}), {target:{value:"60"}});
      expect(screen.getByRole("region", {name: "Analisi di mercato"})).toHaveStyle({"--analysis-main":"60fr"});
    } finally {denied.mockRestore();}
  });
});

describe("preferenze durevoli del backend", () => {
  it("attende il caricamento prima di salvare senza perdere le altre preferenze", async () => {
    const base=fetcher.getMockImplementation()!;
    let release: (response:Response)=>void = () => {};
    fetcher.mockImplementation(async (url:string,init?:RequestInit)=>url.includes('/preferences') && init?.method !== 'POST'
      ? new Promise<Response>(resolve=>{release=resolve;}) : base(url,init));
    render(<App />);
    await screen.findByText('Paper non configurato');
    expect(screen.getByRole('slider',{name:'Larghezza relativa del grafico'})).toBeDisabled();
    release(new Response(JSON.stringify({api_version:'1',stored:true,preferences:{theme:'light',density:'compact',analysis_width:71}})));
    await waitFor(()=>expect(screen.getByRole('slider',{name:'Larghezza relativa del grafico'})).toBeEnabled());
    fireEvent.change(screen.getByRole('slider',{name:'Larghezza relativa del grafico'}),{target:{value:'72'}});
    await waitFor(()=>expect(fetcher.mock.calls.some(([,init])=>init?.method==='POST')).toBe(true));
    const write=fetcher.mock.calls.find(([,init])=>init?.method==='POST')!;
    expect(JSON.parse(String(write[1]?.body))).toEqual({theme:'light',density:'compact',analysis_width:72});
  });

  it("recupera le preferenze senza dipendere dallo storage della porta e senza POST all'avvio", async () => {
    const base = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(async (url: string, init?: RequestInit) => url.includes('/preferences')
      ? new Response(JSON.stringify({api_version:'1', stored:true, preferences:{theme:'dark',density:'compact',analysis_width:71}}))
      : base(url, init));
    render(<App />);
    // Stored value differs from the light default, so this proves it came from the backend.
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe('dark'));
    expect(document.documentElement.dataset.density).toBe('compact');
    expect(screen.getByRole('slider', {name:'Larghezza relativa del grafico'})).toHaveValue('71');
    expect(fetcher.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false);
  });

  it("serializza e accorpa le modifiche mentre una scrittura è in corso", async () => {
    const base = fetcher.getMockImplementation()!;
    const writes: Record<string, unknown>[] = [];
    let release: (r:Response) => void = () => {};
    fetcher.mockImplementation(async (url:string, init?:RequestInit) => {
      if (url.includes('/preferences') && init?.method === 'POST') {
        const preferences=JSON.parse(String(init.body));
        writes.push(preferences);
        if (writes.length === 1) return new Promise<Response>(resolve => {release=resolve;});
        return new Response(JSON.stringify({api_version:'1',preferences,stored:true}));
      }
      return base(url,init);
    });
    render(<App />);
    await screen.findByText('Paper non configurato');
    const slider=screen.getByRole('slider',{name:'Larghezza relativa del grafico'});
    fireEvent.change(slider,{target:{value:'70'}});
    fireEvent.change(slider,{target:{value:'71'}});
    fireEvent.change(slider,{target:{value:'72'}});
    await waitFor(()=>expect(writes).toHaveLength(1));
    release(new Response(JSON.stringify({api_version:'1',preferences:writes[0],stored:true})));
    await waitFor(()=>expect(writes).toHaveLength(2));
    expect(writes[1]).toEqual({theme:'light',density:'comfortable',analysis_width:72});
    expect(fetcher.mock.calls.filter(([, init])=>init?.method==='POST').every(([url])=>String(url).includes('/preferences'))).toBe(true);
  });

  it("segnala la preferenza non salvata senza bloccare i dati o cambiare il capitale", async () => {
    const base=fetcher.getMockImplementation()!;
    fetcher.mockImplementation(async (url:string,init?:RequestInit)=>url.includes('/preferences') && init?.method==='POST'
      ? new Response(JSON.stringify({detail:'Unavailable'}),{status:503}) : base(url,init));
    render(<App />);
    await screen.findByText('Paper non configurato');
    fireEvent.change(screen.getByRole('slider',{name:'Larghezza relativa del grafico'}),{target:{value:'70'}});
    expect(await screen.findByText(/Preferenze non salvate/)).toBeInTheDocument();
    expect(screen.getByRole('slider',{name:'Larghezza relativa del grafico'})).toHaveValue('70');
    expect(screen.getAllByText('N/D').length).toBeGreaterThan(0);
  });
});
describe("pagine aggiunte per la dismissione di Streamlit", () => {
  const withRoutes = (routes: Record<string, unknown>) => {
    const base = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(async (url: string, init?: RequestInit) => {
      const hit = Object.keys(routes).find((path) => url.includes(path));
      return hit ? new Response(JSON.stringify(routes[hit])) : base(url, init);
    });
  };
  it("Stato sistema mostra contesti e invio ordini disabilitato", async () => {
    withRoutes({"/system": {api_version: "1", status: "ready", service_version: "0.1.0", python: "3.11.18", platform: "Darwin arm64",
      started_at: "2026-11-24T10:00:00+00:00", uptime_seconds: 12.5, order_submission: "disabled",
      contexts: {demo: {connection: "local", ledger: "absent", automation: "STOPPED"}, paper: {connection: "busy", ledger: "not_applicable", automation: "N/D"}}}});
    render(<App />);
    await openPanel("Stato sistema");
    await waitFor(() => expect(screen.getByText(/Occupato \(lettura broker in corso\)/)).toBeInTheDocument());
    expect(screen.getByText("Invio ordini: disabilitato")).toBeInTheDocument();
    expect(screen.getByText("Non creato")).toBeInTheDocument();
    expect(screen.getByText("0.1.0")).toBeInTheDocument();
    expect(screen.getByText("Darwin arm64")).toBeInTheDocument();
  });
  it("Stato sistema rifiuta una risposta che non dichiara invio disabilitato", async () => {
    withRoutes({"/system": {api_version: "1", status: "ready", service_version: "0.1.0", python: "3", platform: "x",
      started_at: "x", uptime_seconds: 1, order_submission: "enabled", contexts: {}}});
    render(<App />);
    await openPanel("Stato sistema");
    await waitFor(() => expect(screen.getByText(/Risposta del servizio non valida/)).toBeInTheDocument());
  });
  it("Watchlist mostra N/D senza dati e non inventa prezzi", async () => {
    withRoutes({"/watchlist": {api_version: "1", symbols: ["AAPL"], stored: false}});
    render(<App />);
    await openPanel("Watchlist");
    await waitFor(() => expect(screen.getByText("Feed non disponibile")).toBeInTheDocument());
    const row = screen.getByRole("row", { name: /AAPL/ });
    expect(row.textContent).toContain("N/D");
    expect(screen.getByRole("button", { name: "Rimuovi" })).toBeInTheDocument();
    expect(screen.getByText(/ogni strumento ha una serie generata propria/)).toBeInTheDocument();
  });
  it("walk-forward mostra i fold fuori campione restituiti dal motore", async () => {
    withRoutes({"/walk-forward": {api_version: "1", source: "synthetic-demo", selection_metric: "training net return", training_bars: 66,
      test_bars: 33, step_bars: 33, sample: {start: "2026-01-01T00:00:00+00:00", end: "2026-07-01T00:00:00+00:00", bars: 200},
      folds: [{train_start: "2026-01-01T00:00:00+00:00", train_end: "2026-03-01T00:00:00+00:00", test_start: "2026-03-02T00:00:00+00:00",
        test_end: "2026-04-01T00:00:00+00:00", parameters: {short_window: 3, long_window: 6}, in_sample_return_pct: 1.5, in_sample_trades: 2,
        out_of_sample: {return_pct: -0.5, total_trades: 3, max_drawdown_pct: 1.2, sharpe_ratio: null}}],
      excluded: [{train_start: "x", train_end: "x", test_start: "2026-05-01T00:00:00+00:00", test_end: "2026-06-01T00:00:00+00:00", reason: "Nessun trade nel training"}]}});
    render(<App />);
    await userEvent.click(screen.getByRole("button", { name: "Backtest" }));
    await userEvent.click(screen.getByRole("button", { name: "Esegui walk-forward" }));
    await waitFor(() => expect(screen.getByText("3/6")).toBeInTheDocument());
    expect(screen.getByText(/Nessun trade nel training/)).toBeInTheDocument();
    expect(screen.getByRole("row", { name: /3\/6/ }).textContent).toContain("N/D");
  });
});
describe("MetaTrader 5 in sola lettura", () => {
  const withRoutes = (routes: Record<string, unknown>) => {
    const base = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(async (url: string, init?: RequestInit) => {
      const hit = Object.keys(routes).find((path) => url.includes(path));
      return hit ? new Response(JSON.stringify(routes[hit])) : base(url, init);
    });
  };
  it("un errore di lettura MT5 non viene mostrato come conto vuoto", async () => {
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    await openPanel(/ordini e storico/i);
    await waitFor(() => expect(screen.getByText(/questo non significa che il conto/)).toBeInTheDocument());
    expect(screen.getByText(/N\/D: lettura non riuscita/)).toBeInTheDocument();
  });
  it("mostra i campi del conto MT5 collegato, con N/D per quelli assenti", async () => {
    withRoutes({"/state": {...{api_version: "1", context: "mt5", positions: [], orders: [], trades: [], automation: {state: "STOPPED"}},
      connection: {status: "connected", reason: "Windows terminal read-only"},
      account: {cash: 1000, balance: 1000, equity: 1010, profit: 10, margin: 50, margin_free: 960, margin_level: null,
        currency: "EUR", server: "Demo-Server", source: "MetaTrader 5 terminal", updated_at: "2026-11-24T10:00:00+00:00"}}});
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    await openPanel(/ordini e storico/i);
    await waitFor(() => expect(screen.getByText("Demo-Server")).toBeInTheDocument());
    expect(screen.getByText("Collegato")).toBeInTheDocument();
    const level = screen.getByText("Livello margine").closest("article")!;
    expect(level.textContent).toContain("N/D");
    const accountType = screen.getByText("Tipo conto").closest("article")!;
    expect(accountType.textContent).toContain("N/D");
    expect(accountType.textContent).toContain("modalità conto non restituita");
    expect(screen.getByText(/0 ordini pendenti/)).toBeInTheDocument();
  });
  it("dopo la verifica MT5 mostra la diagnostica senza credenziali", async () => {
    withRoutes({"/diagnostics/mt5": {api_version: "1", state: "unavailable", reason: "Terminal initialization failed (MT5 -10005: IPC timeout).",
      phase: "initialize", error_type: "mt5", mt5_error: [-10005, "IPC timeout"], elapsed_ms: 5003, request_id: "abc123",
      worker: {pid: 4242, executable: "python.exe", python: "3.11.9", startup_ms: 7300}, at: "2026-11-24T10:00:00+00:00"}});
    render(<App />);
    await openPanel("Connessioni e diagnostica MT5");
    await userEvent.click(screen.getByRole("button", { name: "Verifica MetaTrader 5" }));
    await waitFor(() => expect(screen.getByText("Ultimo tentativo MetaTrader 5")).toBeInTheDocument());
    expect(screen.getByText("-10005 · IPC timeout")).toBeInTheDocument();
    expect(screen.getByText("7300 ms")).toBeInTheDocument();
    expect(screen.getByText("initialize")).toBeInTheDocument();
  });
  const mt5State = (balance: number, currency: string | null = "EUR") => ({api_version: "1", context: "mt5", positions: [], orders: [], trades: [],
    automation: {state: "STOPPED", context: "mt5", execution_enabled: false},
    connection: {status: "connected", reason: "Windows terminal read-only"},
    account: currency === null ? null : {cash: balance, balance, equity: balance + 1.5, profit: 1.5, margin: 0, margin_free: balance + 1.5,
      margin_level: null, currency, server: "Broker-Demo", company: "Broker Ltd", trade_mode: "demo",
      source: "MetaTrader 5 terminal", updated_at: "2026-11-30T09:00:00+00:00"}});
  const demoState = {api_version: "1", context: "demo", positions: [], orders: [], trades: [],
    automation: {state: "STOPPED", context: "demo"}, connection: {status: "local", reason: "Local ledger"},
    account: {cash: 10000, equity: 10000, initial_cash: 10000, currency: "USD", source: "local-simulation"}};
  it("mostra l'unità prezzo N/D con il motivo se l'API MT5 non fornisce la valuta dello strumento", async () => {
    withRoutes({
      "/state": mt5State(99.81, "USD"),
      "/market": {
        api_version: "1",
        context: "mt5",
        symbol: "XAUUSD",
        interval: "1Day",
        status: "ready",
        source: "MetaTrader 5 terminal",
        bars: [],
        quote: null,
        metadata: {},
      },
    });
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");

    expect(await screen.findByText(/l'API MT5 non restituisce un metadata\.price_currency valido/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "XAUUSD / N/D" })).toBeInTheDocument();
  });
  it("usa solo il codice valuta prezzo valido restituito nei metadati MT5", async () => {
    withRoutes({
      "/state": mt5State(99.81, "USD"),
      "/market": {
        api_version: "1",
        context: "mt5",
        symbol: "XAUUSD",
        interval: "1Day",
        status: "ready",
        source: "MetaTrader 5 terminal",
        bars: [],
        quote: null,
        metadata: { price_currency: "GBP" },
      },
    });
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");

    expect(await screen.findByRole("heading", { name: "XAUUSD / GBP" })).toBeInTheDocument();
    expect(screen.queryByText(/price_currency valido/)).not.toBeInTheDocument();
  });
  it("schermata unica: avviso ordini disabilitati e arresto di emergenza sempre visibili", async () => {
    withRoutes({"/state?context=demo": demoState, "/automation": demoState});
    render(<App />);
    for (const section of ["Conto", "Grafico", "Segnali", "Rischio", "Backtest", "Stato"]) {
      await userEvent.click(screen.getByRole("button", { name: section }));
      expect(screen.getByText("Invio ordini disabilitato")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Arresto di emergenza/ })).toBeInTheDocument();
    }
    await userEvent.click(screen.getByRole("button", { name: /Arresto di emergenza/ }));
    await waitFor(() => expect(document.querySelector(".emergency [role=status]")?.textContent).toBe("Automazione ferma"));
    const call = fetcher.mock.calls.find(([url, init]) => String(url).includes("/automation") && (init as RequestInit | undefined)?.method === "POST")!;
    expect(JSON.parse(String((call[1] as RequestInit).body))).toMatchObject({context: "demo", command: "stop"});
  });
  it("arresto d'emergenza MT5 conferma errori in italiano senza mostrare dettagli tecnici", async () => {
    const original = fetcher.getMockImplementation()!;
    let payload: Record<string, unknown> | null = null;
    fetcher.mockImplementation(async (url: string, init?: RequestInit) => {
      if (url.includes("/automation") && init?.method === "POST") {
        payload = JSON.parse(String(init.body));
        return new Response(JSON.stringify({ detail: "Invalid request parameters." }), { status: 422 });
      }
      return original(url, init);
    });
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    await userEvent.click(screen.getByRole("button", { name: /Arresto di emergenza/ }));
    expect(await screen.findByText("Arresto non confermato. Verifica lo stato dell'automazione prima di proseguire.")).toBeInTheDocument();
    expect(payload).toMatchObject({ context: "mt5", command: "stop" });
    expect(screen.queryByText(/Invalid request parameters/)).not.toBeInTheDocument();
  });
  it("in MT5 la sezione Segnali mostra solo i segnali MT5 di analisi senza chiedere proposte", async () => {
    const original = fetcher.getMockImplementation()!;
    const requests: string[] = [];
    fetcher.mockImplementation(async (url: string, init?: RequestInit) => {
      requests.push(String(url));
      return original(url, init);
    });
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    await userEvent.click(screen.getByRole("button", { name: "Segnali" }));
    expect(within(document.getElementById("segnali")!).getByRole("region", { name: "Segnali MT5" })).toBeInTheDocument();
    expect(within(document.getElementById("segnali")!).queryByText(/Proposta/)).not.toBeInTheDocument();
    expect(requests.some((url) => url.includes("/proposal?context=mt5"))).toBe(false);
  });
  it("traduce in italiano il riepilogo tecnico dell'osservazione MT5", async () => {
    withRoutes({"/state?context=mt5": {
      ...mt5State(99.81),
      connection: { status: "connected", reason: "Windows terminal read-only; account observation is not a broker timestamp." },
    }});
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    expect(await screen.findByText("Lettura del conto dal terminale Windows in sola lettura; non certifica l'orario del broker.")).toBeInTheDocument();
  });
  it("semaforo eventi sempre visibile con il motivo", async () => {
    withRoutes({"/state?context=demo": demoState, "/events": {api_version: "1", level: "BLOCCO", reason: "BLOCCO: NFP USA until 14:00.", active: []}});
    render(<App />);
    const chip = await screen.findByText("Eventi: BLOCCO", {}, {timeout: 4000});
    expect(chip.getAttribute("title")).toContain("NFP USA");
  });
  it("schermata unica: pannelli a scomparsa montati solo quando aperti", async () => {
    withRoutes({"/state?context=demo": demoState});
    render(<App />);
    await screen.findByText(/^Strategie e backtest/);
    expect(screen.queryByRole("button", { name: "Esegui backtest" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByText(/^Strategie e backtest/));
    expect(await screen.findByRole("button", { name: "Esegui backtest" })).toBeInTheDocument();
  });
  it("MT5 agganciato all'avvio dal servizio: la schermata passa da sola a MT5/XAUUSD", async () => {
    withRoutes({"/system": {api_version: "1", status: "ready", service_version: "0.1.0", python: "3", platform: "Windows",
      started_at: "2026-12-14T10:00:00+00:00", uptime_seconds: 3, order_submission: "disabled",
      contexts: {mt5: {connection: "connected", ledger: "not_applicable", automation: "STOPPED"}}},
      "/state?context=demo": demoState, "/state?context=mt5": mt5State(99.81)});
    render(<App />);
    await waitFor(() => expect((screen.getByLabelText("Contesto") as HTMLSelectElement).value).toBe("mt5"), {timeout: 4000});
    expect(screen.getByText("MT5: collegato")).toBeInTheDocument();
    await waitFor(() => expect(fetcher.mock.calls.some(([url]) => String(url).includes("/market?context=mt5") && String(url).includes("symbol=XAUUSD"))).toBe(true));
  });
  it("accesso manuale Demo: invia numero, server e password una volta, poi svuota il campo", async () => {
    withRoutes({"/state?context=demo": demoState, "/state?context=mt5": mt5State(99.81), "/connections/mt5/login": mt5State(99.81)});
    render(<App />);
    await openPanel("Connessioni e diagnostica MT5");
    await userEvent.click(screen.getByText("Accesso manuale (solo conto Demo)"));
    await userEvent.type(screen.getByLabelText("Numero conto"), "5012345");
    await userEvent.type(screen.getByLabelText("Server"), "TenTrade-Server");
    await userEvent.type(screen.getByLabelText("Password"), "fixture-pw");
    await userEvent.click(screen.getByRole("button", { name: "Accedi al conto Demo" }));
    await waitFor(() => expect((screen.getByLabelText("Contesto") as HTMLSelectElement).value).toBe("mt5"));
    const call = fetcher.mock.calls.find(([url]) => String(url).includes("/connections/mt5/login"))!;
    expect(JSON.parse(String((call[1] as RequestInit).body))).toEqual({login: 5012345, server: "TenTrade-Server", password: "fixture-pw", remember: false});
    expect((screen.getByLabelText("Password") as HTMLInputElement).value).toBe("");
  });
  it("dopo la verifica MT5 riuscita passa al conto MT5 in euro, non al conto virtuale Demo", async () => {
    withRoutes({"/state?context=demo": demoState, "/state?context=mt5": mt5State(2534.18), "/connections/mt5": mt5State(2534.18)});
    render(<App />);
    expect(await screen.findAllByText(/^10\.000,00\sUSD$/)).not.toHaveLength(0);
    await openPanel("Connessioni e diagnostica MT5");
    await userEvent.click(screen.getByRole("button", { name: "Verifica MetaTrader 5" }));
    await waitFor(() => expect((screen.getByLabelText("Contesto") as HTMLSelectElement).value).toBe("mt5"));
    await userEvent.click(screen.getByRole("button", { name: "Conto" }));
    const balance = (await screen.findByText("Balance")).closest("article")!;
    await waitFor(() => expect(balance.textContent?.replace(/\s/g, " ")).toContain("2.534,18 €"));
    expect(screen.getByText("Equity").closest("article")!.textContent?.replace(/\s/g, " ")).toContain("2.535,68 €");
    expect(screen.getByText("Broker Ltd")).toBeInTheDocument();
    const accountType = screen.getByText("Tipo conto").closest("article")!;
    expect(accountType.textContent).toContain("Demo");
    expect(accountType.textContent).toContain("Modalità Demo verificata dal terminale MT5");
    expect(screen.queryByText(/10\.000,00/)).not.toBeInTheDocument();
    expect(fetcher.mock.calls.some(([url]) => String(url).includes("/market?context=mt5") && String(url).includes("symbol=XAUUSD"))).toBe(true);
  });
  it("aggiorna il saldo MT5 a ogni nuova snapshot", async () => {
    withRoutes({"/state": mt5State(1000)});
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    const balance = () => screen.getByText("Balance").closest("article")!.textContent?.replace(/\s/g, " ");
    await waitFor(() => expect(balance()).toContain("1.000,00 €"));
    withRoutes({"/state": mt5State(987.65)});
    await userEvent.click(screen.getByRole("button", { name: /Aggiorna dati/ }));
    await waitFor(() => expect(balance()).toContain("987,65 €"));
  });
  it("conto MT5 in USD: valuta nativa più controvalore EUR solo con cambio broker verificato", async () => {
    const usd = mt5State(1080.1, "USD");
    (usd.account as Record<string, unknown>).eur_conversion = {rate: 1.0801, pair: "EURUSD", source: "MetaTrader 5 terminal tick", timestamp: "2026-11-30T09:00:00+00:00"};
    withRoutes({"/state": usd});
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    const balance = () => screen.getByText("Balance").closest("article")!.textContent?.replace(/\s/g, " ") ?? "";
    await waitFor(() => expect(balance()).toContain("1.080,10 USD"));
    expect(balance()).toContain("≈ 1.000,00 €");
    expect(balance()).toContain("EURUSD 1,08010");
    const noRate = mt5State(1080.1, "USD");
    (noRate.account as Record<string, unknown>).eur_conversion = null;
    withRoutes({"/state": noRate});
    await userEvent.click(screen.getByRole("button", { name: /Aggiorna dati/ }));
    await waitFor(() => expect(balance()).toContain("Controvalore EUR: N/D"));
    expect(balance()).toContain("1.080,10 USD");
  });
  it("storico MT5 in scaricamento: messaggio dedicato, nessuna candela inventata", async () => {
    withRoutes({"/market?context=mt5": {api_version: "1", context: "mt5", symbol: "XAUUSD", interval: "1Day", status: "loading",
      reason: "History download in progress: the terminal is fetching XAUUSD 1Week from the broker (attempt 1/3).",
      source: null, as_of: null, quote: null, metadata: {}, indicators: [], bars: []}});
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    await userEvent.click(screen.getByRole("button", { name: "Grafico" }));
    expect(await screen.findByText(/Scaricamento dello storico in corso/)).toBeInTheDocument();
    expect(screen.getByText(/attempt 1\/3/)).toBeInTheDocument();
  });
  it("verifica rischio MT5 su richiesta: rifiuta il lotto minimo e spiega perché", async () => {
    withRoutes({"/state": mt5State(99.81), "/risk/mt5": {api_version: "1", context: "mt5", symbol: "XAUUSD", interval: "1Day", ok: false, lots: null,
      reason: "Minimum lot 0.01 with this stop risks 6.00 USD (6.0% of 99.81 USD), above the allowed 1.00 USD: refused, the size is not forced.",
      limits: {per_trade: 0.01, total_open: 0.03, daily_loss: 0.03},
      inputs: {equity: 99.81, currency: "USD", stop_distance: 6, open_risk: 0, loss_today: 0, volume_min: 0.01}}});
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    await userEvent.click(await screen.findByRole("button", { name: "Verifica rischio XAUUSD" }));
    expect(await screen.findByText(/Proposta non dimensionabile\. Minimum lot 0\.01/)).toBeInTheDocument();
    expect(screen.getByText(/1% per operazione/)).toBeInTheDocument();
  });
  it("segnali MT5 con SL/TP e costi del simbolo, ordini disabilitati", async () => {
    withRoutes({"/state": mt5State(99.81), "/signals/mt5": {api_version: "1", context: "mt5", symbol: "XAUUSD", interval: "1Day", status: "ready",
      reason: "1 of 5 strategies signal on the last closed bar; analysis only, no order is sent.", as_of: "2026-12-14T12:00:00+00:00",
      order_submission: "disabled", quote: {bid: 2650.1, ask: 2650.4, timestamp: "2026-12-14T12:00:00+00:00", source: "MetaTrader 5 terminal tick"},
      costs: {spread: 0.3, spread_points: 30, volume_min: 0.01, volume_step: 0.01, point: 0.01, point_value_per_lot: 1, tick_value_per_lot: 1, atr14: 4.2, currency: "account currency"},
      signals: [{strategy: "breakout", direction: "BUY", bar_time: "2026-12-13T00:00:00+00:00", price: 2650.4, stop_loss: 2644.1, take_profit: 2663, reason: "Close broke the 20-bar high (resistance)."},
        {strategy: "rsi", direction: "NEUTRAL", bar_time: "2026-12-13T00:00:00+00:00", price: null, stop_loss: null, take_profit: null, reason: "No rule triggered on the last closed bar."}]}});
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    await userEvent.click(await screen.findByRole("button", { name: "Segnali e costi XAUUSD" }));
    expect(await screen.findByText("ACQUISTO")).toBeInTheDocument();
    expect(screen.getByText("NEUTRO")).toBeInTheDocument();
    expect(screen.getByText(/lotto minimo 0,01/)).toBeInTheDocument();
    expect(screen.getByText(/invio ordini disabilitato/)).toBeInTheDocument();
    expect(screen.getByText(/1 strategia su 5 ha generato un segnale sull'ultima candela chiusa/)).toBeInTheDocument();
    expect(screen.getByRole("table").closest(".signals-table-scroll")).toBeInTheDocument();
  });
  it("conto MT5 non leggibile: N/D, mai il capitale virtuale", async () => {
    withRoutes({"/state?context=demo": demoState, "/state?context=mt5": {...mt5State(0, null), connection: {status: "unavailable", reason: "Worker timed out."}}});
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    await waitFor(() => expect(screen.getAllByText(/Worker timed out/).length).toBeGreaterThan(0));
    expect(screen.getByText("Balance").closest("article")!.textContent).toContain("N/D");
    expect(screen.queryByText(/10\.000/)).not.toBeInTheDocument();
  });
  it("tick live assente: le candele restano e il motivo è visibile", async () => {
    withRoutes({"/market?context=mt5": {api_version: "1", context: "mt5", symbol: "XAUUSD", interval: "1Day", status: "ready",
      reason: "Historical bars available; live quote unavailable: Terminal quote is stale (+7200 s vs UTC).",
      source: "MetaTrader 5 terminal", as_of: "2026-11-30T09:00:00+00:00", quote: null, metadata: {price_digits: 5, clock: {offset_s: 3600, residual_s: 235, symbol: "XAUUSD", measured_at: "2026-12-04T10:00:00+00:00"}}, indicators: [],
      bars: [{time: 1764460800, open: 1.08341, high: 1.0836, low: 1.0833, close: 1.08345, volume: 10},
        {time: 1764547200, open: 1.08345, high: 1.08361, low: 1.0834, close: 1.08347, volume: 12}]}});
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    await userEvent.click(screen.getByRole("button", { name: "Grafico" }));
    await waitFor(() => expect(screen.getByText(/live quote unavailable/)).toBeInTheDocument());
    expect(screen.getAllByText(/1,08347/).length).toBeGreaterThan(0);
    expect(screen.getByText(/^Bid N\/D/)).toBeInTheDocument();
    expect(screen.getByText(/Ora server MT5: UTC\+1 .*scarto orologio PC \+235 s/)).toBeInTheDocument();
  });
  it("mercato chiuso: offset riusato mostrato come NON VERIFICATO con la data, segnali bloccati", async () => {
    withRoutes({"/market?context=mt5": {api_version: "1", context: "mt5", symbol: "XAUUSD", interval: "1Day", status: "ready",
      reason: "Historical bars placed in UTC with the server offset last measured 2026-12-11T10:00:00+00:00 (not verified now: no live tick, market closed); signals blocked.",
      source: "MetaTrader 5 terminal", as_of: "2026-12-13T09:00:00+00:00", quote: null,
      metadata: {price_digits: 2, clock: {offset_s: 7200, residual_s: -0.1, symbol: "XAUUSD", measured_at: "2026-12-11T10:00:00+00:00", server: "S", verified: false}}, indicators: [],
      bars: [{time: 1765447200, open: 2650, high: 2652, low: 2649, close: 2651, volume: 10}]}});
    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("Contesto"), "mt5");
    await userEvent.click(screen.getByRole("button", { name: "Grafico" }));
    expect(await screen.findByText(/Ora server MT5: UTC\+2 NON VERIFICATA .*segnali bloccati/)).toBeInTheDocument();
  });
});

it("guida alla creazione del conto virtuale invece di mostrare solo N/D", async () => {
  render(<App />);
  const go = await screen.findByRole("button", { name: /Crea conto virtuale →/ });
  expect(screen.getByText(/Nessun conto virtuale in Demo/)).toBeInTheDocument();
  await userEvent.click(go);
  expect(await screen.findByRole("button", { name: "Crea conto virtuale" })).toBeInTheDocument();
});

describe("V1.1 pagina unica", () => {
  it("la barra laterale porta alle sei sezioni della stessa pagina, senza le vecchie pagine", async () => {
    render(<App />);
    const nav = screen.getByRole("navigation");
    expect(within(nav).getAllByRole("button").map((b) => b.textContent?.trim())).toEqual(
      ["◈Conto", "⌁Grafico", "↗Segnali", "▣Rischio", "▥Backtest", "◉Stato"],
    );
    for (const id of ["conto", "grafico", "segnali", "rischio", "backtest", "stato"])
      expect(document.getElementById(id)).toBeInTheDocument();
    for (const old of ["Panoramica", "Portafoglio", "Mercati", "Watchlist", "Automazione"])
      expect(within(nav).queryByRole("button", { name: old })).not.toBeInTheDocument();
    await userEvent.click(within(nav).getByRole("button", { name: "Backtest" }));
    expect(document.getElementById("pannello-backtest")).toHaveAttribute("open");
    await waitFor(() => expect(document.activeElement).toBe(document.querySelector("#pannello-backtest > summary")));
    await userEvent.click(within(nav).getByRole("button", { name: "Rischio" }));
    await waitFor(() => expect(document.activeElement).toBe(document.getElementById("rischio")));
  });
  it("le animazioni si spengono dalle impostazioni e la scelta resta salvata", async () => {
    render(<App />);
    expect(document.documentElement.dataset.motion).toBe("on");
    await openPanel("Impostazioni");
    await userEvent.selectOptions(screen.getByLabelText("Animazioni"), "off");
    expect(document.documentElement.dataset.motion).toBe("off");
    expect(localStorage.getItem("aitb-motion")).toBe("off");
  });
  it("il rischio senza MT5 collegato spiega perché il lotto non è calcolato", async () => {
    render(<App />);
    expect(within(document.getElementById("rischio")!).getByText(/il contesto Demo non ha un conto broker/)).toBeInTheDocument();
    expect(within(document.getElementById("rischio")!).queryByRole("button", { name: /Verifica rischio/ })).not.toBeInTheDocument();
  });
});
