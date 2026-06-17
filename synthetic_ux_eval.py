"""
Synthetic Agent-Based UX Evaluation (120 Simulated MSME Personas)
==================================================================

Standalone, deterministic Python tool. NOT part of the React app, makes no
network/LLM calls, and does not import anything from src/.

It builds 120 synthetic personas distributed across the DARMM 5x4 grid
according to Table 4.5 (normalised to 120), gives each persona a small set
of latent traits, and walks each persona through the Part B assessment flow
(Entry -> Screen 1..5 -> Reveal) using trait-driven, per-screen drop-off and
confusion models. The aggregated results are written as a Markdown report,
a set of PNG charts, and an optional CSV of the 120 agents.

IMPORTANT FRAMING: every output below is a HYPOTHESIS to prioritise before a
real pilot, not evidence that "120 MSMEs tested DARMM." Re-running this
script with the same SEED reproduces identical results.
"""

from __future__ import annotations

import csv
import os
from collections import Counter

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SEED = 42

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
CHARTS_DIR = os.path.join(OUT_DIR, "charts")
REPORT_PATH = os.path.join(OUT_DIR, "DARMM_Synthetic_UX_Report.md")
CSV_PATH = os.path.join(OUT_DIR, "synthetic_agents.csv")

# ── DARMM grid + Table 4.5 persona distribution (normalised to 120) ─────────
LSS_LEVELS = ["L1", "L2", "L3", "L4", "L5"]
DIGITAL_LEVELS_ROW_ORDER = ["D", "C", "B", "A"]  # matches Table 4.5 layout
LSS_RANK = {"L1": 1, "L2": 2, "L3": 3, "L4": 4, "L5": 5}
DIGITAL_RANK = {"A": 1, "B": 2, "C": 3, "D": 4}

# Table 4.5 (sums to 122), normalised to 120 by removing 1 each from the two
# largest cells (L2-A: 31->30, L1-A: 28->27).
GRID = {
    "D": {"L1": 0, "L2": 1, "L3": 1, "L4": 0, "L5": 0},
    "C": {"L1": 2, "L2": 3, "L3": 2, "L4": 2, "L5": 1},
    "B": {"L1": 6, "L2": 14, "L3": 6, "L4": 4, "L5": 1},
    "A": {"L1": 27, "L2": 30, "L3": 13, "L4": 5, "L5": 2},
}

# Size mix (Micro 39 / Small 61 / Medium 20) — assigned by maturity rank so
# that micro firms skew toward lower DARMM positions.
SIZE_COUNTS = {"Micro": 39, "Small": 61, "Medium": 20}

# ── Latent trait baselines ───────────────────────────────────────────────
LSS_FAMILIARITY_BASE = {"L1": 0.10, "L2": 0.30, "L3": 0.50, "L4": 0.70, "L5": 0.90}
DIGITAL_LITERACY_BASE = {"A": 0.15, "B": 0.45, "C": 0.70, "D": 0.90}
TIME_PRESSURE_BASE = {"Micro": 0.60, "Small": 0.40, "Medium": 0.25}

ARCHETYPES = [
    "Analogue Beginner",
    "Digitally-Ahead Lean Laggard",
    "Balanced Improver",
    "Mature Integrator",
    "Skeptical Owner",
]

# ── Screen flow (mirrors Part B) ─────────────────────────────────────────
SCREENS = [
    "Screen 1 — Your Company",
    "Screen 2 — What You Know",
    "Screen 3 — What You Do",
    "Screen 4 — Your Systems",
    "Screen 5 — Almost There",
]
ENTRY_TIME_MIN = 0.3
REVEAL_TIME_MIN = 0.3
UNLOCK_FRAMING_REDUCTION = 0.4  # Screen 5 drop is reduced by this factor

PAIN_SIXSIGMA_JARGON = "Didn't understand ‘Six Sigma’ terminology"
PAIN_LEAN_EXAMPLES = "Wanted real examples of what Lean tools look like in practice"
PAIN_DIGITAL_ASSESSED = "Unsure how ‘digital readiness’ is being assessed"
PAIN_RESEARCH_DETOUR = "Research questions before the result felt like a detour"

PAIN_COMMENT_SNIPPETS = {
    PAIN_SIXSIGMA_JARGON: "the Six Sigma terms lost me a bit",
    PAIN_LEAN_EXAMPLES: "I wish it showed pictures or examples of what these Lean tools actually look like on a shop floor",
    PAIN_DIGITAL_ASSESSED: "I wasn't sure what counts as 'digital' for a place like ours",
    PAIN_RESEARCH_DETOUR: "those last questions felt like extra work before I got to see my result",
}

ARCHETYPE_VOICE = {
    "Analogue Beginner": "We run things on paper here, so",
    "Digitally-Ahead Lean Laggard": "We've put money into software but never really organised the shop floor, so",
    "Balanced Improver": "We're doing a bit of everything already, so",
    "Mature Integrator": "We already track most of this stuff, so",
    "Skeptical Owner": "I've filled in surveys like this before and nothing changed, so",
}

# ── Engagement features (for the engagement ranking) ─────────────────────
ENGAGEMENT_FEATURES = {
    "Grid Reveal (peak moment)": lambda p: p["perceived_value"],
    "Personalised roadmap / tier guidance": lambda p: p["roadmap_usefulness"],
    "Social proof (‘120 Bangalore MSMEs’)": lambda p: 10 * p["commitment"],
    "Predict-your-position (IKEA effect)": lambda p: 10 * (1 - p["skepticism"]),
    "Progress bar / anchored progress": lambda p: 10 * (1 - p["time_pressure"]),
}


def clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


# ── C1: persona population ───────────────────────────────────────────────
def build_personas():
    personas = []
    pid = 0
    for digital_level in DIGITAL_LEVELS_ROW_ORDER:
        for lss_level in LSS_LEVELS:
            count = GRID[digital_level][lss_level]
            for _ in range(count):
                personas.append({
                    "id": pid,
                    "lss_level": lss_level,
                    "digital_level": digital_level,
                })
                pid += 1
    return personas


def assign_sizes(personas, rng):
    def maturity_index(p):
        return LSS_RANK[p["lss_level"]] + DIGITAL_RANK[p["digital_level"]]

    tiebreak = rng.random(len(personas))
    order = sorted(range(len(personas)), key=lambda i: (maturity_index(personas[i]), tiebreak[i]))

    cursor = 0
    for size, count in SIZE_COUNTS.items():
        for idx in order[cursor:cursor + count]:
            personas[idx]["size"] = size
        cursor += count


def assign_archetype(persona, rng_p):
    lss_rank = LSS_RANK[persona["lss_level"]]
    digital_rank = DIGITAL_RANK[persona["digital_level"]]
    lss_norm = (lss_rank - 1) / 4
    digital_norm = (digital_rank - 1) / 3
    gap = digital_norm - lss_norm

    if lss_rank >= 4 and digital_rank >= 3:
        return "Mature Integrator"
    if gap > 0.25:
        return "Digitally-Ahead Lean Laggard"
    if lss_rank <= 2 and digital_rank == 1:
        return "Skeptical Owner" if rng_p.random() < 0.30 else "Analogue Beginner"
    return "Balanced Improver"


def assign_traits(persona, rng_p):
    lss_rank = LSS_RANK[persona["lss_level"]]
    lss_level = persona["lss_level"]
    digital_level = persona["digital_level"]

    persona["lss_familiarity"] = clip(LSS_FAMILIARITY_BASE[lss_level] + rng_p.uniform(-0.05, 0.05))
    persona["digital_literacy"] = clip(DIGITAL_LITERACY_BASE[digital_level] + rng_p.uniform(-0.05, 0.05))
    persona["commitment"] = clip(0.15 + 0.18 * (lss_rank - 1) + rng_p.uniform(-0.05, 0.05))

    base_skepticism = 0.55 if (lss_rank <= 2 and DIGITAL_RANK[digital_level] == 1) else 0.20
    if persona["archetype"] == "Skeptical Owner":
        base_skepticism += 0.30
    persona["skepticism"] = clip(base_skepticism + rng_p.uniform(-0.05, 0.05))

    persona["time_pressure"] = clip(TIME_PRESSURE_BASE[persona["size"]] + rng_p.uniform(-0.05, 0.05))

    # Whether the persona has actually implemented Lean/SS tools yet — drives
    # the Screen 3 skip logic (mirrors LSS levels L3+ = "tools implemented").
    persona["has_tools"] = lss_rank >= 3


# ── C2: per-screen behaviour ──────────────────────────────────────────────
def screen_drop_and_pain(screen_idx, persona):
    pains = []
    if screen_idx == 0:  # Your Company
        p = 0.02 + 0.04 * persona["time_pressure"]
    elif screen_idx == 1:  # What You Know
        p = 0.02 + 0.10 * (1 - persona["lss_familiarity"])
        if persona["lss_familiarity"] < 0.3:
            pains.append(PAIN_SIXSIGMA_JARGON)
    elif screen_idx == 2:  # What You Do
        p = 0.03 + 0.12 * (1 - persona["lss_familiarity"]) + 0.08 * (1 - persona["commitment"])
        if not persona["has_tools"]:
            p *= 0.8  # shorter, skip-logic flow -> slightly lower drop
        if 0.2 <= persona["lss_familiarity"] <= 0.5:
            pains.append(PAIN_LEAN_EXAMPLES)
    elif screen_idx == 3:  # Your Systems
        p = 0.02 + 0.10 * (1 - persona["digital_literacy"])
        if persona["digital_level"] == "A":
            pains.append(PAIN_DIGITAL_ASSESSED)
    else:  # Almost There (research, pre-reveal)
        base = 0.05 + 0.15 * persona["skepticism"] + 0.10 * persona["time_pressure"]
        p = base * (1 - UNLOCK_FRAMING_REDUCTION)
        if persona["skepticism"] > 0.5:
            pains.append(PAIN_RESEARCH_DETOUR)
    return p, pains


def simulate_persona(persona, rng_p):
    pain_points = []
    for idx, screen in enumerate(SCREENS):
        p_drop, pains = screen_drop_and_pain(idx, persona)
        pain_points.extend(pains)
        if rng_p.random() < p_drop:
            return False, screen, pain_points
    return True, None, pain_points


def screen_time(idx, persona):
    if idx == 2:  # What You Do — longer if the persona has tools to describe
        return 1.5 if persona["has_tools"] else 1.0
    return [1.2, 1.0, None, 1.0, 1.0][idx]


def compute_time_spent(persona, completed, dropoff_screen):
    t = ENTRY_TIME_MIN
    for idx, screen in enumerate(SCREENS):
        st = screen_time(idx, persona)
        if dropoff_screen == screen:
            return round(t + st * 0.5, 2)
        t += st
    if completed:
        t += REVEAL_TIME_MIN
    return round(t, 2)


def synthetic_comment(persona, completed, dropoff_screen, pain_points):
    voice = ARCHETYPE_VOICE[persona["archetype"]]
    if not completed:
        if pain_points:
            reason = PAIN_COMMENT_SNIPPETS[pain_points[-1]]
        else:
            reason = "I got busy and didn't finish in one go"
        return f"{voice} {reason}, and I dropped off around the '{dropoff_screen}' step."
    if pain_points:
        reason = PAIN_COMMENT_SNIPPETS[pain_points[0]]
        return f"{voice} {reason} — but seeing exactly where we sit on the grid made it worth finishing."
    return f"{voice} this was quick and the result actually matched how I see the business."


def evaluate_persona(persona, rng_p):
    completed, dropoff_screen, pain_points = simulate_persona(persona, rng_p)

    trust = (1 - persona["skepticism"]) * 10
    trust -= len(pain_points)
    if completed:
        trust += 1.5
    trust = round(clip(trust, 0, 10), 2)

    value = 5 + 3 * persona["commitment"] + 2 * (1 - persona["skepticism"]) - len(pain_points)
    if completed:
        value += 1.5
    value = round(clip(value, 0, 10), 2)

    roadmap_base = {"L1": 5.0, "L2": 8.0, "L3": 8.5, "L4": 8.0, "L5": 5.0}[persona["lss_level"]]
    if persona["lss_level"] == "L1" and persona["commitment"] < 0.2:
        roadmap_base -= 1.5  # "very-low-L1" — likely to feel overwhelmed by any roadmap
    roadmap_usefulness = round(clip(roadmap_base + rng_p.uniform(-0.3, 0.3), 0, 10), 2)

    if completed:
        reassessment_likelihood = clip(0.5 * (trust / 10) + 0.5 * (value / 10))
    else:
        reassessment_likelihood = clip(0.15 * (trust / 10))
    reassessment_likelihood = round(reassessment_likelihood, 2)

    pilot_interest = 0.4 * persona["commitment"] + 0.3 * (1 - persona["skepticism"]) + 0.3 * (value / 10)
    if not completed:
        pilot_interest *= 0.3
    pilot_interest = round(clip(pilot_interest), 2)

    persona.update({
        "completed": completed,
        "dropoff_screen": dropoff_screen,
        "pain_points": pain_points,
        "trust_score": trust,
        "perceived_value": value,
        "roadmap_usefulness": roadmap_usefulness,
        "reassessment_likelihood": reassessment_likelihood,
        "pilot_interest": pilot_interest,
        "time_spent_min": compute_time_spent(persona, completed, dropoff_screen),
        "comment": synthetic_comment(persona, completed, dropoff_screen, pain_points),
    })


def build_population():
    rng = np.random.default_rng(SEED)
    personas = build_personas()
    assign_sizes(personas, rng)
    for p in personas:
        rng_p = np.random.default_rng(SEED * 1000 + p["id"])
        p["archetype"] = assign_archetype(p, rng_p)
        assign_traits(p, rng_p)
        evaluate_persona(p, rng_p)
    return personas


# ── C3: aggregation ────────────────────────────────────────────────────────
def build_funnel(personas):
    n = len(personas)
    funnel = [("Started (Entry)", n)]
    remaining = n
    for screen in SCREENS:
        dropped = sum(1 for p in personas if p["dropoff_screen"] == screen)
        remaining -= dropped
        funnel.append((screen, remaining))
    funnel.append(("Reveal (Completed)", sum(1 for p in personas if p["completed"])))
    return funnel


def build_pain_point_ranking(personas):
    counter = Counter()
    for p in personas:
        counter.update(p["pain_points"])
    return counter.most_common()


def build_engagement_ranking(personas):
    completers = [p for p in personas if p["completed"]]
    scores = {}
    for name, fn in ENGAGEMENT_FEATURES.items():
        scores[name] = sum(fn(p) for p in completers) / len(completers)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)


def build_trust_by_archetype(personas):
    out = {}
    for archetype in ARCHETYPES:
        group = [p for p in personas if p["archetype"] == archetype]
        if not group:
            continue
        out[archetype] = {
            "n": len(group),
            "avg_trust": sum(p["trust_score"] for p in group) / len(group),
            "avg_value": sum(p["perceived_value"] for p in group) / len(group),
            "completion_rate": 100 * sum(1 for p in group if p["completed"]) / len(group),
        }
    return out


def build_position_grid(personas):
    grid = {d: {l: 0 for l in LSS_LEVELS} for d in DIGITAL_LEVELS_ROW_ORDER}
    for p in personas:
        grid[p["digital_level"]][p["lss_level"]] += 1
    return grid


def build_persona_breakdown(personas):
    by_archetype = Counter(p["archetype"] for p in personas)
    by_size = Counter(p["size"] for p in personas)
    return by_archetype, by_size


def build_headline_stats(personas):
    n = len(personas)
    completed = [p for p in personas if p["completed"]]
    return {
        "n": n,
        "completion_rate": 100 * len(completed) / n,
        "avg_time_completed": sum(p["time_spent_min"] for p in completed) / len(completed) if completed else 0,
        "avg_time_overall": sum(p["time_spent_min"] for p in personas) / n,
        "reassessment_pct": 100 * sum(1 for p in personas if p["reassessment_likelihood"] > 0.5) / n,
        "pilot_interest_pct": 100 * sum(1 for p in personas if p["pilot_interest"] > 0.5) / n,
    }


# ── Charts ────────────────────────────────────────────────────────────────
def chart_funnel(funnel):
    labels = [name for name, _ in funnel]
    values = [count for _, count in funnel]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.barh(labels[::-1], values[::-1], color="#1d4ed8")
    for i, v in enumerate(values[::-1]):
        ax.text(v + 1, i, str(v), va="center")
    ax.set_xlabel("Personas remaining")
    ax.set_title("Completion funnel (n=120 simulated personas)")
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS_DIR, "funnel.png"), dpi=150)
    plt.close(fig)


def chart_dropoff_by_screen(personas):
    counts = [sum(1 for p in personas if p["dropoff_screen"] == s) for s in SCREENS]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(range(len(SCREENS)), counts, color="#d97706")
    ax.set_xticks(range(len(SCREENS)))
    ax.set_xticklabels([s.replace("— ", "—\n") for s in SCREENS], fontsize=8)
    ax.set_ylabel("Personas dropping off")
    ax.set_title("Simulated drop-off per screen")
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS_DIR, "dropoff_by_screen.png"), dpi=150)
    plt.close(fig)


def chart_pain_points(ranking):
    if not ranking:
        return
    labels = [name for name, _ in ranking][::-1]
    values = [count for _, count in ranking][::-1]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.barh(labels, values, color="#2563eb")
    for i, v in enumerate(values):
        ax.text(v + 0.3, i, str(v), va="center")
    ax.set_xlabel("Personas reporting this pain point")
    ax.set_title("UX pain-point frequency")
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS_DIR, "pain_points.png"), dpi=150)
    plt.close(fig)


def chart_trust_by_archetype(trust_by_archetype):
    labels = list(trust_by_archetype.keys())
    values = [trust_by_archetype[a]["avg_trust"] for a in labels]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(labels, values, color="#16a34a")
    ax.set_ylim(0, 10)
    ax.set_ylabel("Avg trust score (0-10)")
    ax.set_title("Trust by persona archetype")
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS_DIR, "trust_by_archetype.png"), dpi=150)
    plt.close(fig)


def chart_position_heatmap(grid):
    data = np.array([[grid[d][l] for l in LSS_LEVELS] for d in DIGITAL_LEVELS_ROW_ORDER])
    fig, ax = plt.subplots(figsize=(7, 5))
    im = ax.imshow(data, cmap="Blues")
    ax.set_xticks(range(len(LSS_LEVELS)))
    ax.set_xticklabels(LSS_LEVELS)
    ax.set_yticks(range(len(DIGITAL_LEVELS_ROW_ORDER)))
    ax.set_yticklabels(DIGITAL_LEVELS_ROW_ORDER)
    ax.set_xlabel("LSS maturity level")
    ax.set_ylabel("Digital readiness level")
    ax.set_title("Simulated persona positions (5x4 DARMM grid)")
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            ax.text(j, i, str(data[i, j]), ha="center", va="center",
                    color="white" if data[i, j] > data.max() / 2 else "black")
    fig.colorbar(im, ax=ax, label="Persona count")
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS_DIR, "position_heatmap.png"), dpi=150)
    plt.close(fig)


def chart_engagement_ranking(ranking):
    labels = [name for name, _ in ranking][::-1]
    values = [score for _, score in ranking][::-1]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.barh(labels, values, color="#1d4ed8")
    ax.set_xlim(0, 10)
    ax.set_xlabel("Engagement score (0-10, avg over completers)")
    ax.set_title("Engagement ranking by flow feature")
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS_DIR, "engagement_ranking.png"), dpi=150)
    plt.close(fig)


def generate_charts(personas, funnel, pain_ranking, trust_by_archetype, position_grid, engagement_ranking):
    os.makedirs(CHARTS_DIR, exist_ok=True)
    chart_funnel(funnel)
    chart_dropoff_by_screen(personas)
    chart_pain_points(pain_ranking)
    chart_trust_by_archetype(trust_by_archetype)
    chart_position_heatmap(position_grid)
    chart_engagement_ranking(engagement_ranking)


# ── CSV export ────────────────────────────────────────────────────────────
def write_csv(personas):
    fields = [
        "id", "lss_level", "digital_level", "size", "archetype",
        "lss_familiarity", "digital_literacy", "commitment", "skepticism", "time_pressure",
        "has_tools", "completed", "dropoff_screen", "pain_points",
        "trust_score", "perceived_value", "roadmap_usefulness",
        "reassessment_likelihood", "pilot_interest", "time_spent_min", "comment",
    ]
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for p in personas:
            row = dict(p)
            row["pain_points"] = "; ".join(p["pain_points"])
            writer.writerow(row)


# ── Recommended product changes ─────────────────────────────────────────
def recommend_changes(pain_ranking, headline):
    recs = []
    pain_set = dict(pain_ranking)
    if pain_set.get(PAIN_SIXSIGMA_JARGON, 0) >= 5:
        recs.append(
            "**Add a lightweight glossary / tooltips on Screen 2** — \"Six Sigma\" and "
            "related jargon is the top confusion point for low-familiarity personas. "
            "A one-line plain-language definition next to the term should reduce both "
            "confusion and Screen 2 drop-off."
        )
    if pain_set.get(PAIN_LEAN_EXAMPLES, 0) >= 5:
        recs.append(
            "**Show a small photo/example next to each Lean tool option on Screen 3** "
            "(e.g. a 5S shadow board, a Kanban card) — personas with partial familiarity "
            "want to recognise tools they may already use under a different name."
        )
    if pain_set.get(PAIN_DIGITAL_ASSESSED, 0) >= 5:
        recs.append(
            "**Add a short \"what counts as digital?\" hint on Screen 4** for Analogue "
            "(Digital A) personas — they're unsure whether spreadsheets/WhatsApp count, "
            "which risks under- or over-reporting."
        )
    if pain_set.get(PAIN_RESEARCH_DETOUR, 0) >= 5:
        recs.append(
            "**Reinforce the \"unlock\" framing on Screen 5** for skeptical/time-pressed "
            "owners — e.g. a persistent \"Your result is ready — just 4 quick questions to "
            "unlock it\" header, and consider trimming the research questions to the "
            "highest-value 2-3."
        )
    if headline["completion_rate"] < 80:
        recs.append(
            "**Investigate the largest single drop-off screen** (see drop-off chart) — "
            "completion below 80% in this simulation suggests the cumulative friction "
            "across screens compounds faster than any single screen alone would predict."
        )
    if not recs:
        recs.append(
            "No pain point crossed the flagging threshold in this run — re-run with a "
            "larger or more skeptical persona mix to stress-test further before the pilot."
        )
    return recs


# ── Report ────────────────────────────────────────────────────────────────
def fmt_pct(x):
    return f"{x:.1f}%"


def generate_report(personas, funnel, pain_ranking, engagement_ranking,
                     trust_by_archetype, position_grid, by_archetype, by_size, headline):
    lines = []
    a = lines.append

    a("# Synthetic Agent-Based UX Evaluation (120 Simulated MSME Personas)")
    a("")
    a("> **What this is — and isn't.** Every number in this report comes from "
      "120 *simulated* MSME personas walking through the DARMM 2.0 assessment "
      "flow under a deterministic, trait-driven behaviour model (fixed seed, "
      "no LLM calls). This is **not** \"120 MSMEs tested DARMM\" — it is a "
      "set of hypotheses about where the flow is likely to lose people or "
      "cause confusion, to help prioritise what to check in the real pilot. "
      "The **ranking** of issues matters far more than the absolute numbers.")
    a("")

    a("## Executive summary")
    a("")
    a(f"- Simulated population: **{headline['n']} personas**, distributed across the "
      "DARMM 5x4 grid per Table 4.5 (see *Position distribution sanity check* below).")
    a(f"- Simulated completion rate: **{fmt_pct(headline['completion_rate'])}** "
      f"({sum(1 for p in personas if p['completed'])} of {headline['n']} personas reach the result reveal).")
    a(f"- Average simulated time-to-complete: **{headline['avg_time_completed']:.1f} minutes** "
      f"(target band: 5-7 minutes).")
    a(f"- Simulated reassessment intent: **{fmt_pct(headline['reassessment_pct'])}** of personas "
      "(reassessment_likelihood > 0.5).")
    a(f"- Simulated pilot interest: **{fmt_pct(headline['pilot_interest_pct'])}** of personas "
      "(pilot_interest > 0.5).")
    a(f"- Top simulated pain point: **{pain_ranking[0][0]}** "
      f"({pain_ranking[0][1]} of {headline['n']} personas) — see *Recommended product changes*."
      if pain_ranking else "- No pain points fired in this run.")
    a("")

    a("## Completion funnel")
    a("")
    a("| Stage | Personas remaining | Simulated drop since previous stage |")
    a("|---|---|---|")
    prev = headline["n"]
    for name, count in funnel:
        dropped = prev - count if name != "Started (Entry)" else 0
        a(f"| {name} | {count} | {dropped if name != 'Started (Entry)' else '—'} |")
        prev = count
    a("")
    a("![Completion funnel](charts/funnel.png)")
    a("")
    a("![Drop-off by screen](charts/dropoff_by_screen.png)")
    a("")

    a("## Persona breakdown")
    a("")
    a("**By archetype:**")
    a("")
    a("| Archetype | n | % of population |")
    a("|---|---|---|")
    for archetype in ARCHETYPES:
        n = by_archetype.get(archetype, 0)
        a(f"| {archetype} | {n} | {fmt_pct(100 * n / headline['n'])} |")
    a("")
    a("**By firm size** (size mix per brief: Micro 39 / Small 61 / Medium 20, "
      "skewed toward lower-maturity positions for Micro firms):")
    a("")
    a("| Size | n | % of population |")
    a("|---|---|---|")
    for size in ["Micro", "Small", "Medium"]:
        n = by_size.get(size, 0)
        a(f"| {size} | {n} | {fmt_pct(100 * n / headline['n'])} |")
    a("")

    a("## UX pain points ranked")
    a("")
    a("Ranking (not absolute counts) is the signal — these are the issues to "
      "probe first in the real pilot.")
    a("")
    a("| Rank | Pain point | Personas affected | % of population |")
    a("|---|---|---|---|")
    for i, (pain, count) in enumerate(pain_ranking, start=1):
        a(f"| {i} | {pain} | {count} | {fmt_pct(100 * count / headline['n'])} |")
    if not pain_ranking:
        a("| — | *(none fired in this run)* | — | — |")
    a("")
    a("![Pain point frequency](charts/pain_points.png)")
    a("")

    a("## Engagement ranking")
    a("")
    a("Average simulated engagement contribution (0-10) per flow feature, "
      "among personas who completed the assessment:")
    a("")
    a("| Rank | Flow feature | Avg score (0-10) |")
    a("|---|---|---|")
    for i, (name, score) in enumerate(engagement_ranking, start=1):
        a(f"| {i} | {name} | {score:.2f} |")
    a("")
    a("![Engagement ranking](charts/engagement_ranking.png)")
    a("")

    a("## Trust analysis")
    a("")
    a("| Archetype | n | Avg trust (0-10) | Avg perceived value (0-10) | Completion rate |")
    a("|---|---|---|---|---|")
    for archetype, stats in trust_by_archetype.items():
        a(f"| {archetype} | {stats['n']} | {stats['avg_trust']:.2f} | "
          f"{stats['avg_value']:.2f} | {fmt_pct(stats['completion_rate'])} |")
    a("")
    a("Trust is modelled as starting from (1 - skepticism), losing ground for "
      "each fired confusion/friction point, and gaining a small boost on "
      "reaching the plain-language result reveal. **Skeptical Owner** and "
      "**Analogue Beginner** personas — concentrated in DARMM positions L1/L2-A "
      "— are the most trust-sensitive segments.")
    a("")
    a("![Trust by archetype](charts/trust_by_archetype.png)")
    a("")

    a("## Position distribution sanity check")
    a("")
    a("Simulated personas were assigned directly from the Table 4.5 distribution "
      "(normalised to 120), so the grid below should exactly match the input "
      "distribution — this confirms the persona generator did not drift.")
    a("")
    header = "| Digital \\ LSS | " + " | ".join(LSS_LEVELS) + " | Row total |"
    sep = "|---" * (len(LSS_LEVELS) + 2) + "|"
    a(header)
    a(sep)
    for d in DIGITAL_LEVELS_ROW_ORDER:
        row_total = sum(position_grid[d][l] for l in LSS_LEVELS)
        a(f"| {d} | " + " | ".join(str(position_grid[d][l]) for l in LSS_LEVELS) + f" | {row_total} |")
    col_totals = [sum(position_grid[d][l] for d in DIGITAL_LEVELS_ROW_ORDER) for l in LSS_LEVELS]
    a(f"| **Column total** | " + " | ".join(str(c) for c in col_totals) + f" | {headline['n']} |")
    a("")
    a("![Position heatmap](charts/position_heatmap.png)")
    a("")

    a("## Headline stats")
    a("")
    a(f"- **n = {headline['n']}** simulated personas")
    a(f"- **Completion: {fmt_pct(headline['completion_rate'])}**")
    a(f"- **Avg time (completers): {headline['avg_time_completed']:.1f} min** "
      f"(overall incl. drop-offs: {headline['avg_time_overall']:.1f} min)")
    a(f"- **Reassessment intent: {fmt_pct(headline['reassessment_pct'])}**")
    a(f"- **Pilot interest: {fmt_pct(headline['pilot_interest_pct'])}**")
    a("")

    a("## Recommended product changes")
    a("")
    a("Derived from the top-ranked simulated pain points above. Each item is a "
      "hypothesis to validate, not a confirmed fix:")
    a("")
    for rec in recommend_changes(pain_ranking, headline):
        a(f"- {rec}")
    a("")

    a("## Next step")
    a("")
    a("This synthetic evaluation is a **pre-pilot prioritisation tool**. The "
      "next step is the real pilot with actual MSME respondents, which will "
      "confirm or refute these hypotheses — particularly the *ranking* of pain "
      "points and the completion funnel shape. Re-running this script "
      f"(seed={SEED}) reproduces this exact report for traceability.")
    a("")

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    personas = build_population()

    funnel = build_funnel(personas)
    pain_ranking = build_pain_point_ranking(personas)
    engagement_ranking = build_engagement_ranking(personas)
    trust_by_archetype = build_trust_by_archetype(personas)
    position_grid = build_position_grid(personas)
    by_archetype, by_size = build_persona_breakdown(personas)
    headline = build_headline_stats(personas)

    generate_charts(personas, funnel, pain_ranking, trust_by_archetype, position_grid, engagement_ranking)
    write_csv(personas)
    generate_report(personas, funnel, pain_ranking, engagement_ranking,
                     trust_by_archetype, position_grid, by_archetype, by_size, headline)

    print(f"Wrote report:  {REPORT_PATH}")
    print(f"Wrote charts:  {CHARTS_DIR}/*.png")
    print(f"Wrote agents:  {CSV_PATH}")
    print(f"Completion rate: {headline['completion_rate']:.1f}% "
          f"({sum(1 for p in personas if p['completed'])}/{headline['n']})")


if __name__ == "__main__":
    main()
