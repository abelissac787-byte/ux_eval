# Synthetic Agent-Based UX Evaluation (120 Simulated MSME Personas)

> **What this is — and isn't.** Every number in this report comes from 120 *simulated* MSME personas walking through the DARMM 2.0 assessment flow under a deterministic, trait-driven behaviour model (fixed seed, no LLM calls). This is **not** "120 MSMEs tested DARMM" — it is a set of hypotheses about where the flow is likely to lose people or cause confusion, to help prioritise what to check in the real pilot. The **ranking** of issues matters far more than the absolute numbers.

## Executive summary

- Simulated population: **120 personas**, distributed across the DARMM 5x4 grid per Table 4.5 (see *Position distribution sanity check* below).
- Simulated completion rate: **63.3%** (76 of 120 personas reach the result reveal).
- Average simulated time-to-complete: **6.0 minutes** (target band: 5-7 minutes).
- Simulated reassessment intent: **35.0%** of personas (reassessment_likelihood > 0.5).
- Simulated pilot interest: **33.3%** of personas (pilot_interest > 0.5).
- Top simulated pain point: **Unsure how ‘digital readiness’ is being assessed** (60 of 120 personas) — see *Recommended product changes*.

## Completion funnel

| Stage | Personas remaining | Simulated drop since previous stage |
|---|---|---|
| Started (Entry) | 120 | — |
| Screen 1 — Your Company | 115 | 5 |
| Screen 2 — What You Know | 108 | 7 |
| Screen 3 — What You Do | 93 | 15 |
| Screen 4 — Your Systems | 81 | 12 |
| Screen 5 — Almost There | 76 | 5 |
| Reveal (Completed) | 76 | 0 |

![Completion funnel](charts/funnel.png)

![Drop-off by screen](charts/dropoff_by_screen.png)

## Persona breakdown

**By archetype:**

| Archetype | n | % of population |
|---|---|---|
| Analogue Beginner | 40 | 33.3% |
| Digitally-Ahead Lean Laggard | 13 | 10.8% |
| Balanced Improver | 47 | 39.2% |
| Mature Integrator | 3 | 2.5% |
| Skeptical Owner | 17 | 14.2% |

**By firm size** (size mix per brief: Micro 39 / Small 61 / Medium 20, skewed toward lower-maturity positions for Micro firms):

| Size | n | % of population |
|---|---|---|
| Micro | 39 | 32.5% |
| Small | 61 | 50.8% |
| Medium | 20 | 16.7% |

## UX pain points ranked

Ranking (not absolute counts) is the signal — these are the issues to probe first in the real pilot.

| Rank | Pain point | Personas affected | % of population |
|---|---|---|---|
| 1 | Unsure how ‘digital readiness’ is being assessed | 60 | 50.0% |
| 2 | Didn't understand ‘Six Sigma’ terminology | 54 | 45.0% |
| 3 | Wanted real examples of what Lean tools look like in practice | 54 | 45.0% |
| 4 | Research questions before the result felt like a detour | 37 | 30.8% |

![Pain point frequency](charts/pain_points.png)

## Engagement ranking

Average simulated engagement contribution (0-10) per flow feature, among personas who completed the assessment:

| Rank | Flow feature | Avg score (0-10) |
|---|---|---|
| 1 | Personalised roadmap / tier guidance | 6.79 |
| 2 | Grid Reveal (peak moment) | 6.77 |
| 3 | Predict-your-position (IKEA effect) | 6.06 |
| 4 | Progress bar / anchored progress | 5.75 |
| 5 | Social proof (‘120 Bangalore MSMEs’) | 3.68 |

![Engagement ranking](charts/engagement_ranking.png)

## Trust analysis

| Archetype | n | Avg trust (0-10) | Avg perceived value (0-10) | Completion rate |
|---|---|---|---|---|
| Analogue Beginner | 40 | 2.75 | 4.92 | 62.5% |
| Digitally-Ahead Lean Laggard | 13 | 8.04 | 7.28 | 69.2% |
| Balanced Improver | 47 | 7.96 | 8.12 | 63.8% |
| Mature Integrator | 3 | 9.50 | 10.00 | 100.0% |
| Skeptical Owner | 17 | 0.26 | 4.47 | 52.9% |

Trust is modelled as starting from (1 - skepticism), losing ground for each fired confusion/friction point, and gaining a small boost on reaching the plain-language result reveal. **Skeptical Owner** and **Analogue Beginner** personas — concentrated in DARMM positions L1/L2-A — are the most trust-sensitive segments.

![Trust by archetype](charts/trust_by_archetype.png)

## Position distribution sanity check

Simulated personas were assigned directly from the Table 4.5 distribution (normalised to 120), so the grid below should exactly match the input distribution — this confirms the persona generator did not drift.

| Digital \ LSS | L1 | L2 | L3 | L4 | L5 | Row total |
|---|---|---|---|---|---|---|
| D | 0 | 1 | 1 | 0 | 0 | 2 |
| C | 2 | 3 | 2 | 2 | 1 | 10 |
| B | 6 | 14 | 6 | 4 | 1 | 31 |
| A | 27 | 30 | 13 | 5 | 2 | 77 |
| **Column total** | 35 | 48 | 22 | 11 | 4 | 120 |

![Position heatmap](charts/position_heatmap.png)

## Headline stats

- **n = 120** simulated personas
- **Completion: 63.3%**
- **Avg time (completers): 6.0 min** (overall incl. drop-offs: 4.9 min)
- **Reassessment intent: 35.0%**
- **Pilot interest: 33.3%**

## Recommended product changes

Derived from the top-ranked simulated pain points above. Each item is a hypothesis to validate, not a confirmed fix:

- **Add a lightweight glossary / tooltips on Screen 2** — "Six Sigma" and related jargon is the top confusion point for low-familiarity personas. A one-line plain-language definition next to the term should reduce both confusion and Screen 2 drop-off.
- **Show a small photo/example next to each Lean tool option on Screen 3** (e.g. a 5S shadow board, a Kanban card) — personas with partial familiarity want to recognise tools they may already use under a different name.
- **Add a short "what counts as digital?" hint on Screen 4** for Analogue (Digital A) personas — they're unsure whether spreadsheets/WhatsApp count, which risks under- or over-reporting.
- **Reinforce the "unlock" framing on Screen 5** for skeptical/time-pressed owners — e.g. a persistent "Your result is ready — just 4 quick questions to unlock it" header, and consider trimming the research questions to the highest-value 2-3.
- **Investigate the largest single drop-off screen** (see drop-off chart) — completion below 80% in this simulation suggests the cumulative friction across screens compounds faster than any single screen alone would predict.

## Next step

This synthetic evaluation is a **pre-pilot prioritisation tool**. The next step is the real pilot with actual MSME respondents, which will confirm or refute these hypotheses — particularly the *ranking* of pain points and the completion funnel shape. Re-running this script (seed=42) reproduces this exact report for traceability.
