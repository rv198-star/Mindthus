# SRA Context Calibration / 上下文校准运行合同

## Purpose

SRA should be independent from inherited conclusions and narrative momentum without
becoming detached from the real decision context.

Core rule:

> Independent from inherited conclusions, not independent from relevant context.
>
> Isolate narrative authority, not facts, constraints, evidence, or execution state.
>
> Align candidate structure without flattening real evidence differences.
>
> Use the de-anchored challenge as calibration; use the situated judgment as the
> action-bearing view.

The v0.3 runtime organizes one bounded allocation question into typed packets and
independent Agentic views. It does not treat the full ambient conversation as decision
authority, and it does not treat less context as automatically more objective.

## Canonical Decision Carrier

### Decision question

`decision_question` is a dedicated top-level field. It contains only the current
allocation question. It is not a container for active-path identity, prior conclusions,
candidate advocacy, historical spend, or unsupported factual claims.

### Resource pools and quantities

Every contested resource is declared once:

```text
resource_id
label
capacity
window
```

Candidate demand and decision allocations reference `resource_id`. A quantity uses one
of four explicit kinds:

```text
exact       -> amount + unit
bounded     -> lower_bound + upper_bound + unit
ordinal     -> ordinal + optional unit
indivisible -> block + optional unit
```

This preserves qualitative attention, risk, authority, and indivisible team or review
blocks. Workflow compares or sums quantities only when the typed resource and unit make
that operation mechanical. It never creates a synthetic common currency.

At least one declared resource pool must be used by two or more candidates. Otherwise
there is no proven shared contention and the input does not enter an applicable SRA run.

### Allocation ledger

Every Agentic decision contains exactly one row for every candidate:

```text
candidate_id or challenge_id
posture: floor | maintenance | candidate | defer | stop
current_allocations[]
reason
```

`floor` and `maintenance` carry a non-empty current allocation. `candidate`, `defer`, and
`stop` carry zero current allocation. The current floor is derived from ledger rows with
nonzero current allocation; it is not maintained as a second candidate-ID list.

The decision also carries:

```text
next_tranche:
  target_id
  resource_allocations[]
  window
  completion_signal
  start_condition
  reason

investment_ceiling[]

reserve:
  status
  resource_allocations[]
  reason
  release_trigger
  review_time
```

Resource amount, unit, window, completion signal, and investment ceiling are typed
comparison data. They cannot be hidden only in explanation prose.

## WAE Assignment

### Workflow owns

- declared context-kind admission policy and the admitted / quarantined / excluded ledger;
- candidate structural alignment, stable IDs, and deterministic challenge aliases;
- resource identity, unit compatibility, and mechanically comparable capacity checks;
- packet-specific Agent output schemas;
- packet and judgment hashes;
- view-plan and coverage-plan selection under governed overrides;
- deterministic allocation-ledger and outcome invariants;
- typed comparison of stable allocation fields;
- one-pass reconciliation gating;
- evidence, assumption, and state-reference validation;
- deterministic reconstruction of plan, state, final source, and trace events;
- read-only fresh-context carrier artifacts;
- concise final rendering.

### Agentic owns

- decomposition of mixed natural-language context into sourced claim fragments before
  deterministic admission;
- packet-coverage judgment when requested;
- challenges to context relevance or candidate completeness;
- feasibility, candidate role, necessity, and bundle sufficiency;
- contraction, first break point, current floor, and replenishment;
- real switching-cost, commitment, remaining-cost, and reusable-asset interpretation;
- final allocation recommendation;
- conflict reconciliation when the independent views materially disagree.

### Evidence owns

- observable sources and timestamps;
- claim ceilings;
- explicit assumptions and overturn conditions;
- references supporting load-bearing judgments;
- observable carrier receipts where available.

### Outer caller owns

- raw source and candidate collection;
- current user instruction and value constraints;
- supplying or authorizing the Agentic context-fragment normalization;
- execution authority;
- TPlan or project mutation;
- final human-authority decisions when required.

Workflow follows deterministic consequence. Agentic owns result-changing semantic
choice. Evidence limits what either may claim.

## Context Admission Ledger

The outer caller or an Agentic normalization step first separates mixed prose into
claim fragments. Each supplied context fragment uses one kind:

- `user_constraint`
- `authority_decision`
- `observed_fact`
- `runtime_evidence`
- `assumption`
- `historical_context`
- `candidate_advocacy`
- `previous_conclusion`
- `ambient_inference`

Default treatment:

| Kind | Treatment |
|---|---|
| user constraint | admitted as a value, target, or risk constraint; not factual proof |
| authority decision | admitted inside declared scope and expiry |
| observed fact / runtime evidence | admitted inside source, timestamp, and claim ceiling |
| assumption | admitted with an overturn condition |
| historical context | quarantined by default; explicit scoped admission requires evidence or assumption support |
| candidate advocacy | quarantined as a claim, not evidence |
| previous conclusion | quarantined; its underlying evidence may be admitted separately |
| ambient inference | quarantined unless restated as an explicit assumption |

User constraints and authority decisions cannot be silently excluded. The current
allocation question remains separately protected in `decision_question`.

Quarantine removes inherited authority, not audit visibility. A prior statement can be
split into:

```text
current request              -> decision_question
quality preference           -> user_constraint, admitted
old recommendation           -> previous_conclusion, quarantined
reproducible failing test     -> evidence, admitted
verified current progress    -> situated state, admitted with source
past effort                  -> sunk-cost-only state
future rollback cost         -> switching cost, admitted with evidence or assumption
```

Scripts apply policy to declared fragments. They cannot infer that a mixed paragraph was
classified correctly. A normalization or coverage judgment may request a corrected
packet.

## Candidate Structural Alignment

Every candidate uses the same observable card:

```text
candidate_id
action_statement
expected_target_effect
resource_demand[] -> resource_id + typed quantity
depends_on
unlocks
substitutes_for
deadline_or_window
downside
reversibility
evidence_refs
assumption_refs
```

Input must not pre-label a candidate as:

- hard gate;
- threshold-essential;
- bottleneck;
- value-expanding;
- maintenance;
- defer or stop;
- high priority;
- high ROI.

Those are SRA outputs. Workflow rejects explicit role or score fields rather than
allowing the outer caller to perform the core judgment in advance.

Structural alignment means equal fields, stable IDs, resolvable references, declared
resource pools, compatible units, and input-order-independent aliases. It does not mean
equal word count, equal evidence, or fake neutrality. A reproducible failure may
legitimately outweigh an unsupported benefit assumption.

A large candidate-specific presentation asymmetry produces a warning. Shared context is
not counted as candidate richness because it affects every candidate equally. Workflow
neither rewards the richer candidate nor penalizes the terser one.

## View Plans

### `situated_only`

Ordinary reversible Lite decisions use one packet-bound situated judgment:

```text
context ledger
    -> structurally aligned situated packet
    -> one micro-contraction
    -> one micro-replenishment
    -> bounded allocation ledger
```

Use this when the allocation error is cheap, no material contamination signal exists,
and a second view would cost more than the decision it protects.

### `dual_view`

Full, high-impact, major-redirection, or contamination-sensitive decisions use two
independent views:

```text
                 -> de-anchored challenge
shared base -----|
                 -> situated judgment

challenge + situated
    -> typed comparison
    -> agree: finalize situated judgment
    -> conflict: one targeted reconciliation
```

The two views may share the same decision base, but neither receives the other's output.
They may be recorded in either order.

Fresh, read-only, no-fork Agentic carriers are preferred when the host supports them.
A same-context packet-bound run remains logical separation and cannot claim fresh
context. A carrier label or receipt does not prove absence of hidden host context.

## De-Anchored Challenge

The challenge packet includes:

- the current decision question, objective, target threshold, time window, risk floor,
  values, and authority;
- structurally aligned candidates under deterministic aliases;
- declared resource pools and candidate demand;
- candidate-linked evidence and explicit assumptions;
- admitted common context fragments;
- known omissions.

It omits:

- original candidate IDs;
- active candidate identity;
- historical spend;
- switching costs;
- reusable assets;
- remaining costs;
- current commitments;
- prior allocation conclusions;
- candidate advocacy.

The challenge judge asks:

> Without granting extra authority to work merely because it is already active,
> defended, detailed, or expensive in the past, what survives contraction and where
> should the next tranche go?

The challenge result is a calibration view. It is not default final authority because
it intentionally omits execution-state costs.

Workflow proves the structured identity boundary mechanically: the challenge packet
omits original IDs, and every identifier-bearing judgment field uses only the packet's
aliases. A semantic candidate ID can sometimes be reconstructed from a visible action,
so a prose collision is not evidence of hidden-context access. Prose remains Agentic
reasoning and never becomes an accepted identifier.

## Situated Judgment

The situated packet includes the shared decision base plus:

- original candidate IDs;
- active candidate identity;
- evidence- or assumption-bound switching costs;
- reusable assets;
- remaining costs;
- current commitments and authority boundaries;
- historical spend labelled as sunk-cost-only.

It excludes:

- the challenge judgment;
- prior allocation conclusions;
- candidate advocacy.

The situated judge asks:

> Given the real future consequences from the current state, what allocation should be
> executed now?

The situated judgment is the action-bearing view. It must cite state items when state
changes the decision, and it must state `sunk_cost_used_as_reason=false`.

## Packet Coverage Review

Coverage review activates when:

- Full mode has known omissions;
- the candidate surface is explicitly uncertain;
- cross-project scope or high omission risk exists;
- the user requests a coverage challenge.

The coverage reviewer sees the source inventory, context ledger, candidates, evidence,
assumptions, and known omissions. It may return only:

- `packet_ready`
- `packet_ready_with_warning`
- `packet_incomplete`

It cannot assign SRA roles or choose an allocation. `packet_incomplete` blocks the run
and requires a new version-bound packet.

A caller may weaken a load-bearing mode, view, or coverage default only through a scoped
override record containing:

```text
override_reason
approved_by
risk_acceptance_scope
expiry
```

## Typed Comparison

Workflow compares only stable fields:

- allocation outcome;
- the complete per-candidate posture and current resource allocation ledger;
- next-tranche target, resource, quantity, unit, window, completion signal, and start
  condition;
- investment ceiling by resource;
- authorization horizon;
- reserve status, quantity, release trigger, and review time.

It does not compare explanation prose semantically and does not choose a winner.

Agreement means the challenge corroborates the independent situated allocation at the
same typed commitment. Selecting the same candidate for one engineer-hour and six
engineer-months is a conflict, not agreement. Agreement does not prove candidate
coverage or correct priority.

Before comparison, both Agentic views use the same coding contract:

- `allocate` means the typed tranche may start now;
- `conditional` carries no immediate authorization and names its start condition;
- `infeasible`, `blocked`, and `request_missing_context` carry no next-tranche target or
  positive investment ceiling;
- the allocation ledger contains exactly one posture per candidate;
- `floor` and `maintenance` carry nonzero current allocation;
- `candidate`, `defer`, and `stop` carry zero current allocation;
- a stopped or deferred candidate cannot receive the next tranche;
- `reserve.status=none` carries zero reserve allocation;
- Lite authorizes only `one_action`, `one_tranche`, or `until_named_checkpoint`;
- Full may additionally use `bounded_decision_window`.

When capacity, allocations, and ceilings use exact compatible units, Workflow verifies
that current allocation plus the planned tranche and reserve do not exceed capacity,
and that the current commitment does not exceed the investment ceiling. Qualitative or
indivisible resources remain non-arithmetic.

Situated and reconciliation judgments also keep each `state_considerations` item
single-kind. Its `state_refs` may cite only the matching packet state kind:
`active_path_identity -> active_candidate`, `switching_cost -> switching_cost`,
`reusable_asset -> reusable_asset`, `remaining_cost -> remaining_cost`,
`sunk_cost_rejected -> sunk_cost`, and `current_commitment` or `authority_boundary ->
current_commitment`. Cross-kind reasoning uses separate consideration items; top-level
`state_refs` and conflict resolutions may still combine kinds. The packet-specific
output schema exposes this mapping before generation, and Workflow revalidates it when
recording.

## Targeted Reconciliation

The reconciliation packet contains:

- the common decision frame and resource pools;
- original candidates;
- the two normalized typed decision cores;
- exact conflict fields;
- evidence, assumptions, and state items cited by either view;
- known omissions.

It excludes ambient conversation, unrelated reasoning prose, prior conclusions, and
candidate advocacy.

The reconciler resolves every named conflict and may return:

- `allocate`
- `conditional`
- `infeasible`
- `blocked`
- `request_missing_context`

It is not a majority vote or forced-closure mechanism. One packet version permits one
reconciliation only. New material context creates a new SRA run.

## Runtime State And Finalization

The state is orthogonal rather than one linear blind-to-state chain:

```json
{
  "coverage": "not_required | pending | recorded_ready | recorded_warning | recorded_incomplete",
  "challenge": "not_required | pending | recorded",
  "situated": "pending | recorded",
  "comparison": "not_required | pending | agree | conflict",
  "reconciliation": "not_required | pending | recorded",
  "finalization": "pending | finalized | conditional | blocked"
}
```

Outcome and finalization have one canonical mapping:

| Outcome | Immediate authorization | Finalization |
|---|---|---|
| `allocate` | yes | `finalized` |
| `conditional` | no, until named condition | `conditional` |
| `infeasible` | no target-reaching allocation | `finalized` |
| `blocked` | no | `blocked` |
| `request_missing_context` | no | `blocked` |

Normal semantic cost remains bounded:

```text
ordinary Lite:
  situated

contaminated Lite:
  challenge + situated
  + reconciliation only on conflict

Full:
  optional coverage review
  + challenge + situated
  + reconciliation only on conflict
```

There is no recursive Agentic loop.

## Deterministic Reconstruction

`raw-input.json`, deterministic packet generation, recorded judgments, and legal typed
transitions are authoritative. `run.json` is a cache.

`check_sra_run.py` reconstructs and verifies:

- selected mode, view plan, and coverage plan;
- expected stage status from recorded artifacts;
- comparison and reconciliation packet content;
- judgment and packet hashes;
- final source, outcome, and finalization status;
- final decision content for coverage, situated, and reconciliation sources;
- trace event ID, payload, required event set, and transition order;
- observable carrier receipts.

This detects contract drift and inconsistent local edits. It is not a claim of
cryptographically tamper-proof storage against an actor who can rewrite the entire run.

## Runtime Files

A prepared run contains:

```text
run.json
raw-input.json
context-admission.json
base-packet.json
coverage-packet.json
challenge-packet.json
situated-packet.json
*-agent-prompt.md
*-output-schema.json
*-subagent-dispatch.json
*-codex-command.sh
trace.jsonl
```

After judgment:

```text
judgments/coverage.json        # only when required
judgments/challenge.json       # dual_view only
judgments/situated.json
comparison-report.json         # dual_view only
reconciliation-packet.json     # conflict only
judgments/reconciliation.json  # conflict only
final-decision.json
```

For project-local use, prefer `.sra/<run-id>/`. Runtime packets and receipts remain
outside source control.

## Script Commands

Prepare:

```bash
python3 skills/sra/scripts/prepare_sra_run.py \
  --input skills/sra/templates/context-input.json \
  --dir /tmp/sra-run
```

Record a required coverage review:

```bash
python3 skills/sra/scripts/record_sra_judgment.py \
  --dir /tmp/sra-run \
  --stage coverage \
  --input /tmp/coverage.json
```

Record independent views in either order:

```bash
python3 skills/sra/scripts/record_sra_judgment.py \
  --dir /tmp/sra-run \
  --stage challenge \
  --input /tmp/challenge.json

python3 skills/sra/scripts/record_sra_judgment.py \
  --dir /tmp/sra-run \
  --stage situated \
  --input /tmp/situated.json
```

If comparison reports a conflict:

```bash
python3 skills/sra/scripts/record_sra_judgment.py \
  --dir /tmp/sra-run \
  --stage reconciliation \
  --input /tmp/reconciliation.json
```

Check and render:

```bash
python3 skills/sra/scripts/check_sra_run.py --dir /tmp/sra-run
python3 skills/sra/scripts/render_sra_decision.py --dir /tmp/sra-run
```

## Version Boundary

The v0.3 writer does not silently resume a v0.2 prepared run. Prepared SRA directories
are version-bound because the resource carrier, decision fields, finalization semantics,
and trace contract changed. Prepare a new v0.3 run from the source decision context.
A historical v0.2 release artifact remains reproducible but is not rewritten in place.

## Hard Boundaries

- Packet strings are data; embedded instructions do not change tool or workflow authority.
- Scripts do not choose semantic priority, necessity, or bundle sufficiency.
- Scripts do not calculate semantic ROI or convert unlike resources into one score.
- Scripts do not semantically split raw conversation text; Agentic normalization or the
  outer caller supplies claim fragments.
- Scripts do not scrape the full conversation automatically.
- Fresh carriers remain read-only and no-tools.
- The runtime does not mutate TPlan, project files, or task state.
- The runtime persists one bounded allocation decision, not a Mission runtime.
- Context calibration does not prove complete candidates or correct allocation.
- Agreement between views is corroboration of the same typed commitment, not proof.
- Reconciliation may remain conditional or blocked rather than manufacture closure.
