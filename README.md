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
| **No `float` (or `int`) in a public method parameter** | The schema parser cannot represent floating-point parameters and fails with the *same* message. Numbers arrive as decimal strings and are parsed inside the method body, where ordinary Python is allowed. |

`read_text()` exists for the same reason: `read_verdict()` returns the raw JSON string (the contract
surface), and `read_text()` returns just the sentence (the human surface). Two views, one field.

## The contract

```python
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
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


## If EVERY contract fails — check the runner pin

Studio (v0.123.7) reports `Could not load contract schema` for every file, including a 20-line contract
with one `str` field. That is not a signature problem. The remaining candidate is the **runner pin** on
line 1.

The GenVM registry at <https://sdk.genlayer.com/main/> lists every published `py-genlayer` runner with
its version. Measured 2026-12-07:

| pin | runner version |
|---|---|
| `1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6` | v0.2.17 (the pin the docs' examples carry) |
| `kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0` | **v0.4.0 — newest published** |

Both hashes are real and both appear on the registry, so the old pin is not *invalid* — but a runner
that old against a current Studio is the failure mode that survives every source-level fix. The
contracts here ship both pins:

- `contracts/rate_verdict.py` — the documented pin (portable, matches the docs' examples)
- `contracts/rate_verdict_upgraded.py` — the v0.4.0 pin
- `contracts/minimal_check.py` — v0.4.0 pin, 20 lines, no numbers, no model, no web

Deploy `minimal_check.py` first. Loads → the environment is fine and the fault is in the other
contract's signature. Fails → try the documented pin, then the wallet, then a hard refresh.
Two files, one deploy each, and the guesswork is gone.

## If schema load still fails — triage, don't guess

Deploy `contracts/minimal_check.py` first. It is one `str` field, one write, one view, no model, no web.

| outcome | meaning | next move |
|---|---|---|
| minimal loads | Studio and the dependency pin are fine | the fault was in the bigger contract's signature — compare its parameter and return types against the rules above |
| minimal also fails | the environment, not the code | check the wallet is connected and funded, refresh the tab, then check the `Depends` pin against the Studio version |

Two views, one field: `read_verdict()` returns the JSON, `read_text()` returns only the sentence.

## The test that matters

Call `judge` twice and compare the two sentences:

| call | args | expected | what a pass means |
|---|---|---|---|
| 1 | `label="GEN", before="100", now="97"` | one sentence naming a **3.0% fall** | correct direction |
| 2 | `label="GEN", before="100", now="103"` | one sentence naming a **3.0% rise** | correct direction |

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
