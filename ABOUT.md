# About NimbusDesk Queueing Simulation

**Group 12:** Nayan Reddy · Rulon Menezes · Aryan Wankhede · Harshit Chhoker · Skandaj Shet

NimbusDesk Queueing Simulation is a tool that answers one practical question for a support team: **which ticket should a free agent pick up next?** Instead of guessing, it replays a working day of real or generated tickets, tests five different queueing algorithms on exactly the same day, scores each one against the team's own service goals, and shows the result as an animation, charts and a 0–100 score.

Our main finding is simple: **there is no holy grail algorithm.** Each algorithm wins on a different goal. The right choice depends on what the support team cares about most, so we built a framework that lets them set their priorities and see which algorithm wins.

---

## The problem

NimbusDesk is a small tech startup's customer-support team (a fictional company from our course brief). Tickets arrive all day, from quick "how do I…?" questions to urgent outages, but only a handful of agents are on duty. Every time an agent becomes free, someone has to decide which waiting ticket they take next. A bad choice leaves an outage waiting behind a simple question, or leaves a low-priority customer waiting for hours.

The brief gave us four constraints:

- The team is **small and fixed**.
- Tickets **arrive over time**, not all at the start of the day.
- Every ticket has an **urgency** and a **category**.
- Agents' **availability changes**: they go on breaks, log off and work shifts.

## The question we answer

> **Which queueing algorithm should NimbusDesk use to best meet its service criteria?**

"Best" is not obvious, so we defined it. We picked six service criteria, each scored 0–100, and combined them with weights NimbusDesk can change:

| Criterion | Default weight | Scores 100 when |
|---|---:|---|
| Critical response | 30% | Every Critical ticket is picked up within 15 minutes |
| SLA compliance | 25% | Every ticket is picked up within its target (Critical 15, High 60, Medium 240, Low 480 min) |
| No starvation | 15% | No Low ticket is left waiting for hours |
| Fairness | 10% | Tickets of the same urgency wait about the same time |
| Throughput | 10% | Every ticket is finished by the end of the day |
| Utilisation | 10% | Agents are busy about 85% of their time |

Together they give a **Fitness Score** from 0 to 100 and a grade from A to F.

---

## How it works

We split the problem into five parts. Only one of them, the algorithm, changes between runs, which keeps every comparison fair.

```
Ticket data  →  Simulation engine  →  Queue algorithm  →  Metrics & score  →  Dashboard
                                      (swappable plug-in)
```

1. **Ticket data.** A day of tickets and agents. It can come from our seeded generator, an Excel workbook, or a real day from a public Kaggle dataset of 100,000 IT support tickets.
2. **Simulation engine.** Replays the day event by event: tickets arrive, agents finish work, take breaks, start and end shifts. It jumps straight from one event to the next instead of ticking minute by minute, so it is fast and exact.
3. **Queue algorithm.** Whenever an agent is free and tickets are waiting, the engine asks the algorithm one question: *which ticket should this agent take?* This is the only decision being tested.
4. **Metrics & score.** When the day ends, we measure waits, SLA breaches, starvation, fairness, throughput and utilisation, then work out the Fitness Score.
5. **Dashboard.** An animated replay of the queue and the agents' desks, charts, a side-by-side comparison of algorithms, and a staffing analysis.

## The five algorithms

| Algorithm | Its rule | Good at | Watch out for |
|---|---|---|---|
| **FIFO** | Oldest ticket first | Simple, and fair by arrival time | Ignores urgency, so Criticals wait |
| **Strict Priority** | Most urgent ticket first | Critical tickets served fast | Low tickets can wait for hours |
| **Priority with Aging** | Urgency points + 2 points per minute waited | Urgent first, yet old tickets still rise | The aging rate needs tuning |
| **SLA / Earliest Deadline First** | Ticket closest to missing its SLA first | Aims straight at the SLA targets | Same as Strict Priority on quiet days |
| **Shortest Job First** | Quickest ticket first | Clears the most tickets | Ignores urgency; long jobs wait |

New algorithms are plain Python files. A team member copies the template, writes three short methods, clicks **Reload algorithms**, and the new algorithm is tested exactly like the built-in ones. See the [plugin guide](docs/plugin_guide.md).

---

## What we found

### 1. There is no holy grail algorithm

Each algorithm wins on a different goal:

| If NimbusDesk needs… | Choose… | Evidence |
|---|---|---|
| Critical tickets answered fastest | Strict Priority or SLA / EDF | Critical tickets wait **6.6 min** on average on a steady day, against 33.2 min with FIFO |
| No customer left waiting for hours | Priority with Aging | The longest Low wait drops from **304 to 180 min** on the "starvation flood" day |
| The shortest average wait | Shortest Job First | **18.9 min**, the lowest average wait of all five on a steady day |
| Nobody jumps the queue | FIFO | Every ticket is served in arrival order; the easiest rule to explain |

### 2. The winner changes with the day

Fitness Score with the default weights:

| Algorithm | Steady day | Day with breaks | Starvation flood | Real Kaggle day |
|---|---|---|---|---|
| Priority with Aging | 78.7 C | **94.2 A** | **92.6 A** | **87.4 B** |
| SLA / Earliest Deadline First | **93.1 A** | 91.6 A | 90.6 A | 76.0 C |
| Strict Priority | **93.1 A** | 91.1 A | 90.6 A | 63.3 D |
| Shortest Job First | 86.1 B | 69.6 D | 74.4 C | 61.9 D |
| FIFO | 64.2 D | 64.2 D | 66.6 D | 66.9 D |

Strict Priority tops the steady day but drops to a D on a real day of traffic. Priority with Aging is the strongest all-rounder: best on three of the four days, the highest average (88.2), and never below a C.

### 3. The winner changes with the weights

If NimbusDesk decides long waits matter more and raises the "No starvation" weight, the ranking moves. On the starvation flood, raising it from 15% to 30% drops Strict Priority and SLA/EDF from A to B, while Priority with Aging stays the only A. On a steady day, weighting starvation heavily enough makes Shortest Job First the winner.

### 4. Earliest Deadline First is Strict Priority with a safety net

On quiet days the two make exactly the same choices, because nothing gets close to its deadline. They only differ under pressure: on the day with breaks they choose differently for 14 tickets. On the starvation flood they tie again, because Low tickets have an 8-hour target and never get near it, even after waiting 5 hours. That is why "meets the SLA" and "no one waits too long" are separate criteria.

### 5. The right algorithm saves headcount

Our staffing sweep re-runs a steady day with 1, 2, 3… agents to find the smallest team that keeps every Critical within 15 minutes and breaches at most 5% of tickets. Strict Priority and SLA/EDF need **3 agents**; FIFO and Shortest Job First need **4**. The textbook Erlang C formula says **7**, because it ignores priorities, breaks and the quiet parts of the day.

### Our recommendation

**Priority with Aging** as the default, with SLA / Earliest Deadline First a close second. And because the answer depends on the day and on NimbusDesk's priorities: **set your priorities, run your own traffic, and let the framework pick the winner.** Re-run it whenever traffic, staffing or priorities change.

---

## What we assumed, and what we left out

To make the problem solvable in the time we had, we simplified a few things:

- **Time in minutes.** We replay one working day, with every time in minutes.
- **Handle time is known.** Each ticket takes a fixed number of minutes, based on its category. Only Shortest Job First uses this, which flatters it a little.
- **One ticket at a time.** An agent finishes a ticket before the next, even if a break is due.
- **Skills matter.** Agents only take tickets in their skill areas (this can be switched off).
- **Planned roster.** Shifts, breaks and log-offs are known in advance.

We left out customers giving up or cancelling, re-opened or duplicate tickets, agents working at different speeds, and running as a live system. We test on simulated days.

---

## How we built it

We did not "vibe code" this project. We followed a proper AI software development life cycle using Claude Code (Anthropic's Claude):

1. **Requirements**, agreed in writing ([docs/01](docs/01-nimbusdesk-queue-simulator-requirements.md))
2. **Design spec**, reviewed and approved ([docs/02](docs/02-nimbusdesk-queue-simulator-design.md))
3. **Plan**, broken into 17 small tasks ([docs/03](docs/03-nimbusdesk-queue-simulator-plan.md))
4. **Build**, one task at a time
5. **Review**, after every task
6. **Test and ship**, with all 211 automated tests passing

AI wrote most of the code, tests and documentation, and helped us brainstorm. We decided the problem framing and assumptions, chose the service criteria and their weights, chose the data and test days, and approved every step. We checked the work with 211 automated tests, golden baselines that lock every algorithm's score on our sample days, a review after every build step, and by checking every reported number in the running app.

**Tech stack:** Python, Streamlit (the app), Plotly (charts), an HTML5/JavaScript animated player, pandas and openpyxl (Excel), NumPy (data generation), pytest (tests). It runs fully offline on a laptop.

---

## Project at a glance

| | |
|---|---|
| Course | ATP project, Problem 1: NimbusDesk Customer Support Queue |
| Team | Group 12 |
| Algorithms | 5 built-in, plus a plug-in template for more |
| Test days | 2 normal days, 5 edge cases, 1 real Kaggle day |
| Automated tests | 211 |
| Data | Generated, Excel, or a real day from 100,000 Kaggle tickets |
| Runs on | Any laptop with Python 3.9+, fully offline |

## Learn more

- [README](README.md): how to install and use the app, every feature, data formats and metrics
- [Results summary](docs/results_summary.md): every algorithm on every sample day
- [Algorithm guide](docs/algorithm_guide.md): when to use each algorithm
- [Assumptions](docs/assumptions.md): what every simulation run takes as given
- [Algorithm pseudocode and flowcharts](docs/algorithms/)
- [Plugin guide](docs/plugin_guide.md): write your own algorithm

## Credits

- **Data:** "Synthetic IT Support Tickets" by Muhammad Ahsan, Kaggle, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Built by** Group 12, with Claude (Anthropic) as an AI coding partner.
