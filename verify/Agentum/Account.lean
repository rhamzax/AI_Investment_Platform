/-
The paper trading account, one stock, all in or all out. A decision made after
the close on day `t` fills at the open on day `t + 1`, as in docs/SPEC.md.

Not modeled yet: slippage, position limits and more than one stock.
-/
import Agentum.Strategy

namespace Agentum

structure Strategy where
  entry : Rule
  exit : Rule

/-- Cash is in cents. It is an `Int`, so "never negative" has to be proved. -/
structure Account where
  cash : Int
  shares : Nat

inductive Order where
  | buy
  | sell
  | hold
deriving DecidableEq, Repr

/-- What to do after the close on day `t`. -/
def decideOrder (s : Strategy) (closes : Prices) (t : Day) (a : Account) : Order :=
  if a.shares = 0 then
    if s.entry.holds closes t then .buy else .hold
  else
    if s.exit.holds closes t then .sell else .hold

/-- Fill an order at a price. Buys as many whole shares as the cash covers. -/
def fill (price : Int) (a : Account) : Order → Account
  | .hold => a
  | .sell => { cash := a.cash + a.shares * price, shares := 0 }
  | .buy =>
      if 0 < price then
        let n := a.cash / price
        { cash := a.cash - n * price, shares := a.shares + n.toNat }
      else a

/-- The account after the open on day `t`. -/
def run (s : Strategy) (opens closes : Prices) (start : Account) : Day → Account
  | 0 => start
  | t + 1 =>
      let a := run s opens closes start t
      fill (opens (t + 1)) a (decideOrder s closes t a)

/-! ## The proofs -/

/-- **No look-ahead, whole account.** The account on day `t` depends only on
opens up to day `t` and closes before it. -/
theorem run_no_look_ahead (s : Strategy) (start : Account) {o o' c c' : Prices} :
    ∀ t, SameUpTo t o o' → SameUpTo (t - 1) c c' → run s o c start t = run s o' c' start t := by
  intro t
  induction t with
  | zero => intros; rfl
  | succ t ih =>
      intro ho hc
      have hc : SameUpTo t c c' := hc
      have same := ih (ho.earlier (Nat.le_succ t)) (hc.earlier (Nat.sub_le t 1))
      simp [run, same, decideOrder, Rule.no_look_ahead hc, ho (t + 1) (Nat.le_refl _)]

theorem fill_cash_nonneg {price : Int} {a : Account} (hp : 0 ≤ price) (ha : 0 ≤ a.cash)
    (order : Order) : 0 ≤ (fill price a order).cash := by
  cases order with
  | hold => exact ha
  | sell =>
      have : 0 ≤ (a.shares : Int) * price := Int.mul_nonneg (Int.natCast_nonneg _) hp
      simp only [fill]
      omega
  | buy =>
      simp only [fill]
      split
      · next h =>
          have : a.cash / price * price ≤ a.cash := Int.ediv_mul_le _ (Int.ne_of_gt h)
          simp only
          omega
      · exact ha

/-- **No hidden borrowing.** If you start with no debt and prices are never
negative, cash is never negative. -/
theorem run_cash_nonneg (s : Strategy) (opens closes : Prices) (start : Account)
    (hp : ∀ d, 0 ≤ opens d) (h0 : 0 ≤ start.cash) :
    ∀ t, 0 ≤ (run s opens closes start t).cash := by
  intro t
  induction t with
  | zero => exact h0
  | succ t ih => exact fill_cash_nonneg (hp _) ih _

end Agentum
