# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }
"""RateVerdict — an intelligent contract whose verdict can be proven wrong.

Every GenLayer tutorial ships the same first contract: one string, one LLM call, one read. It proves
the pipeline works and nothing else, because no output can be wrong.

This one keeps the same shape — a single state field, one write, one view — but the truth behind the
verdict is computed deterministically in the contract, so a validator has something to check it
against and a wrong direction fails consensus.

Three constraints are load-bearing, and all three were learned by breaking them:

  1. **Every public method declares a concrete return type.** `typing.Any` in a public signature
     makes Studio fail with "could not load contract schema" before anything executes.
  2. **Public parameters are `str`, not `float`.** The schema parser cannot represent floating-point
     parameters, and the failure looks identical to (1). Numbers arrive as decimal strings and are
     parsed inside the method body, where ordinary Python is allowed.
  3. **Every state field is `str`.** Rich types (TreeMap, dict, bool, int) do not persist on Studio,
     so state is a JSON string and is always serialised with `sort_keys=True`.
"""
import json
from genlayer import *


class RateVerdict(gl.Contract):
    # JSON string, not a dict — see constraint 3 above.
    verdict: str

    def __init__(self) -> None:
        self.verdict = json.dumps(
            {"label": "", "before": "", "now": "", "change_pct": "", "text": ""},
            sort_keys=True,
        )

    @gl.public.write
    def judge(self, label: str, before: str, now: str) -> str:
        """Compute the move deterministically, then have an LLM describe it.

        `before` and `now` are decimal strings ("100", "97.5") because float parameters are not
        representable in the contract schema. The arithmetic below is plain Python inside the
        method body, so the direction and percentage are exact before any model is involved —
        which is what gives validators something to falsify.
        """
        b = float(before)
        n = float(now)
        if b == 0.0:
            raise gl.vm.UserError("before must not be zero: a percentage change from zero is undefined")

        delta = n - b
        change_pct = abs(delta) / abs(b) * 100.0
        if change_pct < 0.01:
            direction = "flat"
        elif delta > 0:
            direction = "rose"
        else:
            direction = "fell"

        # The prompt carries the contract's own computed answer, so the model's only job is prose.
        # A validator reading the same inputs can therefore check the sentence against the figures
        # rather than judging style.
        facts = json.dumps(
            {"label": label, "before": before, "now": now,
             "direction": direction, "change_pct": round(change_pct, 2)},
            sort_keys=True,
        )

        def get_input() -> str:
            return facts

        clean = gl.eq_principle.prompt_non_comparative(
            get_input,
            task=(
                "Using only these figures, write one sentence stating that " + label + " "
                + direction + " by " + str(round(change_pct, 2)) + " per cent, from " + before
                + " to " + now + "."
            ),
            criteria=(
                "The response is exactly one sentence. "
                "It states the direction '" + direction + "'. "
                "It quotes a percentage within 0.5 percentage points of "
                + str(round(change_pct, 2)) + ". "
                "It introduces no number that is not present in the figures provided."
            ),
        )

        self.verdict = json.dumps(
            {"label": label, "before": before, "now": now,
             "change_pct": str(round(change_pct, 2)), "text": clean},
            sort_keys=True,
        )
        return self.verdict

    @gl.public.view
    def read_verdict(self) -> str:
        return self.verdict

    @gl.public.view
    def read_text(self) -> str:
        try:
            return json.loads(self.verdict).get("text", "")
        except Exception:
            return ""
