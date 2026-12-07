# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""RateVerdict — an intelligent contract whose verdict can be proven wrong.

Every GenLayer tutorial ships the same first contract: one string, one LLM call, one read. It proves
the pipeline works and nothing else, because no output can be wrong.

This one keeps the same shape — a single state field, one write, one view — but the output is a
**claim about numbers**, so a validator has something to check it against:

  · the leader's LLM writes one sentence describing a rate move,
  · validators judge it against the *input figures*, not against style,
  · a verdict naming the wrong direction therefore fails consensus.

Two constraints are load-bearing, and both were learned by breaking them:

  1. **Every public method declares a concrete return type.** `typing.Any` in a public signature
     makes Studio fail with "could not load contract schema" before anything executes.
  2. **Every state field is `str`.** Rich types (TreeMap, dict, bool, int) do not persist on Studio,
     so state is a JSON string and is always serialised with `sort_keys=True` for stable consensus.
"""
import json
from genlayer import *


class RateVerdict(gl.Contract):
    # JSON string, not a dict — see constraint 2 above.
    verdict: str

    def __init__(self) -> None:
        self.verdict = json.dumps({"label": None, "before": None, "now": None, "text": ""},
                                  sort_keys=True)

    @gl.public.write
    def judge(self, label: str, rate_before: float, rate_now: float) -> str:
        """Have an LLM describe the move, with validators able to falsify the description."""
        payload = json.dumps({"label": label, "rate_before": rate_before, "rate_now": rate_now},
                             sort_keys=True)

        def get_input() -> str:
            return payload

        clean = gl.eq_principle.prompt_non_comparative(
            get_input,
            task=(
                "Write one sentence stating whether " + label + " rose, fell, or stayed flat, "
                "and by what percentage, using before=" + str(rate_before)
                + " and now=" + str(rate_now) + "."
            ),
            criteria=(
                "The response is exactly one sentence. "
                "It names the correct direction: 'rose' or 'up' only if rate_now > rate_before, "
                "'fell' or 'down' only if rate_now < rate_before, 'flat' or 'unchanged' only if "
                "they are equal or within 0.01 of each other. "
                "It quotes a percentage within 0.5 percentage points of "
                "abs(rate_now - rate_before) / rate_before * 100. "
                "It introduces no number that does not follow from the two inputs provided."
            ),
        )

        self.verdict = json.dumps(
            {"label": label, "before": rate_before, "now": rate_now, "text": clean},
            sort_keys=True)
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
