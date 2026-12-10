# Algorithm guide: when to use each one

This guide takes the five built-in queueing algorithms one at a time and answers a simple question for each: **when should NimbusDesk use it?**

The short answer is the theme of the whole project: **there is no holy grail algorithm.** Every algorithm wins somewhere and loses somewhere. Which one is "best" depends on what kind of day the desk is having and on what NimbusDesk cares about most.

## How we tested

- Every algorithm ran on the same **8 sample days** in `data/samples/`: two normal days, five edge cases and one real day of traffic from the Kaggle dataset.
- Default settings: skill routing on, SLA targets of Critical 15 / High 60 / Medium 240 / Low 480 minutes, and the default Fitness Score weights.
- **Score** is the 0–100 Fitness Score with its grade. **Rank** compares the five algorithms on that day (1 is best; ties share a rank).
- **SLA breach** is the share of tickets picked up later than their target. **Critical avg wait** is how long Critical tickets waited on average. **Longest Low wait** is the longest any Low ticket waited, our measure of starvation.
- Every number comes from `tests/golden/baselines.json`, which the test suite locks, so the app shows exactly the same results. The full table is in [results_summary.md](results_summary.md).

## Quick pick

| If NimbusDesk needs… | Use | Why |
|---|---|---|
| A safe all-round default | **Priority with Aging** | Best or joint best on 6 of 8 days, highest average score (83.4) |
| Critical tickets answered fastest | **Strict Priority** or **SLA / EDF** | Critical tickets wait 6.6 min on a steady day, against 33.2 with FIFO |
| SLA targets met, as a contract | **SLA / Earliest Deadline First** | Lowest breach rate on the real Kaggle day (3.5%) |
| The shortest average wait | **Shortest Job First** | Lowest average wait on a steady day (18.9 min) |
| Nobody jumps the queue | **FIFO** | Strict arrival order; the easiest rule to explain to customers |

## Scores at a glance

| Algorithm | Average score (8 days) | Best or joint best on | Smallest team on a steady day |
|---|---:|:---:|:---:|
| Priority with Aging | **83.4** | **6 of 8 days** | 4 agents (3 with breaks) |
| SLA / Earliest Deadline First | 82.7 | 2 of 8 | **3 agents** |
| Strict Priority | 81.0 | 2 of 8 | **3 agents** |
| Shortest Job First | 75.2 | 1 of 8 | 4 agents |
| FIFO | 70.2 | 3 of 8 | 4 agents |

"Smallest team" comes from the staffing sweep on Normal 1 and Normal 2: the fewest agents that keep every Critical ticket within 15 minutes and breach at most 5% of tickets. Several "joint best" results come from the quiet day and the all-on-break day, where every algorithm scores almost the same because ordering cannot help.

---

## FIFO: oldest ticket first

**Rule:** serve tickets strictly in the order they arrived.

| Day | Score | Rank (of 5) | SLA breach | Critical avg wait | Longest Low wait |
|---|---|:---:|---:|---:|---:|
| Normal 1: steady day | 64.2 D | 5 | 9.6% | 33.2 min | 47.7 min |
| Normal 2: with breaks | 64.2 D | 5 | 11.5% | 47.5 min | 48.4 min |
| Edge: all agents on break | 63.3 D | 1 (tie) | 7.3% | 76.6 min | 77.7 min |
| Edge: Critical burst | 55.1 F | 5 | 35.6% | 70.7 min | 88.1 min |
| Edge: starvation flood | 66.6 D | 5 | 12.1% | 30.5 min | 54.1 min |
| Edge: no agent has the skill | 89.9 B | 1 | 2.4% | 0.1 min | 20.6 min |
| Edge: quiet day | 91.1 A | 1 (tie) | 0.0% | 0.0 min | 0.0 min |
| Real Kaggle day | 66.9 D | 3 | 16.7% | 100.7 min | 230.1 min |

**Where it shines.** FIFO never starves anyone: its longest Low wait is short on every busy day (47.7 minutes on a steady day, against 176.7 for Strict Priority). It is the easiest rule to explain, and it ranks first on the day when one ticket needs a skill nobody has, because it simply serves everyone else in order.

**Where it fails.** It ignores urgency completely. Critical tickets queue behind old Low ones, so they wait 33.2 minutes on average on a steady day and 70.7 minutes in the Critical burst, where it breaches 35.6% of tickets and gets the only F in the whole test. On every busy day it scores a D.

**Use it when** every ticket really is equally important, the desk is quiet, or customers must see that nobody jumps the queue.
**Avoid it when** urgent tickets exist and the desk is busy, which is NimbusDesk's normal situation.

---

## Strict Priority: most urgent first

**Rule:** always serve the most urgent ticket (Critical, then High, Medium, Low); among equals, the oldest first.

| Day | Score | Rank (of 5) | SLA breach | Critical avg wait | Longest Low wait |
|---|---|:---:|---:|---:|---:|
| Normal 1: steady day | 93.1 A | 1 (tie) | 0.0% | 6.6 min | 176.7 min |
| Normal 2: with breaks | 91.1 A | 3 | 0.0% | 6.2 min | 285.6 min |
| Edge: all agents on break | 60.5 D | 3 (tie) | 2.4% | 35.3 min | 244.4 min |
| Edge: Critical burst | 69.5 D | 2 (tie) | 15.6% | 22.1 min | 209.1 min |
| Edge: starvation flood | 90.6 A | 2 (tie) | 0.0% | 4.2 min | 304.1 min |
| Edge: no agent has the skill | 89.2 B | 2 (tie) | 2.4% | 1.6 min | 43.8 min |
| Edge: quiet day | 91.1 A | 1 (tie) | 0.0% | 0.0 min | 0.0 min |
| Real Kaggle day | 63.3 D | 4 | 9.8% | 13.9 min | 558.2 min |

**Where it shines.** Critical tickets are served fast whenever an agent is free: 6.6 minutes on average on a steady day and 4.2 minutes in the starvation flood, with no SLA breaches on either normal day. It joint-tops the steady day (93.1 A) and needs only 3 agents to meet the staffing target.

**Where it fails.** Low tickets wait as long as anything more urgent keeps arriving: 304 minutes in the starvation flood and 558 minutes on the real Kaggle day, where it drops to 63.3, a D. On a steady day it behaves exactly like SLA / Earliest Deadline First, which is at least as good everywhere.

**Use it when** urgent work is rare and must always come first, and a long wait for low-priority tickets is acceptable.
**Avoid it when** traffic is heavy all day, or customers with low-priority tickets still expect an answer the same day.

---

## Priority with Aging: urgency plus waiting time

**Rule:** score every waiting ticket as urgency points (Critical 1000, High 300, Medium 100, Low 0) plus 2 points for every minute it has waited, and serve the highest score.

| Day | Score | Rank (of 5) | SLA breach | Critical avg wait | Longest Low wait |
|---|---|:---:|---:|---:|---:|
| Normal 1: steady day | 78.7 C | 4 | 3.8% | 14.8 min | 109.2 min |
| Normal 2: with breaks | 94.2 A | 1 | 0.0% | 6.3 min | 141.4 min |
| Edge: all agents on break | 63.3 D | 1 (tie) | 2.4% | 35.3 min | 127.7 min |
| Edge: Critical burst | 70.4 C | 1 | 15.6% | 22.1 min | 168.8 min |
| Edge: starvation flood | 92.6 A | 1 | 0.0% | 4.4 min | 180.1 min |
| Edge: no agent has the skill | 89.2 B | 2 (tie) | 2.4% | 1.6 min | 43.8 min |
| Edge: quiet day | 91.1 A | 1 (tie) | 0.0% | 0.0 min | 0.0 min |
| Real Kaggle day | 87.4 B | 1 | 8.6% | 5.9 min | 301.3 min |

**Where it shines.** It is the most consistent algorithm we tested: best or joint best on 6 of the 8 days, the highest average score (83.4), and the best result on the real Kaggle day (87.4 B, while Strict Priority gets a D). Urgent tickets still come first (5.9-minute Critical wait on the Kaggle day), yet old tickets keep climbing, so the longest Low wait in the starvation flood is 180 minutes instead of 304.

**Where it fails.** On the steady Normal 1 day it ranks 4th (78.7 C). Its different early choices leave all three agents on long tickets just as three Critical tickets arrive, so two of them breach their 15-minute SLA. It also has a setting to tune: the aging rate of 2 points per minute decides how fast old tickets rise.

**Use it when** you want one sensible default for unpredictable days, or when no customer should be forgotten. **This is our recommended default for NimbusDesk.**
**Avoid it when** the day is steady and only Critical response matters; then Strict Priority or SLA / EDF do slightly better.

---

## SLA / Earliest Deadline First: closest to missing its SLA first

**Rule:** give each ticket a deadline (arrival time + its SLA target) and serve the earliest deadline.

| Day | Score | Rank (of 5) | SLA breach | Critical avg wait | Longest Low wait |
|---|---|:---:|---:|---:|---:|
| Normal 1: steady day | 93.1 A | 1 (tie) | 0.0% | 6.6 min | 176.7 min |
| Normal 2: with breaks | 91.6 A | 2 | 0.0% | 6.2 min | 263.8 min |
| Edge: all agents on break | 60.5 D | 3 (tie) | 2.4% | 35.3 min | 244.4 min |
| Edge: Critical burst | 69.5 D | 2 (tie) | 15.6% | 22.1 min | 209.1 min |
| Edge: starvation flood | 90.6 A | 2 (tie) | 0.0% | 4.2 min | 304.1 min |
| Edge: no agent has the skill | 89.2 B | 2 (tie) | 2.4% | 1.6 min | 43.8 min |
| Edge: quiet day | 91.1 A | 1 (tie) | 0.0% | 0.0 min | 0.0 min |
| Real Kaggle day | 76.0 C | 2 | 3.5% | 8.3 min | 426.3 min |

**Where it shines.** It aims straight at the SLA targets: no breaches on either normal day or in the starvation flood, and the lowest breach rate of all five on the real Kaggle day (3.5%). It is never worse than Strict Priority, ranks second overall (82.7 average), and needs only 3 agents on a steady day.

**Where it fails.** On quiet or steady days it makes exactly the same choices as Strict Priority, because no ticket gets close to its deadline. It only steps in when a ticket is about to breach. A Low ticket with an 8-hour target can therefore wait 5 hours (starvation flood) or 7 hours (Kaggle day) without counting as a breach.

**Use it when** NimbusDesk has SLA commitments to customers and breach rate is the number it reports.
**Avoid it when** long waits for low-urgency customers matter even within the SLA; use Priority with Aging instead.

---

## Shortest Job First: quickest ticket first

**Rule:** serve the ticket with the shortest solving time.

| Day | Score | Rank (of 5) | SLA breach | Critical avg wait | Longest Low wait |
|---|---|:---:|---:|---:|---:|
| Normal 1: steady day | 86.1 B | 3 | 1.9% | 10.6 min | 38.0 min |
| Normal 2: with breaks | 69.6 D | 4 | 9.6% | 12.3 min | 53.0 min |
| Edge: all agents on break | 60.4 D | 5 | 4.9% | 28.1 min | 57.0 min |
| Edge: Critical burst | 69.3 D | 4 | 15.6% | 66.9 min | 90.4 min |
| Edge: starvation flood | 74.4 C | 4 | 17.2% | 26.8 min | 55.6 min |
| Edge: no agent has the skill | 89.2 B | 2 (tie) | 2.4% | 0.2 min | 45.8 min |
| Edge: quiet day | 91.1 A | 1 (tie) | 0.0% | 0.0 min | 0.0 min |
| Real Kaggle day | 61.9 D | 5 | 7.5% | 21.9 min | 587.6 min |

**Where it shines.** It clears tickets fast and keeps most customers' waits short: the lowest average wait on a steady day (18.9 minutes) and short longest Low waits on most days. On a steady day it scores a solid B (86.1).

**Where it fails.** It ignores urgency, so a long Critical ticket waits behind quick easy ones: 66.9 minutes on average in the Critical burst. Breaks hurt it most of all (86.1 on the steady day, 69.6 with breaks), and on the real Kaggle day one long Low ticket waited almost 10 hours (587.6 minutes). It also depends on knowing each ticket's solving time in advance, which a real desk can only estimate.

**Use it when** most tickets are similar in urgency, solving times are well known, and the goal is to clear as many tickets as possible.
**Avoid it when** urgent tickets can be long, which is common: a Critical bug often takes much longer than a how-to question.

---

## The takeaway

| Kind of day | Best choice |
|---|---|
| Steady, predictable day | Strict Priority or SLA / EDF (93.1 A) |
| Agents take breaks | Priority with Aging (94.2 A) |
| A flood of low-priority tickets | Priority with Aging (92.6 A) |
| A burst of Critical tickets | Priority with Aging (70.4 C); no algorithm does well, so add staff |
| Everyone on break, or a skill nobody has | No ordering fixes it; change the roster or train agents |
| Real, mixed traffic (Kaggle day) | Priority with Aging (87.4 B) |

No algorithm wins every day, and changing the score weights changes the winner too. That is why NimbusDesk should not pick an algorithm once and forget it: **set your priorities as weights, run your own traffic through the framework, and let the scores choose.** Re-run it whenever traffic, staffing or priorities change.

Want to try your own idea? The [plugin guide](plugin_guide.md) shows how to add a new algorithm in one Python file, and it will appear in every comparison automatically.
