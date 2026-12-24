import { StockView } from "@/components/StockView";

// This page shows prices and the order form only. The old bull/bear research view is gone.
export default async function TickerPage(props: PageProps<"/ticker/[ticker]">) {
  const { ticker } = await props.params;
  return <StockView ticker={decodeURIComponent(ticker).toUpperCase()} />;
}
