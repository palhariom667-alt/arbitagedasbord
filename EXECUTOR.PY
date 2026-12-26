import time
from kiteconnect import KiteConnect
import config

class PairedExecutor:
    def __init__(self, kite: KiteConnect):
        self.kite = kite
        self.last_trade_ts = {}
        self.realized_pnl = 0.0
        self.cooldown_sec = 3.0

    def execute_pair(
        self,
        symbol: str,
        buy_exch: str,
        sell_exch: str,
        buy_px: float,
        sell_px: float,
        qty: int,
    ):
        now = time.time()
        if now - self.last_trade_ts.get(symbol, 0) < self.cooldown_sec:
            return
        if self.realized_pnl <= -config.MAX_DAILY_LOSS:
            print("[KILL-SWITCH] Max daily loss reached. Halting execution.")
            return

        self.last_trade_ts[symbol] = now

        if config.DRY_RUN:
            print(f"[DRY-RUN] Would route {symbol}: LEG1 BSE / LEG2 NSE for qty={qty}")
            return

        product = (
            self.kite.PRODUCT_MIS if config.TAX_MODE == "intraday" else self.kite.PRODUCT_CNC
        )

        # Always fire the thinner exchange (usually BSE) first with IOC/LIMIT
        if buy_exch == "BSE":
            leg1 = ("BSE", self.kite.TRANSACTION_TYPE_BUY, buy_px)
            leg2 = ("NSE", self.kite.TRANSACTION_TYPE_SELL, sell_px)
        else:
            leg1 = ("BSE", self.kite.TRANSACTION_TYPE_SELL, sell_px)
            leg2 = ("NSE", self.kite.TRANSACTION_TYPE_BUY, buy_px)

        try:
            oid1 = self.kite.place_order(
                variety=self.kite.VARIETY_REGULAR,
                exchange=leg1[0],
                tradingsymbol=symbol,
                transaction_type=leg1[1],
                quantity=qty,
                order_type=self.kite.ORDER_TYPE_LIMIT,
                price=leg1[2],
                product=product,
                validity=self.kite.VALIDITY_IOC,
            )
            filled1 = self._wait_filled_qty(oid1, timeout=1.5)
            if filled1 <= 0:
                print(f"[LEG1 MISS] {symbol} IOC on {leg1[0]} did not fill. Zero exposure.")
                return

            # Hedge exact filled quantity on NSE immediately
            oid2 = self.kite.place_order(
                variety=self.kite.VARIETY_REGULAR,
                exchange=leg2[0],
                tradingsymbol=symbol,
                transaction_type=leg2[1],
                quantity=filled1,
                order_type=self.kite.ORDER_TYPE_MARKET,
                product=product,
            )
            print(f"[PAIRED] {symbol} | Leg1={oid1} ({filled1}) | Leg2={oid2}")
        except Exception as exc:
            print(f"[ERROR] {symbol} execution failure: {exc}")

    def _wait_filled_qty(self, order_id: str, timeout: float = 1.5) -> int:
        deadline = time.time() + timeout
        while time.time() < deadline:
            history = self.kite.order_history(order_id)
            if history:
                latest = history[-1]
                if latest["status"] in ("COMPLETE", "CANCELLED", "REJECTED"):
                    return int(latest.get("filled_quantity", 0))
            time.sleep(0.1)
        return 0
