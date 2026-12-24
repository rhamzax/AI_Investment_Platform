import { AddPositionModal } from "@/components/AddPositionModal";
import { PortfolioChart } from "@/components/PortfolioChart";
import { PortfolioTable } from "@/components/PortfolioTable";
import { RefreshPricesButton } from "@/components/RefreshPricesButton";
import { StatTile } from "@/components/StatTile";
import {
  buildPortfolioSeries,
  fetchCompanyNames,
  fetchDailyPrices,
  latestPriceByTicker,
} from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";
import type { Position } from "@/lib/types";

// Positions/prices change on every action — never serve a
// build-time-cached snapshot.
export const dynamic = "force-dynamic";

type Client = Awaited<ReturnType<typeof createClient>>;

async function getPositions(supabase: Client): Promise<Position[]> {
  const { data, error } = await supabase
    .from("positions")
    .select("*")
    .order("ticker");
  if (error) throw new Error(error.message);
  return data ?? [];
}

export default async function HoldingsPage() {
  const supabase = await createClient();
  const positions = await getPositions(supabase);
  const tickers = positions.map((p) => p.ticker);
  const [prices, companyNames] = await Promise.all([
    fetchDailyPrices(supabase, tickers),
    fetchCompanyNames(supabase, tickers),
  ]);

  const latestPrices = latestPriceByTicker(prices);
  const series = buildPortfolioSeries(positions, prices);

  const totalCostBasis = positions.reduce(
    (sum, p) => sum + p.shares * p.cost_basis,
    0,
  );
  // A holding with no price is left out of the market value, never valued at its cost.
  const priced = positions.filter((p) => latestPrices[p.ticker]);
  const unpriced = positions.length - priced.length;
  const totalMarketValue = priced.reduce((sum, p) => sum + p.shares * latestPrices[p.ticker].close, 0);
  const lastSynced = Object.values(latestPrices).sort((a, b) =>
    b.date.localeCompare(a.date),
  )[0]?.date ?? null;

  return (
    <div className="mx-auto w-full max-w-5xl px-6 py-12">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Holdings</h1>
          <p className="mt-1 text-sm text-ink-secondary">
            The stocks you hold, what they are worth, and how they have done.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <RefreshPricesButton lastSynced={lastSynced} />
          <AddPositionModal />
        </div>
      </div>

      {positions.length > 0 ? (
        <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3">
          {/* On a phone the first tile takes the full row and the other two share the next one. */}
          <div className="col-span-2 sm:col-span-1">
            <StatTile
              label="Market value"
              value={priced.length ? `$${totalMarketValue.toLocaleString("en-US", { maximumFractionDigits: 0 })}` : "–"}
              hint={unpriced ? `${unpriced} of ${positions.length} holdings have no price and are left out` : undefined}
            />
          </div>
          <StatTile
            label="Total cost basis"
            value={`$${totalCostBasis.toLocaleString("en-US", { maximumFractionDigits: 0 })}`}
          />
          <StatTile label="Positions" value={String(positions.length)} />
        </div>
      ) : null}

      {positions.length > 0 ? (
        <div className="mt-6">
          <PortfolioChart points={series} />
        </div>
      ) : null}

      <div className="mt-6">
        {positions.length === 0 ? (
          <p className="text-sm text-ink-muted">
            No positions yet — click &ldquo;Add Position&rdquo; to get started.
          </p>
        ) : (
          <PortfolioTable
            positions={positions}
            latestPrices={latestPrices}
            companyNames={companyNames}
          />
        )}
      </div>
    </div>
  );
}
