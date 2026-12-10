# NimbusDesk: Flowcharts

Group 12, Algorithmic Thinking and Programming. These flowcharts match the decomposition (slide 4) and the edge-case demo (slides 6 and 7) of our NimbusDesk queueing-simulation deck.

## 1. Starvation flood: what happens to a waiting Low ticket

A burst of urgent tickets arrives while Low tickets wait. Each time an agent is free, the plug-in algorithm picks the next ticket.

| Rule | How it picks | Longest Low wait |
|---|---|---|
| Strict Priority | Most urgent ticket first | 304 min (starvation) |
| Priority with Aging | Urgency points + 2 points per minute waited | 180 min |

"No starvation" is 15% of the 0-100 Fitness Score, and Priority with Aging scores best on this day. Figures are from the app (slides 6 and 7).

![Starvation flood flowchart](starvation-flood.svg)

## 2. Simulation engine: how one simulated day runs

Five parts: Ticket data, Simulation engine, **Queue algorithm** (the plug-in), Metrics and score, Dashboard.

![Simulation engine flowchart](simulation-engine.svg)

## 3. The five built-in algorithms

One slide per algorithm. The pseudocode and Mermaid flowcharts behind them are in [`docs/algorithms/`](../algorithms/).

| Algorithm | Slide |
|---|---|
| FIFO | [1_FIFO.png](1_FIFO.png) |
| Strict Priority | [2_Strict_Priority.png](2_Strict_Priority.png) |
| Priority with Aging | [3_Priority_with_Aging.png](3_Priority_with_Aging.png) |
| SLA / Earliest Deadline First | [4_SLA_Earliest_Deadline_First.png](4_SLA_Earliest_Deadline_First.png) |
| Shortest Job First | [5_Shortest_Job_First.png](5_Shortest_Job_First.png) |

## Files

- `*.svg`: the two flowcharts above, editable sources
- `*.png`: the algorithm slides, exported from the deck
