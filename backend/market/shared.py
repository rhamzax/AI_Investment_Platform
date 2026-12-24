from db.client import get_client
from market.cached import CachedProvider
from market.yfinance_provider import YFinanceProvider

# One provider for the life of the process, so its cache is kept between requests and between routes.
# prices_daily keeps a day's downloads over a restart (see market/cached.py).
provider = CachedProvider(YFinanceProvider(), table=lambda: get_client().table("prices_daily"))
