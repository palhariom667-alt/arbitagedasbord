# 1. Create virtual environment & install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install kiteconnect pandas python-dotenv

# 2. Create .env file with your Kite Connect credentials
cat << 'ENVEOF' > .env
KITE_API_KEY=your_api_key_here
KITE_API_SECRET=your_api_secret_here
KITE_ACCESS_TOKEN=paste_daily_access_token_here
ENVEOF

# 3. Generate daily access_token (run once every morning before 9:15 AM IST)
python3 - << 'PYEOF'
import os
from dotenv import load_dotenv
from kiteconnect import KiteConnect

load_dotenv()
kite = KiteConnect(api_key=os.getenv("KITE_API_KEY"))
print("Open this URL, log in, and copy request_token from the redirect URL:")
print(kite.login_url())

req_token = input("Paste request_token: ").strip()
data = kite.generate_session(req_token, api_secret=os.getenv("KITE_API_SECRET"))
print("Your daily ACCESS_TOKEN:")
print(data["access_token"])
PYEOF

# 4. Run paper-trading scanner (DRY_RUN = True in config.py)
python3 scanner.py
