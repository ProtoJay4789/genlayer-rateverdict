# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""RateVerdict — an intelligent contract whose verdict can be proven wrong.

Every GenLayer tutorial ships the same first contract: one string, one LLM call, one read. It proves
the pipeline works and nothing else, because no output can be wrong.

This one keeps the same shape — a single state field, one write, one view — but the output is a
**claim about numbers**, so a validator has something to check it against:

  · the leader's LLM writes one sentence describing a rate move,
  · validators judge it against the *input figures*, not against style,
  · a verdict naming the wrong direction therefore fails consensus.

That is the difference the docs call "leader-output-only validation" versus real consensus: a
well-formed answer is not a correct one.
"""
import json
import typing

from genlayer import *


class RateVerdict(gl.Contract):
    # Single, degenerate state field on purpose — same surface as the hello-world, so the lesson
    # stays inside the consensus design rather than the data model.
    verdict: str

    def __init__(self):
        self.verdict = ""

    @gl.public.write
    def judge(self, rate_before: float, rate_now: float, label: str) -> typing.Any:
        """Have an LLM describe the move, with validators able to falsify the description."""

        def get_input() -> str:
            return json.dumps(
                {"label": label, "rate_before": rate_before, "rate_now": rate_now}
            )

        self.verdict = gl.eq_principle.prompt_non_comparative(
            get_input,
            task=(
                f"Write one sentence stating whether {label} rose, fell, or stayed flat, and by "
                f"what percentage, using before={rate_before} and now={rate_now}."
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

    @gl.public.view
    def read_verdict(self) -> str:
        return self.verdict
