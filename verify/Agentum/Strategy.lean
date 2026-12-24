/-
The rules a strategy can use, and a proof that none of them can see the future.

A strategy here is data (like StrategySpec in docs/SPEC.md), so one theorem
covers every strategy a user can ever describe in this language.
-/
namespace Agentum

abbrev Day := Nat

/-- Closing price on each day, in cents. The full history, future included. -/
abbrev Prices := Day → Int

/-- `p` and `q` have the same prices up to and including day `t`. After that
they may differ in any way. -/
def SameUpTo (t : Day) (p q : Prices) : Prop := ∀ d, d ≤ t → p d = q d

/-- The last `n` closes, ending on day `t`. -/
def window (p : Prices) (t : Day) (n : Nat) : List Int :=
  (List.range n).map fun back => p (t - back)

/-- Numbers a rule can compare. -/
inductive Term where
  | value (v : Int)
  | close
  | sma (days : Nat)
  | highest (days : Nat)
  | lowest (days : Nat)

/-- Days of history a term needs before it means anything. -/
def Term.needs : Term → Nat
  | .value _ => 0
  | .close => 1
  | .sma n | .highest n | .lowest n => n

/-- A term's value on day `t`, or `none` when there is too little history. -/
def Term.eval (p : Prices) (t : Day) (x : Term) : Option Rat :=
  if t + 1 < x.needs then none else
  match x with
  | .value v => some v
  | .close => some (p t)
  | .sma n => if n = 0 then none else some (((window p t n).foldl (· + ·) 0 : Int) / (n : Rat))
  | .highest n => (window p t n).max?.map fun v => (v : Rat)
  | .lowest n => (window p t n).min?.map fun v => (v : Rat)

/-- A yes or no question about day `t`. -/
inductive Rule where
  | lessThan (a b : Term)
  | greaterThan (a b : Term)
  | crossesAbove (a b : Term)
  | crossesBelow (a b : Term)
  | both (r s : Rule)
  | either (r s : Rule)

/-- Compare two terms. Missing history counts as "no". -/
def compare (f : Rat → Rat → Bool) (a b : Option Rat) : Bool :=
  match a, b with
  | some x, some y => f x y
  | _, _ => false

def Rule.holds (p : Prices) (t : Day) : Rule → Bool
  | .lessThan a b => compare (fun x y => decide (x < y)) (a.eval p t) (b.eval p t)
  | .greaterThan a b => compare (fun x y => decide (y < x)) (a.eval p t) (b.eval p t)
  | .crossesAbove a b =>
      decide (0 < t)
        && compare (fun x y => decide (x ≤ y)) (a.eval p (t - 1)) (b.eval p (t - 1))
        && compare (fun x y => decide (y < x)) (a.eval p t) (b.eval p t)
  | .crossesBelow a b =>
      decide (0 < t)
        && compare (fun x y => decide (y ≤ x)) (a.eval p (t - 1)) (b.eval p (t - 1))
        && compare (fun x y => decide (x < y)) (a.eval p t) (b.eval p t)
  | .both r s => r.holds p t && s.holds p t
  | .either r s => r.holds p t || s.holds p t

/-! ## The proof -/

theorem SameUpTo.earlier {t s : Day} {p q : Prices} (h : SameUpTo t p q) (hs : s ≤ t) :
    SameUpTo s p q :=
  fun d hd => h d (Nat.le_trans hd hs)

theorem window_same {t : Day} {p q : Prices} (h : SameUpTo t p q) (n : Nat) :
    window p t n = window q t n := by
  unfold window
  exact List.map_congr_left fun back _ => h (t - back) (Nat.sub_le t back)

theorem Term.eval_same {t : Day} {p q : Prices} (h : SameUpTo t p q) (x : Term) :
    x.eval p t = x.eval q t := by
  cases x <;> simp [Term.eval, window_same h, h t (Nat.le_refl t)]

/-- **No look-ahead.** Whatever happens to prices after day `t`, no rule in this
language gives a different answer on day `t`. -/
theorem Rule.no_look_ahead {t : Day} {p q : Prices} (h : SameUpTo t p q) (r : Rule) :
    r.holds p t = r.holds q t := by
  have before := h.earlier (Nat.sub_le t 1)
  induction r with
  | lessThan a b | greaterThan a b => simp [Rule.holds, Term.eval_same h]
  | crossesAbove a b | crossesBelow a b =>
      simp [Rule.holds, Term.eval_same h, Term.eval_same before]
  | both r s hr hs | either r s hr hs => simp [Rule.holds, hr, hs]

end Agentum
