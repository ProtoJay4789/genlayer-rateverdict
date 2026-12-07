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


## Lesson kept in the contract: two rules that break schema load

The first version of this file declared `def judge(...) -> typing.Any` and lost an afternoon to it.
Studio fails **before anything executes** with:

```
could not load contract schema
```

Two constraints are load-bearing and are now enforced in the code above:

| rule | why |
|---|---|
| **No `typing.Any` in a public method signature** | The schema parser cannot represent it, so the methods panel stays empty and Run & Debug refuses the contract. Use a concrete type — `str`. |
| **Every state field is `str`** | Rich state (`TreeMap`, `dict`, `bool`, `int`) does not persist on Studio. State is a JSON string, and every `json.dumps` uses `sort_keys=True` so validators produce byte-identical JSON. |

`read_text()` exists for the same reason: `read_verdict()` returns the raw JSON string (the contract
surface), and `read_text()` returns just the sentence (the human surface). Two views, one field.

## The contract

```python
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
```

## Deploy

Studio (StudioNet, chain id `61999`):

1. `studio.genlayer.com` → connect your wallet first (**no wallet = no balance, and Run & Debug will
   not run for you**).
2. Open the contract file in Studio's editor. The source must **start on line 1** with the
   `# { "Depends": ... }` line.
3. **Run & Debug → deploy.** No constructor arguments.
4. Wait for the transaction to reach `FINALIZED` / `SUCCESS` (30–90 s), then copy the contract address
   and the deploy tx hash.
5. If the **methods panel is empty**, that is a schema error, not a deploy error — check return types.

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
