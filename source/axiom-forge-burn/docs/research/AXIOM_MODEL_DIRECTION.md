# Axiom Model — Number Theory First

## Product/research definition

Axiom Forge is the knowledge construction, experience generation, training and evaluation framework. The **Axiom Model** is the neural learner developed through that framework. The **Axiom Runtime** is the inference boundary that may combine the learned model with a verified deterministic interpreter.

The first scientific domain is elementary number theory. Other domains are deferred until the number-theory hypothesis is tested and reviewed.

## Core architecture hypothesis

A model may learn reusable semantic representations when training experiences expose the same mathematical object or relationship through multiple tasks, operators, transformations, constraints, boundaries and compositions. This is an empirical hypothesis. The architecture must be selected by ablation, not by naming a preferred neural-network family in advance.

## Separation of responsibilities

- Knowledge specification: concepts, definitions, axioms, theorems, relations, assumptions, domains and boundary conditions.
- Experience generator: formal tasks, applications, variations, counterexamples, missing-information cases and compositions.
- Neural learner: shared representations, operator semantics, relation prediction, state/derivation prediction, program interpretation and decision tasks.
- Deterministic runtime: exact arithmetic, validation, units/types where specified, program execution and diagnostics.
- Independent evaluator: oracle recomputation, held-out splits, shortcut controls, probes, interventions and human review.

## Why number theory first

It has compact formal objects, exact integer arithmetic, independently checkable results, deep internal relationships, many possible compositions, and well-defined edge cases (zero, one, sign, divisibility, primes and composites). It allows difficult generalization claims to be challenged without relying on subjective labels.

## Model architecture is an open research variable

Candidate families for later ablation:

1. Character/token Transformer over the formal expression language.
2. AST/tree encoder with typed operator nodes and numeric leaves.
3. Graph/message-passing model over entities, operations and relations.
4. Shared operator encoder with task-specific heads.
5. Hybrid model that emits structured programs and delegates exact operations to the interpreter.

Deep Sets/orderless and task-specific baselines are required controls where applicable. No architecture is promoted solely because it has higher training accuracy.

## Knowledge semantics

Represent definitions, axioms, derived theorems, observations, hypotheses, conventions, procedures, constraints and unknowns as distinct record types. A world instance must declare whether its supplied facts are closed, open, partial, contradictory or hypothetical. Absence of a fact must not silently become false in an open or partial world.

## v3.3 integration

The v3.3 review becomes the reasoning-language and execution-semantics foundation. Preserve its explicit decisions about type safety, missing fields, repeated fields, dimensions/units, scales, graph node boundaries, unknown paths, complete logical evaluation, authorized constants, overflow, and diagnostic traces. The M1 research DSL is intentionally narrower; the full v3.3 semantics are not silently claimed as implemented.

## Scientific posture

Axiom Forge must be able to demonstrate failure. It must preserve all pre-registered splits and report negative results. It must distinguish model failure from data corruption, oracle defects, split leakage, inadequate capacity, optimization failure, and hypothesis failure.
