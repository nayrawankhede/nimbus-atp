# Assumptions

These are the simplifications every simulation run relies on. They refine the initial list in the [requirements](01-nimbusdesk-queue-simulator-requirements.md) (section 8) with the rules settled in the [design](02-nimbusdesk-queue-simulator-design.md) (sections 5.3 and 6). Rule numbers such as R3 refer to the design document.

| ID | Assumption |
|----|-----------|
| A1 | **Urgency has four levels:** Critical, High, Medium and Low. |
| A2 | **Eight categories:** `how_to`, `account_access`, `performance`, `feature_request`, `bug`, `billing_problem`, `security_concern` and `other`, matching the Kaggle dataset. |
| A3 | **Time is in minutes**, stored as decimals and rounded to 0.1 min on import or generation (R1). |
| A4 | **Handle time is known and exact.** Each ticket takes exactly its `handle_time`, with no randomness during a run. Shortest Job First can see this value in advance, which flatters it (R9). |
| A5 | **One agent, one ticket.** An agent works on one ticket at a time, and a ticket is handled by one agent from start to finish. |
| A6 | **No preemption.** A ticket in progress is never interrupted. A break or log-off that falls due while an agent is busy starts when the ticket is finished and keeps its full length, so it also ends late (R3). |
| A7 | **Log-offs.** A log-off with an end time is a temporary absence. A blank end time means logged off for the rest of the shift. Breaks and log-offs are clipped to the agent's shift (R4). |
| A8 | **End of run.** The run's end time is the later of the last event and the last shift end, so every algorithm is measured over the same window. An agent still working at the end of their shift finishes that ticket, and the overtime does not count as available time (R5). |
| A9 | **Fixed roster.** The agents and their shifts are fixed for the day; only their availability changes. |
| A10 | **Tickets are never cancelled, merged or reassigned.** |
| A11 | **Unfinished tickets are censored, not dropped.** A ticket never picked up has a wait of "end of run minus arrival", which counts in every wait, starvation and fairness metric. It counts as an SLA breach once its deadline is at or before the end of the run (R6). |
| A12 | **Utilisation** is busy time ÷ (shift length − break and log-off time actually taken) (R7). |
| A13 | **Default SLA targets** (arrival to pickup): Critical 15 min, High 60 min, Medium 240 min, Low 480 min. They can be changed in the sidebar. |
| A14 | **Skill routing is on by default.** An agent only takes tickets in their skill categories. Turning it off lets every agent handle every category. |
| A15 | **Same-time events** are applied in a fixed order: completions, then break ends and shift starts, then break or log-off starts and shift ends, then arrivals. Free agents are then offered tickets in `agent_id` order, so every run is deterministic (R2). |
| A16 | **Kaggle days.** The dataset has no handle times, so they are generated per category with a fixed seed. The imported day covers 0–1440 minutes, staffed round the clock by staggered, overlapping shifts; the number of agents is an import setting (default 3) (R14). |
