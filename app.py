import streamlit as st
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class FeeSchedule:
    # Effective 1 April 2026 (Budget 2026-27)
    intraday_stt_sell: float = 0.00025    # 0.025% sell side only
    intraday_stamp_buy: float = 0.00003   # 0.003% buy side only
    delivery_stt_both: float = 0.001      # 0.10% both buy and sell
    delivery_stamp_buy: float = 0.00015   # 0.015% buy side only

    # Exchange transaction charges (per side)
    nse_txn_rate: float = 0.0000307       # Rs. 307 / crore (from 1 Mar 2026)
    bse_txn_rate_2026: float = 0.0000375  # Rs. 375 / crore (through 31 Dec 2026)
    bse_txn_rate_2027: float = 0.0000300  # Rs. 300 / crore (from 1 Jan 2027)

    sebi_fee_rate: float = 0.000001       # Rs. 10 / crore each side
    gst_rate: float = 0.18                # 18% on brokerage + txn + SEBI

# Broker API Credentials (store in .env, never hardcode secrets)
API_KEY = os.getenv("KITE_API_KEY", "")
API_SECRET = os.getenv("KITE_API_SECRET", "")
ACCESS_TOKEN = os.getenv("KITE_ACCESS_TOKEN", "")

# Strategy Risk & Execution Controls
NIFTY200_CSV_PATH = "ind_nifty200list.csv"  # Official NSE CSV downloaded locally
TAX_MODE = "delivery"                        # "delivery" (inventory rebal) or "intraday"
USE_2027_BSE_FEES = False                    # Set True starting 1 Jan 2027
BROKERAGE_PER_ORDER = 20.0                   # Flat Rs. per executed order
MIN_NET_SPREAD_BPS = 5.0                     # Safety buffer after all taxes & fees
MAX_CAPITAL_PER_TRADE = 250000.0             # Max rupee exposure per single arb leg
MAX_DAILY_LOSS = 5000.0                      # Kill-switch threshold (Rs.)
DRY_RUN = True                               # Keep True for paper trading / logging
FEES = FeeSchedule()

