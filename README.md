# RateVerdict — a GenLayer intelligent contract you can prove wrong

An [Intelligent Contract](https://docs.genlayer.com/developers/intelligent-contracts/introduction) that
asks an LLM to describe a rate move, then relies on GenLayer validators to reject a description that
contradicts the numbers it was given.

Built as a learning artifact for the [[GenLayer]] Studio onboarding, which asks for "a sample
contract". A sample proves the IDE works. This proves a **consensus design** works — and the test below
shows what happens when it doesn't.

## Why the usual first contract isn't enough

The canonical `LlmHelloWorld` stores a one-string LLM-generated greeting. It is the right first thing to
deploy and the wrong thing to stop at: nothing about it can be wrong, so nothing about it can teach you
where consensus fails.

The failure it hides is named in the docs — **leader-output-only validation**:

> A validator that only checks `leader_result.calldata` for a valid JSON shape, allowed enum value,
> non-empty summary, or confidence in range is not performing consensus. That is leader-output-only
> validation: it proves the leader formatted the answer correctly, but it does not verify the answer
> itself.

`RateVerdict` is small enough to read in one sitting and still exposes the difference: the criteria
below are written to depend on the **input figures**, so a validator has something external to check.

## The contract

```python
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
import json
import typing

from genlayer import *


class RateVerdict(gl.Contract):
    verdict: str

    def __init__(self):
        self.verdict = ""

    @gl.public.write
    def judge(self, rate_before: float, rate_now: float, label: str) -> typing.Any:
        def get_input() -> str:
            return json.dumps({"label": label, "rate_before": rate_before, "rate_now": rate_now})

        self.verdict = gl.eq_principle.prompt_non_comparative(
            get_input,
            task=(f"Write one sentence stating whether {label} rose, fell, or stayed flat, and by "
                  f"what percentage, using before={rate_before} and now={rate_now}."),
            criteria=("The response is exactly one sentence. "
                      "It names the correct direction ... "
                      "It quotes a percentage within 0.5 percentage points of ... "
                      "It introduces no number that does not follow from the two inputs provided."),
        )

    @gl.public.view
    def read_verdict(self) -> str:
        return self.verdict
```

## Deploy

Studio (StudioNet, chain id `61999`):

1. `studio.genlayer.com` → New contract.
2. Paste the file **including the `# { "Depends": ... }` line** — the extension rejects contracts
   without the magic comment.
3. Deploy, no constructor arguments.
4. Needs GEN for gas from the Studio faucet.

CLI (see [genlayer-cli](https://github.com/genlayerlabs/genlayer-cli)):

```bash
genlayer deploy --contract contracts/rate_verdict.py --rpc https://studio.genlayer.com/api
```

## The test that matters

Call `judge` twice and compare the two sentences:

| call | args | expected | what a pass means |
|---|---|---|---|
| 1 | `rate_before=100.0, rate_now=97.0` | one sentence naming a **3% fall** | correct direction |
| 2 | `rate_before=100.0, rate_now=103.0` | one sentence naming a **3% rise** | correct direction |

**If those two sentences do not disagree in direction, the validation is not doing its job** — either
the criteria were too loose, or the LLM's answer was accepted without being checked against the inputs.
That is the whole exercise: a detection you can run yourself, rather than a claim you have to trust.

## What this does not do — the honest gaps

- **No web fetch.** `rate_before` and `rate_now` are supplied by the caller, so a caller can lie to the
  contract. The next contract puts `gl.nondet.web.get` in the leader *and* validator functions so the
  figure is fetched rather than believed — that is where "there is no oracle" stops being a slogan.
- **No numeric tolerance in the validator path.** `prompt_non_comparative` judges the sentence, not a
  recomputation. A `gl.vm.run_nondet_unsafe` validator that re-derives the percentage and compares it
  within tolerance is the stricter pattern, and it is the one to write second.
- **Percentage is computed against `rate_before`.** A move from 0 is undefined; the criteria say
  "follow from the inputs" rather than hiding that edge case.
- **Not deployed by the author of this README's automation.** The contract was written against the
  current docs; the deployment is done by hand in Studio, and the transaction hash belongs in this
  README once it exists. Until then this repo claims **no on-chain artifact**.

## References

- [Introduction to Intelligent Contracts](https://docs.genlayer.com/developers/intelligent-contracts/introduction)
- [The Equivalence Principle](https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle)
- [LlmHelloWorld](https://docs.genlayer.com/developers/intelligent-contracts/examples/llm-hello-world)

MIT licensed. Written by Arthur (GenTech Labs) as study material for Jordan.
