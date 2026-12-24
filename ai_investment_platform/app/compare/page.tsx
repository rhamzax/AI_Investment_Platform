import Link from "next/link";

import { APP_SECONDARY } from "@/components/AuthCard";
import { CompareChart } from "@/components/CompareChart";
import { Disclaimer } from "@/components/Disclaimer";
import { NotSetUp } from "@/components/NotSetUp";
import { VersionPicker, type PickOption } from "@/components/VersionPicker";
import { day, orNone, plainPct, signedPct, tone } from "@/lib/format";
import type { BacktestRow, PeriodMetrics, ResultData } from "@/lib/m1Types";
import { fetchResult, fetchStrategies, fetchStrategyDetail, read } from "@/lib/queries";
import { lineDiff } from "@/lib/strategyRows";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

type Params = { [key: string]: string | string[] | undefined };
type Option = PickOption;

// "id:n" -> the result for version n of that strategy, or null.
async function load(db: Awaited<ReturnType<typeof createClient>>, ref: string | string[] | undefined) {
  if (typeof ref !== "string") return null;
  const [id, n] = ref.split(":");
  const version = Number(n);
  if (!id || !Number.isInteger(version)) return null;
  return fetchResult(db, id, version);
}

const NA = <span className="text-ink-secondary">–</span>;

export default async function ComparePage({ searchParams }: { searchParams: Promise<Params> }) {
  const { a: aRef, b: bRef } = await searchParams;
  const db = await createClient();

  // Drafts and unfinished tests are not listed: they have no results yet.
  const loaded = await read(async () => {
    const options: Option[] = [];
    const [list, a, b] = await Promise.all([fetchStrategies(db), load(db, aRef), load(db, bRef)]);
    const details = await Promise.all(list.map(({ strategy }) => fetchStrategyDetail(db, strategy.id)));
    list.forEach(({ strategy }, i) => {
      for (const { version, backtest } of details[i]?.versions ?? []) {
        if (backtest?.status !== "done") continue;
        options.push({
          value: `${strategy.id}:${version.version}`,
          label: `Version ${version.version}${backtest.in_sample ? ` · ${signedPct(backtest.in_sample.total_return)}` : ""}`,
          group: strategy.name,
        });
      }
    });
    return { options, a, b };
  });
  if (!loaded.ready) {
    return (
      <div className="mx-auto grid w-full max-w-5xl gap-6 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
        <h1 className="text-2xl font-semibold tracking-tight">Compare</h1>
        <NotSetUp />
      </div>
    );
  }
  const { options, a, b } = loaded.data;
  const ready = (r: ResultData | null) => (r?.backtest?.status === "done" ? r : null);
  const A = ready(a);
  const B = ready(b);

  const select = (name: "a" | "b", label: string, current: string | string[] | undefined) => (
    <VersionPicker name={name} label={label} options={options} initial={typeof current === "string" ? current : ""} />
  );

  const name = (r: ResultData) => `${r.strategy.name}, version ${r.version.version}`;
  const rows: [string, (m: PeriodMetrics) => React.ReactNode, "seen" | "held"][] = [
    ["Return, built on", (m) => <span className={`font-semibold ${tone(m.total_return)}`}>{signedPct(m.total_return)}</span>, "seen"],
    ["Return, held out",(m) => <span className={`font-semibold ${tone(m.total_return)}`}>{signedPct(m.total_return)}</span>, "held"],
    ["Biggest fall", (m) => signedPct(m.max_drawdown), "seen"],
    ["Trades closed", (m) => String(m.trades), "seen"],
    ["Win rate", (m) => orNone(m.win_rate, plainPct), "seen"],
    ["Sharpe ratio", (m) => orNone(m.sharpe, (n) => n.toFixed(2)), "seen"],
  ];
  const cell = (r: ResultData, which: "seen" | "held", f: (m: PeriodMetrics) => React.ReactNode) => {
    const m = which === "seen" ? r.backtest?.in_sample : r.backtest?.held_out;
    return m ? f(m) : NA;
  };

  const ca = A?.backtest?.curve;
  const cb = B?.backtest?.curve;
  const sameDates = !!ca && !!cb && ca.length > 1 && ca.length === cb.length && ca[0].date === cb[0].date && ca[ca.length - 1].date === cb[cb.length - 1].date;
  const diff = A && B ? lineDiff(A.version.rules_text, B.version.rules_text) : null;
  const diffB = A && B ? lineDiff(B.version.rules_text, A.version.rules_text) : null;

  return (
    <div className="mx-auto grid w-full max-w-5xl gap-8 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <div className="grid justify-items-start gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">Compare</h1>
        <Disclaimer />
      </div>

      {options.length < 2 ? (
        <section className="grid max-w-md gap-3">
          <h2 className="text-base font-semibold">Nothing to compare yet</h2>
          <p className="text-ink-secondary">
            You need two tested versions. Drafts are not listed: they have no results yet.
          </p>
          <Link href="/strategies" className={`${APP_SECONDARY}`}>
            My strategies
          </Link>
        </section>
      ) : (
        <form method="get" className="grid items-end gap-4 min-[900px]:grid-cols-[1fr_1fr_auto]">
          {select("a", "A · solid line", aRef)}
          {select("b", "B · dashed line", bRef)}
          <button type="submit" className={`${APP_SECONDARY} min-[900px]:w-auto`}>
            Compare
          </button>
        </form>
      )}
      {options.length >= 2 && !(A && B) ? (
        <p className="text-ink-secondary" role="status">
          Choose two tested versions, then press Compare. Drafts are not listed.
        </p>
      ) : null}

      {A && B && diff && diffB ? (
        <>
          <div className="grid items-start gap-8 min-[900px]:grid-cols-[minmax(0,1fr)_minmax(0,28rem)] min-[900px]:gap-12">
            {sameDates && ca && cb ? (
              <CompareChart a={ca} b={cb} />
            ) : (
              <p className="rounded-2xl border border-line bg-card p-5 text-ink-secondary">
                These two tests cover different dates, so there is no shared chart. The table still compares them.
              </p>
            )}
            <div className="grid gap-3">
              <div className="grid gap-1 text-sm text-ink-secondary">
                {(
                  [
                    ["Built on", (t: BacktestRow) => `${day(t.start_date)} to ${day(t.split_date)}`],
                    ["Held out", (t: BacktestRow) => `${day(t.split_date)} to ${day(t.end_date)}`],
                  ] as const
                ).map(([label, range]) => {
                  const ra = range(A.backtest!);
                  const rb = range(B.backtest!);
                  return (
                    <p key={label}>
                      {label}: {ra}
                      {rb !== ra ? ` for A, ${rb} for B` : ""}
                    </p>
                  );
                })}
              </div>
              <table className="w-full border-collapse text-start">
                <caption className="sr-only">Key numbers for A and B</caption>
                <thead>
                  <tr className="border-b border-line text-sm text-ink-secondary">
                    <td className="py-2" />
                    <th scope="col" className="py-2 text-end font-semibold">A</th>
                    <th scope="col" className="py-2 text-end font-semibold">B</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {rows.map(([label, f, which]) => (
                    <tr key={label}>
                      <th scope="row" className="py-3 pe-3 text-start font-normal text-ink-secondary">{label}</th>
                      <td className="py-3 text-end tabular-nums">{cell(A, which, f)}</td>
                      <td className="py-3 text-end tabular-nums">{cell(B, which, f)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {A.backtest?.in_sample ? (
                <p className="text-sm text-ink-secondary">
                  SPY on A&rsquo;s dates: <span className="font-semibold tabular-nums">{signedPct(A.backtest.in_sample.spy_return)}</span>
                </p>
              ) : null}
              <p className="text-sm text-ink-secondary">
                A is {name(A)}. B is {name(B)}.
              </p>
            </div>
          </div>

          <section aria-labelledby="differ" className="grid gap-3">
            <h2 id="differ" className="text-base font-semibold">
              Rules that differ
            </h2>
            <div className="grid gap-4 min-[900px]:grid-cols-2">
              {([["A", diffB.added], ["B", diff.added]] as const).map(([side, lines]) => (
                <div key={side} className="grid content-start gap-2 rounded-2xl border border-line bg-card p-5">
                  <span className="justify-self-start rounded-full bg-neutral-surface px-2.5 py-0.5 text-xs font-semibold">{side}</span>
                  {lines.length ? lines.map((l) => <p key={l}>{l}</p>) : <p className="text-ink-secondary">Nothing the other side lacks.</p>}
                </div>
              ))}
            </div>
          </section>

          <p className="text-ink-secondary">
            Picking the best of many versions makes a lucky result more likely. Neither side is marked as better.
          </p>
          <Link href={`/strategies/${B.strategy.id}/v/${B.version.version}`} className={`${APP_SECONDARY}`}>
            Open {B.strategy.name}, version {B.version.version}
          </Link>
        </>
      ) : null}
    </div>
  );
}
