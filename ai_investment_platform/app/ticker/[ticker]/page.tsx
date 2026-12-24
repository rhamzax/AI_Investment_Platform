import { StockView } from "@/components/StockView";

// The research memo view (TickerMemoView) is left off this page: the memos table is readable by everyone, so it is not restricted.
export default async function TickerPage(props: PageProps<"/ticker/[ticker]">) {
  const { ticker } = await props.params;
  return <StockView ticker={decodeURIComponent(ticker).toUpperCase()} />;
}
