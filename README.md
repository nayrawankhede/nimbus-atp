# NimbusDesk: Starvation Flood Flowcharts

Group 12, Algorithmic Thinking and Programming. These flowcharts match the decomposition (slide 4) and the edge-case demo (slides 6 and 7) of our NimbusDesk queueing-simulation deck.

## 1. Starvation flood: what happens to a waiting Low ticket

A burst of urgent tickets arrives while Low tickets wait. Each time an agent is free, the plug-in algorithm picks the next ticket.

| Rule | How it picks | Longest Low wait |
|---|---|---|
| Strict Priority | Most urgent ticket first | 304 min (starvation) |
| Priority with Aging | Urgency points + 2 points per minute waited | 180 min |

"No starvation" is 15% of the 0-100 Fitness Score, and Priority with Aging scores best on this day. Figures are from the app (slides 6 and 7).

![Starvation flood flowchart](docs/starvation-flood.png)


## 2. Simulation engine: how one simulated day runs

Five parts: Ticket data, Simulation engine, **Queue algorithm** (the plug-in), Metrics and score, Dashboard.

![Simulation engine flowchart](docs/simulation-engine.png)


## Files

- `docs/*.png`, `docs/*.svg`: rendered images
- `docs/*.svg` are the editable sources; the PNGs are rendered from them
