"""Reference vs our backtester on random valid specs and random price histories (fixed seeds, no network).

Every case is compared on every fill, every trade, cash and value each day, and the headline numbers.
A case counts as agreeing when it matches the reference's primary reading, or matches when ONE named
unclear rule (QUESTIONS.md) is read the other way. Those are counted apart and printed, never hidden.
Anything else fails the test.
"""
import collections
import random

import pytest

import harness


def category(schedule, message):
    head = message.split(":")[0]
    return f"{schedule} / {head.split(' ')[0]}{' reason' if 'reason' in head else ''}{' ' + head.split('.')[-1] if '.' in head else ''}"


def run_many(seed, count, tickers_max=5, days=120, big=False):
    rng = random.Random(seed)
    bad, trades, notes = [], 0, collections.Counter()
    sched = collections.Counter()
    for case in range(count):
        n = rng.randint(1, tickers_max)
        tickers, bars, spy, start, end = harness.make_world(rng, n, n_days=days)
        spec = harness.make_spec(rng, tickers, big)
        d, ref, ours, note = harness.compare(spec, bars, spy, start, end)
        trades += len(ref["trades"])
        notes[note] += 1
        sched[spec["schedule"]] += 1
        if d:
            bad.append((case, spec["schedule"], d, spec))
    return bad, trades, notes, sched


def summary(bad, total, notes):
    groups = collections.defaultdict(list)
    for case, sched, d, spec in bad:
        groups[category(sched, d)].append((len(str(spec)), d, spec))
    lines = [f"{total} cases: {dict(notes)}"]
    for k, v in sorted(groups.items()):
        v.sort(key=lambda x: x[0])
        lines.append(f"* {k}: {len(v)} cases. smallest: {v[0][1][:260]} SPEC {v[0][2]}")
    return "\n".join(lines)


def test_random_cases_agree_normal(capsys):
    bad, trades, notes, sched = run_many(seed=31, count=150)
    with capsys.disabled():
        print(f"\n[M1-31 normal run] {summary(bad, 150, notes)}; schedules {dict(sched)}; reference trades {trades}")
    assert trades > 300, "the random specs must actually trade or the test proves nothing"
    assert not bad, summary(bad, 150, notes)


@pytest.mark.long
def test_random_cases_agree_long(capsys):
    bad, trades, notes, sched = run_many(seed=2031, count=1500, tickers_max=8, days=300, big=True)
    with capsys.disabled():
        print(f"\n[M1-31 long run] {summary(bad, 1500, notes)}; schedules {dict(sched)}; reference trades {trades}")
    assert trades > 3000
    assert not bad, summary(bad, 1500, notes)
