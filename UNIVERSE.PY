import pandas as pd
from kiteconnect import KiteConnect
import config

def load_nifty200_pairs(kite: KiteConnect, csv_path: str = config.NIFTY200_CSV_PATH) -> pd.DataFrame:
    """
    Download ind_nifty200list.csv from:
    https://www.nseindia.in/static/products-services/indices-nifty200-index
    Joins NSE and BSE instrument tokens using ISIN/symbol.
    """
    n200 = pd.read_csv(csv_path)
    n200["Symbol"] = n200["Symbol"].str.strip().str.upper()

    nse_inst = pd.DataFrame(kite.instruments("NSE"))
    bse_inst = pd.DataFrame(kite.instruments("BSE"))

    nse_eq = nse_inst[nse_inst["instrument_type"] == "EQ"][
        ["tradingsymbol", "instrument_token", "name", "tick_size"]
    ].rename(columns={
        "tradingsymbol": "symbol",
        "instrument_token": "nse_token",
        "tick_size": "nse_tick"
    })

    bse_eq = bse_inst[bse_inst["instrument_type"] == "EQ"][
        ["tradingsymbol", "instrument_token", "tick_size"]
    ].rename(columns={
        "tradingsymbol": "symbol",
        "instrument_token": "bse_token",
        "tick_size": "bse_tick"
    })

    # Filter to Nifty 200 symbols present on BOTH exchanges
    merged = (
        n200[["Symbol", "Company Name", "Industry", "ISIN Code"]]
        .rename(columns={"Symbol": "symbol"})
        .merge(nse_eq[["symbol", "nse_token", "nse_tick"]], on="symbol", how="inner")
        .merge(bse_eq[["symbol", "bse_token", "bse_tick"]], on="symbol", how="inner")
        .drop_duplicates(subset=["symbol"])
        .reset_index(drop=True)
    )
    print(f"[UNIVERSE] Mapped {len(merged)} dual-listed Nifty 200 NSE-BSE pairs.")
    return merged

if __name__ == "__main__":
    kite = KiteConnect(api_key=config.API_KEY)
    kite.set_access_token(config.ACCESS_TOKEN)
    df = load_nifty200_pairs(kite)
    df.to_csv("nifty200_token_map.csv", index=False)
    print(df.head(10).to_string(index=False))
