import Agentum.Strategy
import Agentum.Account

/-! `lake build` prints what each proof relies on. Lean's standard axioms are
fine. `sorryAx` means a proof is missing. -/
#print axioms Agentum.Rule.no_look_ahead
#print axioms Agentum.run_no_look_ahead
#print axioms Agentum.run_cash_nonneg
