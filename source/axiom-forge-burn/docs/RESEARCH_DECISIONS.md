# Research decisions and prior-work integration

This project was started with the user's earlier artifacts as research inputs, not as unexamined code dependencies.

## Prior experiments and artifacts

### Decision-only model bootstrap corpus v1.1

The earlier corpus has 120,000 decision rows across 11 families and 688,370 candidate rows. It established useful engineering patterns: deterministic oracles, opaque request-local candidate IDs, variable candidate sets, per-row provenance, candidate permutation, abstention, and explicit OOD records. Its own dataset card also states that it is templated, mostly English, and not a frontier-scale pretraining corpus. Axiom Forge reuses these principles but targets a broader knowledge representation: concepts, typed relations, atomic rules, examples, counterexamples, and multi-task reasoning scenarios rather than only candidate selection.

### AI Use-Case Atlas seed

The prior atlas contains 1,010 use cases across 42 domains, 20 capability families, 20 implementation patterns, and 23 India-oriented use-case seeds. Axiom Forge includes a reference copy to inform future domain packs. It is a planning catalog, not a source of labelled ground truth.

### TinyWorld small-model experiment

The previous neural-foundry experiment trained a roughly 100K-parameter decoder on a compact synthetic corpus. It performed well on some simple task families but arithmetic addition evaluation was substantially weaker than copy/count/fact tasks. This demonstrates that token volume and loss reduction are not sufficient evidence of balanced capability: per-family held-out tasks matter.

### Neural world reconstruction M1

The controlled 6×6 Othello experiment found that a trained recurrent probe could decode state information above an untrained control, but an orderless move-token bag baseline performed better (about 69% vs about 62% selected-layer occupancy accuracy across the reported seeds). The study explicitly did not establish a uniquely learned world graph or unsupervised fact extraction. For Axiom Forge, this motivates tests that separate true relational/compositional learning from shortcuts based on counts, positions, recurring tokens, or answer format.

## External research informing the design

- **Synthetic-data diversity:** Chen et al., [*On the Diversity of Synthetic Data and its Impact on Training Large Language Models*](https://arxiv.org/abs/2410.15226) (2024), studied diversity and reported positive correlation between a cluster-based diversity measure and downstream performance in its controlled experiments. The takeaway is to measure semantic diversity, not assume more rows are better.
- **Dataset transformation:** Gandhi et al., [*Better Synthetic Data by Retrieving and Transforming Existing Datasets*](https://aclanthology.org/2024.findings-acl.385/) (Findings of ACL 2024), proposes transforming existing datasets to fit a target task. Axiom Forge therefore plans source-backed transformation adapters alongside pure programmatic generation.
- **Arithmetic generalization:** Xu et al., [*Principled Understanding of Generalization for Generative Transformer Models in Arithmetic Reasoning Tasks*](https://aclanthology.org/2025.acl-long.235/) (ACL 2025), highlights the relationship between task structure, training distributions and length generalization. This motivates explicit magnitude/composition regimes.
- **Template leakage:** Linjordet and Balog, [*Sanitizing Synthetic Training Data Generation for Question Answering over Knowledge Graphs*](https://krisztianbalog.com/files/ictir2020-synthetic.pdf) (2020), describes how splitting generated instances after template instantiation can leak templates across train/test. Axiom Forge groups variants together and plans stricter template-family holdouts in the next evaluation milestone.

## Design consequences

1. Do not generate only paraphrases; enumerate semantic dimensions and their interactions.
2. Build the scenario before the sentence; calculate/check the answer before rendering.
3. Preserve explicit relations and rules as knowledge records, not only as latent patterns in QA text.
4. Generate both positive and negative cases, including boundary values and misconceptions.
5. Group related records before splitting; hold out compositions and ranges deliberately.
6. Measure per-concept and per-family results, not only aggregate accuracy or training loss.
7. Retain exact algorithmic baselines; do not ask a neural model to learn deterministic calculation as the only route to a correct result.
8. Keep knowledge claims evidence-bearing. A decoded or generated graph is a candidate representation until verified.
