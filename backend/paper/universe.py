"""The fixed Explore list: large, well-known US companies and funds, written here, not chosen by anyone's taste or ranking."""

GROUPS: tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...] = (
    ("technology", "Technology", (
        ("AAPL", "Apple"), ("MSFT", "Microsoft"), ("NVDA", "NVIDIA"), ("GOOGL", "Alphabet"),
        ("META", "Meta Platforms"), ("ORCL", "Oracle"), ("ADBE", "Adobe"))),
    ("everyday", "Everyday brands", (
        ("KO", "Coca-Cola"), ("PEP", "PepsiCo"), ("MCD", "McDonald's"), ("NKE", "Nike"),
        ("SBUX", "Starbucks"), ("WMT", "Walmart"), ("COST", "Costco"), ("PG", "Procter & Gamble"),
        ("DIS", "Walt Disney"))),
    ("banks", "Banks and payments", (
        ("JPM", "JPMorgan Chase"), ("BAC", "Bank of America"), ("WFC", "Wells Fargo"),
        ("GS", "Goldman Sachs"), ("V", "Visa"), ("MA", "Mastercard"))),
    ("energy", "Energy", (("XOM", "Exxon Mobil"), ("CVX", "Chevron"), ("COP", "ConocoPhillips"))),
    ("health", "Health", (
        ("JNJ", "Johnson & Johnson"), ("PFE", "Pfizer"), ("UNH", "UnitedHealth Group"), ("LLY", "Eli Lilly"))),
    ("industry", "Industry and cars", (
        ("BA", "Boeing"), ("CAT", "Caterpillar"), ("F", "Ford Motor"), ("TSLA", "Tesla"), ("GE", "GE Aerospace"))),
    ("funds", "Funds", (
        ("SPY", "SPDR S&P 500 ETF"), ("QQQ", "Invesco QQQ Trust"), ("VTI", "Vanguard Total Stock Market ETF"),
        ("VOO", "Vanguard S&P 500 ETF"), ("IWM", "iShares Russell 2000 ETF"), ("DIA", "SPDR Dow Jones ETF"),
        ("GLD", "SPDR Gold Shares"), ("TLT", "iShares 20+ Year Treasury Bond ETF"))),
)
NAMES = {t: n for _, _, stocks in GROUPS for t, n in stocks}
