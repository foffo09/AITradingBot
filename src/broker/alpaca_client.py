from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

import pandas as pd

from config.settings import AppSettings
from src.broker.alpaca_transport import AlpacaSession
from src.utils.logging_config import configure_logging
from src.trading.paper_coordinator import PaperAccountCoordinator, PaperExecutionLease

try:
    from alpaca.common.rest import RESTClient
    from alpaca.data import CryptoHistoricalDataClient, StockHistoricalDataClient
    from alpaca.data.enums import DataFeed
    from alpaca.data.requests import (
        CryptoBarsRequest,
        CryptoLatestQuoteRequest,
        StockBarsRequest,
        StockLatestQuoteRequest,
    )
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
    from alpaca.trading.client import TradingClient
    from alpaca.trading.enums import (
        AssetClass,
        AssetStatus,
        OrderSide,
        OrderType,
        QueryOrderStatus,
        TimeInForce,
    )
    from alpaca.trading.requests import GetAssetsRequest, GetOrdersRequest, MarketOrderRequest
except Exception:  # pragma: no cover - environment fallback
    RESTClient = None
    CryptoHistoricalDataClient = None
    StockHistoricalDataClient = None
    StockBarsRequest = None
    CryptoBarsRequest = None
    CryptoLatestQuoteRequest = None
    StockLatestQuoteRequest = None
    TimeFrame = None
    TimeFrameUnit = None
    DataFeed = None
    TradingClient = None
    OrderSide = None
    OrderType = None
    TimeInForce = None
    QueryOrderStatus = None
    GetOrdersRequest = None
    MarketOrderRequest = None


class BrokerConnectionError(RuntimeError):
    """Raised when the broker cannot be reached or configured."""


class AlpacaClient:
    def __init__(self, settings: AppSettings | None = None):
        self.settings = settings or AppSettings.from_env()
        self.logger = configure_logging(self.settings.log_level)
        self.client = None
        self.market_data_client = None
        self.crypto_data_client = None
        self._paper_connection_verified = False
        self._paper_client_is_paper = False
        self._verified_account = None

        if (
            self.settings.trading_mode == "paper"
            and TradingClient
            and self.settings.alpaca_api_key
            and self.settings.alpaca_secret_key
        ):
            try:
                self.client = TradingClient(
                    self.settings.alpaca_api_key,
                    self.settings.alpaca_secret_key,
                    paper=True,
                )
                self._configure_transport(self.client, 'paper-api.alpaca.markets', read_only=False)
                self._paper_client_is_paper = True
            except Exception:  # pragma: no cover - defensive branch
                self.logger.warning("Failed to initialize the Alpaca Paper Trading client.")
                self.client = None

            try:
                if StockHistoricalDataClient:
                    self.market_data_client = StockHistoricalDataClient(
                        api_key=self.settings.alpaca_api_key,
                        secret_key=self.settings.alpaca_secret_key,
                    )
                    self._configure_transport(self.market_data_client, 'data.alpaca.markets', read_only=True)
            except Exception:  # pragma: no cover - market-data availability is independent
                self.logger.warning("Failed to initialize the Alpaca stock-data client.")
                self.market_data_client = None

            try:
                if CryptoHistoricalDataClient:
                    self.crypto_data_client = CryptoHistoricalDataClient(
                        api_key=self.settings.alpaca_api_key,
                        secret_key=self.settings.alpaca_secret_key,
                    )
                    self._configure_transport(self.crypto_data_client, 'data.alpaca.markets', read_only=True)
            except Exception:  # pragma: no cover - defensive branch
                self.logger.warning("Failed to initialize the Alpaca crypto-data client.")
                self.crypto_data_client = None

    @staticmethod
    def _configure_transport(client, host, *, read_only):
        # SDK internals are pinned and covered by transport tests; test doubles have no HTTP session.
        if RESTClient is not None and isinstance(client, RESTClient):
            client._session.close()
            client._session = AlpacaSession(host, read_only=read_only)
            client._retry = 2 if read_only else 0
            client._retry_wait = 1
            client._retry_codes = [429, 504]

    @staticmethod
    def _validate_account(account):
        if not isinstance(account, dict) and not hasattr(account, 'status'):
            raise BrokerConnectionError('Alpaca returned an unrecognized account response.')
        for field in ('cash', 'equity', 'buying_power', 'last_equity'):
            value = account.get(field) if isinstance(account, dict) else getattr(account, field, None)
            if value is None:
                continue
            try:
                valid = not isinstance(value, bool) and math.isfinite(float(value))
            except (ValueError, TypeError, OverflowError):
                valid = False
            if not valid:
                raise BrokerConnectionError(f'Alpaca returned an invalid {field} amount.')
        return account

    @staticmethod
    def _validate_collection(items, label):
        if not isinstance(items, list) or any(
            not isinstance(item, dict) and not hasattr(item, 'model_dump') for item in items
        ):
            raise BrokerConnectionError(f'Alpaca returned an unrecognized {label} response.')
        return items

    def is_connected(self) -> bool:
        return self._paper_connection_verified

    @property
    def paper_coordinator(self):
        if self.settings.paper_execution_scope != "single_host" or not self._paper_connection_verified:
            return None
        account = self._verified_account
        identity = account.get("id") if isinstance(account, dict) else getattr(account, "id", None)
        if not identity:
            return None
        return PaperAccountCoordinator(self.settings.paper_coordinator_directory, str(identity))

    @property
    def paper_client_configured(self) -> bool:
        return (
            self.client is not None
            and self.settings.trading_mode == "paper"
            and self.settings.paper_trading_enabled
            and self._paper_client_is_paper
        )

    @property
    def paper_client_is_paper(self) -> bool:
        return self._paper_client_is_paper and self.settings.trading_mode == "paper"

    def verify_connection(self) -> dict[str, Any]:
        # Verification is a read. paper_trading_enabled gates submission only (submit_order and the
        # automation re-check it); requiring it here made the read-only desktop monitor always fail.
        if (
            self.client is None
            or self.settings.trading_mode != "paper"
            or not self._paper_client_is_paper
        ):
            self._paper_connection_verified = False
            self._verified_account = None
            return {
                "status": "error" if self.settings.trading_mode == "paper" else "demo",
                "connected": False,
                "message": "A dedicated Alpaca Paper client is unavailable; no account connection is verified.",
                "mode": self.settings.trading_mode,
            }
        try:
            account = self._validate_account(self.client.get_account())
            account_status = getattr(account, "status", None)
            if isinstance(account, dict):
                account_status = account.get("status")
            account_status = str(getattr(account_status, "value", account_status) or "").lower()
            trading_blocked = (
                account.get("trading_blocked", False)
                if isinstance(account, dict)
                else getattr(account, "trading_blocked", False)
            )
            account_blocked = (
                account.get("account_blocked", False)
                if isinstance(account, dict)
                else getattr(account, "account_blocked", False)
            )
            if account_status != "active" or trading_blocked or account_blocked:
                raise BrokerConnectionError("Alpaca Paper account is not active and unblocked.")
            self._paper_connection_verified = True
            self._verified_account = account
            return {
                "status": "connected",
                "connected": True,
                "message": "Connected to Alpaca Paper Trading.",
                "mode": "paper",
            }
        except Exception:  # pragma: no cover - preserves safe runtime behavior
            self._paper_connection_verified = False
            self._verified_account = None
            self.logger.warning("Alpaca Paper Trading account verification failed.")
            return {
                "status": "error",
                "connected": False,
                "message": "Paper account verification failed. Check local credentials and account status.",
                "mode": self.settings.trading_mode,
            }

    def get_account(self) -> dict[str, Any]:
        if self.client is None:
            self._paper_connection_verified = False
            self._verified_account = None
            if self.settings.trading_mode == 'paper':
                raise BrokerConnectionError('Alpaca Paper client is unavailable.')
            return {
                "account_number": "demo",
                "mode": "demo",
                "cash": None,
                "equity": None,
                "currency": "USD",
                "status": "unavailable",
            }
        try:
            return self._validate_account(self.client.get_account())
        except Exception as exc:  # pragma: no cover - defensive branch
            self._paper_connection_verified = False
            self._verified_account = None
            raise BrokerConnectionError(f"Unable to fetch account state: {self.describe_error(exc)}") from None

    def get_positions(self) -> list[dict[str, Any]]:
        if self.client is None:
            self._paper_connection_verified = False
            self._verified_account = None
            if self.settings.trading_mode == 'paper':
                raise BrokerConnectionError('Alpaca Paper client is unavailable.')
            return []
        try:
            return self._validate_collection(self.client.get_all_positions(), 'positions')
        except Exception as exc:  # pragma: no cover
            self._paper_connection_verified = False
            self._verified_account = None
            raise BrokerConnectionError(f"Unable to fetch positions: {self.describe_error(exc)}") from None

    def get_orders(self) -> list[dict[str, Any]]:
        if self.client is None:
            self._paper_connection_verified = False
            self._verified_account = None
            if self.settings.trading_mode == 'paper':
                raise BrokerConnectionError('Alpaca Paper client is unavailable.')
            return []
        if GetOrdersRequest is None or QueryOrderStatus is None:
            raise BrokerConnectionError(
                "Alpaca order-query support is unavailable in the installed SDK."
            )
        try:
            result = []
            seen = {}
            overlap = {}
            until = None
            previous_oldest = None
            for page_number in range(100):
                request = GetOrdersRequest(
                    status=QueryOrderStatus.ALL, limit=500, direction='desc', until=until
                )
                orders = self._validate_collection(self.client.get_orders(filter=request), 'orders')
                if page_number == 0 and len(orders) < 500:
                    return orders
                if len(orders) > 500:
                    raise BrokerConnectionError('Order history may be truncated: oversized page.')
                metadata = {}
                timestamps = []
                for order in orders:
                    identity = order.get('id') if isinstance(order, dict) else getattr(order, 'id', None)
                    submitted = order.get('submitted_at') if isinstance(order, dict) else getattr(order, 'submitted_at', None)
                    if not identity or isinstance(identity, bool) or not isinstance(submitted, (str, datetime, pd.Timestamp)):
                        raise BrokerConnectionError('Order history may be truncated: missing pagination metadata.')
                    identity = str(identity)
                    timestamp = pd.Timestamp(submitted)
                    if pd.isna(timestamp) or timestamp.tzinfo is None or identity in metadata:
                        raise BrokerConnectionError('Order history may be truncated: ambiguous pagination metadata.')
                    timestamp = timestamp.tz_convert('UTC')
                    if until is not None and timestamp >= until:
                        raise BrokerConnectionError('Order history may be truncated: cursor was not respected.')
                    if timestamps and timestamp > timestamps[-1]:
                        raise BrokerConnectionError('Order history may be truncated: unordered page.')
                    metadata[identity] = timestamp
                    timestamps.append(timestamp)
                if any(metadata.get(identity) != timestamp for identity, timestamp in overlap.items()):
                    raise BrokerConnectionError('Order history may be truncated: boundary overlap changed or missing.')
                for order, (identity, timestamp) in zip(orders, metadata.items()):
                    if identity in seen:
                        if seen[identity] != timestamp:
                            raise BrokerConnectionError('Order history may be truncated: order timestamp changed.')
                    else:
                        result.append(order)
                        seen[identity] = timestamp
                if len(orders) < 500:
                    return result
                oldest = timestamps[-1]
                if previous_oldest is not None and oldest >= previous_oldest:
                    raise BrokerConnectionError('Order history may be truncated: timestamp cursor did not progress.')
                # until is exclusive: overlap the oldest group rather than skipping tied orders.
                pivot = next((timestamp for timestamp in reversed(timestamps) if timestamp > oldest), None)
                if pivot is None:
                    raise BrokerConnectionError('Order history may be truncated: timestamp boundary is ambiguous.')
                overlap = {identity: timestamp for identity, timestamp in metadata.items() if timestamp < pivot}
                until = pivot.to_pydatetime()
                previous_oldest = oldest
            raise BrokerConnectionError('Order history may be truncated: pagination budget exhausted.')
        except Exception as exc:  # pragma: no cover
            self._paper_connection_verified = False
            self._verified_account = None
            raise BrokerConnectionError(f"Unable to fetch orders: {self.describe_error(exc)}") from None

    def get_paper_snapshot(self) -> dict[str, Any]:
        status = self.verify_connection()
        if not status["connected"]:
            raise BrokerConnectionError(status["message"])
        try:
            positions = self.get_positions()
            orders = self.get_orders()
        except BrokerConnectionError:
            self._paper_connection_verified = False
            self._verified_account = None
            raise
        account = self._verified_account
        if hasattr(account, "model_dump"):
            account = account.model_dump(mode="json")
        return {
            "account": account,
            "positions": positions,
            "orders": orders,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    def _timeframe(interval: str) -> Any:
        frames = {
            "1Min": TimeFrame.Minute,
            "5Min": TimeFrame(5, TimeFrameUnit.Minute),
            "15Min": TimeFrame(15, TimeFrameUnit.Minute),
            "30Min": TimeFrame(30, TimeFrameUnit.Minute),
            "1Hour": TimeFrame.Hour,
            "4Hour": TimeFrame(4, TimeFrameUnit.Hour),
            "1Day": TimeFrame.Day,
            "1Week": TimeFrame.Week,
            "1Month": TimeFrame.Month,
        }
        try:
            return frames[interval]
        except KeyError as exc:
            raise ValueError(f"Unsupported interval: {interval}") from exc

    def get_market_data(
        self,
        symbol: str,
        timeframe: str = "1Day",
        period: str = "3M",
        limit: int | None = 1000,
        start_time: datetime | None = None,
    ) -> pd.DataFrame:
        is_crypto = "/" in symbol
        client = self.crypto_data_client if is_crypto else self.market_data_client
        if client is None:
            raise BrokerConnectionError(
                "Alpaca credentials/data client are unavailable. Choose the explicitly labeled demo data option."
            )
        period_days = {"1M": 31, "3M": 93, "6M": 186, "1Y": 366, "5Y": 1827}
        if period not in period_days:
            raise ValueError(f"Unsupported chart period: {period}")
        if limit is not None and limit <= 0:
            raise ValueError("Market-data limit must be positive.")
        if start_time is None:
            start = datetime.now(timezone.utc) - timedelta(days=period_days[period])
        else:
            start = pd.Timestamp(start_time).to_pydatetime()
            if start.tzinfo is None:
                start = start.replace(tzinfo=timezone.utc)
            else:
                start = start.astimezone(timezone.utc)
            if start > datetime.now(timezone.utc):
                raise ValueError("Incremental market-data start cannot be in the future.")
        try:
            frame = self._timeframe(timeframe)
            interval_minutes = {"1Min": 1, "5Min": 5, "15Min": 15, "30Min": 30, "1Hour": 60, "4Hour": 240, "1Day": 390,
                                "1Week": 1950, "1Month": 8190}[timeframe]
            market_days = period_days[period] if is_crypto else period_days[period] * 5 / 7
            hours_per_day = 24 if is_crypto else 6.5
            expected_bars = market_days * hours_per_day * 60 / interval_minutes
            request_limit = None
            if limit is not None:
                request_limit = (
                    min(10_000, max(1, limit))
                    if start_time is not None
                    else min(10_000, max(limit, int(expected_bars * 1.05)))
                )
            # A capped ASC history can omit the latest bars; incremental backfill must stay ASC.
            sort = "desc" if limit is not None and start_time is None else "asc"
            if is_crypto:
                response = client.get_crypto_bars(
                    CryptoBarsRequest(
                        symbol_or_symbols=symbol,
                        timeframe=frame,
                        start=start,
                        limit=request_limit,
                        sort=sort,
                    )
                )
                source = "Dati storici reali Alpaca Crypto"
            else:
                request = StockBarsRequest(
                    symbol_or_symbols=symbol,
                    timeframe=frame,
                    start=start,
                    limit=request_limit,
                    sort=sort,
                    feed=DataFeed.IEX,
                )
                response = client.get_stock_bars(request)
                source = "Dati storici reali Alpaca IEX (copertura venue parziale)"
            bars = response.df
            if bars is None or bars.empty:
                raise BrokerConnectionError(f"No bars were returned for {symbol} in the selected period.")
            if isinstance(bars.index, pd.MultiIndex):
                bars = bars.xs(symbol, level=0, drop_level=True)
            bars = bars.reset_index()
            if "timestamp" not in bars and "index" in bars:
                bars = bars.rename(columns={"index": "timestamp"})
            bars = bars.rename(columns={"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
            required = {"timestamp", "open", "high", "low", "close", "volume"}
            if not required.issubset(bars.columns):
                raise BrokerConnectionError("Market-data response is missing required OHLCV fields.")
            timestamps = [pd.Timestamp(value) for value in bars["timestamp"]]
            if any(pd.isna(value) or value.tzinfo is None for value in timestamps):
                raise BrokerConnectionError("Market-data response has missing or timezone-free timestamps.")
            observed_at = datetime.now(timezone.utc)
            bars["timestamp"] = pd.to_datetime(timestamps, utc=True)
            if (bars["timestamp"] > observed_at).any():
                raise BrokerConnectionError("Market-data response contains future timestamps.")
            numeric_columns = ["open", "high", "low", "close", "volume"]
            bars[numeric_columns] = bars[numeric_columns].apply(
                pd.to_numeric, errors="coerce"
            )
            numeric_values = bars[numeric_columns].to_numpy(dtype=float)
            if (
                bars["timestamp"].isna().any()
                or bars["timestamp"].duplicated().any()
                or not all(math.isfinite(float(value)) for value in numeric_values.flat)
                or (bars[["open", "high", "low", "close"]] <= 0).any().any()
                or (bars["volume"] < 0).any()
                or (
                    bars["high"]
                    < bars[["open", "close", "low"]].max(axis=1)
                ).any()
                or (
                    bars["low"]
                    > bars[["open", "close", "high"]].min(axis=1)
                ).any()
            ):
                raise BrokerConnectionError(
                    "Market-data response contains invalid timestamps or OHLCV values."
                )
            bars["is_synthetic"] = False
            bars["data_quality"] = source
            bars.attrs["source"] = source
            bars.attrs["quality"] = "real"
            bars.attrs["interval"] = timeframe
            bars.attrs["bar_time_contract"] = "alpaca-start-v1"
            bars.attrs["bar_calendar"] = "24/7" if is_crypto else "NYSE"
            bars.attrs["session_scope"] = "continuous" if is_crypto else "all_sessions"
            bars.attrs["fetched_at"] = observed_at.isoformat()
            bars.attrs["requested_start"] = start.isoformat()
            return bars.sort_values("timestamp").reset_index(drop=True)
        except BrokerConnectionError:
            raise
        except Exception:  # pragma: no cover - requires broker/API failure
            self.logger.warning("Alpaca market-data request failed for %s.", symbol)
            raise BrokerConnectionError(
                f"Market data unavailable for {symbol}. Verify data entitlements and the selected period."
            ) from None

    def get_latest_quote(self, symbol: str) -> dict[str, Any]:
        is_crypto = "/" in symbol
        client = self.crypto_data_client if is_crypto else self.market_data_client
        if client is None:
            raise BrokerConnectionError("Alpaca quote client is unavailable.")
        try:
            if is_crypto:
                quotes = client.get_crypto_latest_quote(CryptoLatestQuoteRequest(symbol_or_symbols=symbol))
                source = "Alpaca Crypto latest quote"
            else:
                quotes = client.get_stock_latest_quote(
                    StockLatestQuoteRequest(symbol_or_symbols=symbol, feed=DataFeed.IEX)
                )
                source = "Alpaca IEX latest quote"
            quote = quotes.get(symbol)
            if quote is None:
                raise BrokerConnectionError(f"No latest quote was returned for {symbol}.")
            if isinstance(quote.bid_price, bool) or isinstance(quote.ask_price, bool):
                raise BrokerConnectionError(f'Alpaca returned a non-numeric bid/ask for {symbol}.')
            bid = float(quote.bid_price)
            ask = float(quote.ask_price)
            timestamp = pd.Timestamp(quote.timestamp)
            if (
                not math.isfinite(bid)
                or not math.isfinite(ask)
                or bid <= 0
                or ask <= 0
                or bid > ask
            ):
                raise BrokerConnectionError(f"Alpaca returned no valid bid/ask for {symbol}.")
            midpoint = bid + (ask - bid) / 2
            if pd.isna(timestamp) or timestamp.tzinfo is None:
                raise BrokerConnectionError(f"Alpaca returned no timezone-aware quote timestamp for {symbol}.")
            timestamp = timestamp.tz_convert("UTC")
            age = (pd.Timestamp(datetime.now(timezone.utc)) - timestamp).total_seconds()
            if not 0 <= age <= 120:
                raise BrokerConnectionError(f"Alpaca returned a stale or future quote for {symbol}.")
            return {
                "bid": bid,
                "ask": ask,
                "price": midpoint,
                "timestamp": timestamp.isoformat(),
                "source": source,
            }
        except BrokerConnectionError:
            raise
        except Exception:  # pragma: no cover - requires broker/API failure
            self.logger.warning("Alpaca latest quote request failed for %s.", symbol)
            raise BrokerConnectionError(
                f"Latest quote unavailable for {symbol}; last historical bar may still be available."
            ) from None

    def get_instrument_availability(self, symbol: str) -> dict[str, Any]:
        if self.client is None:
            return {
                "visible": True,
                "data_available": "unverified",
                "paper_tradable": "unverified",
                "fractionable": None,
                "min_order_size": None,
                "min_trade_increment": None,
                "message": "Paper credentials are not configured; availability cannot be verified.",
            }
        try:
            asset_class = AssetClass.CRYPTO if "/" in symbol else AssetClass.US_EQUITY
            assets = self.client.get_all_assets(
                GetAssetsRequest(status=AssetStatus.ACTIVE, asset_class=asset_class)
            )
            asset = next((item for item in assets if item.symbol == symbol), None)
            return {
                "visible": True,
                "data_available": "not tested",
                "paper_tradable": bool(getattr(asset, "tradable", False)) if asset else False,
                "fractionable": getattr(asset, "fractionable", None) if asset else None,
                "min_order_size": getattr(asset, "min_order_size", None) if asset else None,
                "min_trade_increment": (
                    getattr(asset, "min_trade_increment", None) if asset else None
                ),
                "message": "Active account asset." if asset else "Not present in the active paper-account asset list.",
            }
        except Exception:  # pragma: no cover - requires broker/API failure
            return {
                "visible": True,
                "data_available": "not tested",
                "paper_tradable": "unknown",
                "fractionable": None,
                "min_order_size": None,
                "min_trade_increment": None,
                "message": "Asset availability check failed; actual market-data access remains unverified.",
            }

    def submit_order(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        if (
            self.client is None
            or self.settings.trading_mode != "paper"
            or not self.settings.paper_trading_enabled
            or not self._paper_client_is_paper
        ):
            raise PermissionError("Only the dedicated Alpaca Paper client may submit orders.")
        if not self._paper_connection_verified:
            raise PermissionError("Verify the active Alpaca Paper account before submitting an order.")
        if getattr(self.client, '_retry', 0) != 0:
            self._paper_connection_verified = False
            self._verified_account = None
            raise PermissionError("Paper SDK write retries must remain disabled.")
        lease = kwargs.pop("_execution_lease", None)
        coordinator = self.paper_coordinator
        if (coordinator is None or not isinstance(lease, PaperExecutionLease)
                or lease.directory != coordinator.directory.resolve() or lease.scope != coordinator.scope):
            raise PermissionError("Exclusive Paper account execution is required; direct submission is disabled.")
        if MarketOrderRequest is None or OrderSide is None or OrderType is None or TimeInForce is None:
            raise BrokerConnectionError("Alpaca market-order support is unavailable in the installed SDK.")
        if args:
            raise TypeError("Paper order submission accepts named order fields only.")

        symbol = str(kwargs.get("symbol", "")).strip().upper()
        side = str(kwargs.get("side", "")).strip().lower()
        client_order_id = str(kwargs.get("client_order_id", "")).strip()
        if not symbol or side not in {"buy", "sell"} or not client_order_id:
            raise ValueError("Symbol, valid side, and idempotent client order ID are required.")
        try:
            quantity = float(kwargs.get("quantity"))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Order quantity must be a finite positive number.") from exc
        if not math.isfinite(quantity) or quantity <= 0:
            raise ValueError("Order quantity must be a finite positive number.")

        try:
            account = self._validate_account(self.client.get_account())
        except Exception as exc:
            self._paper_connection_verified = False
            self._verified_account = None
            raise BrokerConnectionError(
                f"Unable to reverify the Alpaca Paper account before submission: {self.describe_error(exc)}"
            ) from None
        account_status = getattr(account, "status", None)
        trading_blocked = getattr(account, "trading_blocked", None)
        account_blocked = getattr(account, "account_blocked", None)
        if isinstance(account, dict):
            account_status = account.get("status")
            trading_blocked = account.get("trading_blocked")
            account_blocked = account.get("account_blocked")
        account_status = str(getattr(account_status, "value", account_status) or "").lower()
        if account_status != "active" or trading_blocked is not False or account_blocked is not False:
            self._paper_connection_verified = False
            self._verified_account = None
            raise PermissionError("Active, unblocked Alpaca Paper account verification is required.")

        identity = account.get("id") if isinstance(account, dict) else getattr(account, "id", None)
        lease.authorize_submission(client_order_id, str(identity or ""))

        request = MarketOrderRequest(
            symbol=symbol,
            qty=quantity,
            side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
            type=OrderType.MARKET,
            time_in_force=TimeInForce.GTC if "/" in symbol else TimeInForce.DAY,
            client_order_id=client_order_id,
        )
        try:
            order = self.client.submit_order(request)
            if hasattr(order, "model_dump"):
                order = order.model_dump(mode="json")
        except Exception as exc:
            self._paper_connection_verified = False
            self._verified_account = None
            raise BrokerConnectionError(
                f"Alpaca Paper order request failed; no verified order response: {self.describe_error(exc)}"
            ) from None
        if (isinstance(order, dict) and order.get("id") and order.get("status")
                and order.get("client_order_id") == client_order_id):  # missing id is not a confirmation
            return dict(order)
        self._paper_connection_verified = False
        self._verified_account = None
        raise BrokerConnectionError("Alpaca Paper returned an unrecognized or mismatched order response.")

    def safe_account_summary(self) -> dict[str, Any]:
        account = self.get_account()
        if hasattr(account, "model_dump"):
            account = account.model_dump()
        if not isinstance(account, dict):
            account = {}
        return {
            "account_number": "configured" if account.get("account_number") else None,
            "cash": account.get("cash"),
            "equity": account.get("equity"),
            "buying_power": account.get("buying_power"),
            "last_equity": account.get("last_equity"),
            "status": str(account.get("status")) if account.get("status") is not None else None,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    def describe_error(self, exc: Exception) -> str:
        message = str(exc)
        secrets = (self.settings.alpaca_api_key, self.settings.alpaca_secret_key)
        for secret in sorted(filter(None, secrets), key=len, reverse=True):
            message = message.replace(secret, "<redacted>")
        return message
