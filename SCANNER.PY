import time
from typing import Dict
from kiteconnect import KiteConnect, KiteTicker
import config
from universe import load_nifty200_pairs
from executor import PairedExecutor

def calc_round_trip_charges(buy_val: float, sell_val: float, buy_exch: str) -> float:
    f = config.FEES
    bse_rate = f.bse_txn_rate_2027 if config.USE_2027_BSE_FEES else f.bse_txn_rate_2026

    if config.TAX_MODE == "intraday":
        stt = sell_val * f.intraday_stt_sell
        stamp = buy_val * f.intraday_stamp_buy
    else:
        stt = (buy_val + sell_val) * f.delivery_stt_both
        stamp = buy_val * f.delivery_stamp_buy

    buy_txn = buy_val * (f.nse_txn_rate if buy_exch == "NSE" else bse_rate)
    sell_txn = sell_val * (bse_rate if buy_exch == "NSE" else f.nse_txn_rate)
    sebi = (buy_val + sell_val) * f.sebi_fee_rate
    brokerage = config.BROKERAGE_PER_ORDER * 2.0
    gst = f.gst_rate * (brokerage + buy_txn + sell_txn + sebi)

    return stt + buy_txn + sell_txn + stamp + sebi + brokerage + gst

class ArbitrageScanner:
    def __init__(self, kite: KiteConnect):
        self.kite = kite
        self.executor = PairedExecutor(kite)
        self.pairs_df = load_nifty200_pairs(kite)
        self.token_meta: Dict[int, tuple] = {}
        self.book: Dict[str, Dict[str, dict]] = {}

        for row in self.pairs_df.itertuples(index=False):
            self.token_meta[int(row.nse_token)] = (row.symbol, "NSE")
            self.token_meta[int(row.bse_token)] = (row.symbol, "BSE")
            self.book[row.symbol] = {"NSE": {}, "BSE": {}}

        self.all_tokens = list(self.token_meta.keys())

    def evaluate_symbol(self, symbol: str):
        nse = self.book[symbol]["NSE"]
        bse = self.book[symbol]["BSE"]
        if not nse or not bse:
            return

        # Check both executable directions using Level-1 Order Book Depth
        candidates = [
            ("BUY_BSE_SELL_NSE", bse["ask"], bse["ask_qty"], nse["bid"], nse["bid_qty"], "BSE", "NSE"),
            ("BUY_NSE_SELL_BSE", nse["ask"], nse["ask_qty"], bse["bid"], bse["bid_qty"], "NSE", "BSE"),
        ]

        for label, buy_px, buy_avail, sell_px, sell_avail, buy_exch, sell_exch in candidates:
            if buy_px <= 0 or sell_px <= buy_px:
                continue
            max_qty = int(min(buy_avail, sell_avail, config.MAX_CAPITAL_PER_TRADE // buy_px))
            if max_qty <= 0:
                continue

            buy_val = buy_px * max_qty
            sell_val = sell_px * max_qty
            gross_pnl = sell_val - buy_val
            charges = calc_round_trip_charges(buy_val, sell_val, buy_exch)
            net_pnl = gross_pnl - charges
            net_bps = (net_pnl / buy_val) * 10000.0

            if net_bps >= config.MIN_NET_SPREAD_BPS:
                print(
                    f"[SIGNAL] {symbol} | {label} | Qty={max_qty} | "
                    f"Buy {buy_exch}@{buy_px:.2f} -> Sell {sell_exch}@{sell_px:.2f} | "
                    f"Gross=Rs.{gross_pnl:.2f} | Charges=Rs.{charges:.2f} | "
                    f"Net=Rs.{net_pnl:.2f} ({net_bps:.1f} bps)"
                )
                self.executor.execute_pair(symbol, buy_exch, sell_exch, buy_px, sell_px, max_qty)

    def on_ticks(self, ws, ticks):
        touched = set()
        for t in ticks:
            meta = self.token_meta.get(t["instrument_token"])
            if not meta or "depth" not in t:
                continue
            sym, exch = meta
            bids = t["depth"].get("buy", [])
            asks = t["depth"].get("sell", [])
            if not bids or not asks:
                continue
            self.book[sym][exch] = {
                "bid": bids[0]["price"],
                "bid_qty": bids[0]["quantity"],
                "ask": asks[0]["price"],
                "ask_qty": asks[0]["quantity"],
                "ts": time.time(),
            }
            touched.add(sym)

        for sym in touched:
            self.evaluate_symbol(sym)

    def on_connect(self, ws, response):
        print(f"[WS] Connected. Subscribing to {len(self.all_tokens)} tokens in MODE_FULL...")
        ws.subscribe(self.all_tokens)
        ws.set_mode(ws.MODE_FULL, self.all_tokens)

    def on_close(self, ws, code, reason):
        print(f"[WS] Closed: {code} - {reason}")

    def run(self):
        kws = KiteTicker(config.API_KEY, config.ACCESS_TOKEN)
        kws.on_ticks = self.on_ticks
        kws.on_connect = self.on_connect
        kws.on_close = self.on_close
        kws.connect(threaded=False)

if __name__ == "__main__":
    kite = KiteConnect(api_key=config.API_KEY)
    kite.set_access_token(config.ACCESS_TOKEN)
    scanner = ArbitrageScanner(kite)
    scanner.run()
