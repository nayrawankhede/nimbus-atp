# NimbusDesk Queue Simulator — User Requirements

**Project:** ATP Final — Problem Statement 1 (NimbusDesk Customer Support Queue)
**Document status:** Draft v1.0
**Date:** 2026-12-05

---

## 1. Purpose

NimbusDesk's support team has a small, fixed roster of agents and a continuous stream of support tickets of different urgency and category. The team needs to decide **which ticket an agent should pick up next**.

Rather than building a single scheduler, we will build a **framework for simulating, visualising, comparing and rating different queueing algorithms** on the same ticket data. That lets us show with evidence, not opinion, why one algorithm fits NimbusDesk better than another.

## 2. Goals

| ID | Goal |
|----|------|
| G1 | Generate realistic test data (tickets and agent availability) and save it to Excel. |
| G2 | Load test data from Excel and run it through a queueing algorithm the user selects. |
| G3 | Show visually how tickets enter and sit in the queue, and how agents pick up and process them. |
| G4 | Let users write their own queueing algorithms in Python and plug them in without changing the framework. |
| G5 | Measure and rate each algorithm on performance and fitness for the job, and show the results on a small dashboard. |
| G6 | Support the course presentation: problem statement, assumptions, decomposition, algorithm justification, a demo of 2 normal cases and 1 edge case, and AI usage. |

## 3. Problem constraints (from the brief)

| ID | Constraint | How the simulator handles it |
|----|-----------|------------------------------|
| C1 | The number of support agents is small and fixed. | A fixed agent roster is defined in the test data (for example, 2–6 agents). |
| C2 | Tickets arrive over time, not all at once. | Each ticket has an arrival timestamp; the simulation is event-driven on a simulated clock. |
| C3 | Each ticket has a stated urgency and category. | Ticket fields `urgency` and `category` are required. |
| C4 | Agent availability changes over time (breaks, log-offs). | Agent schedule and break events are part of the test data. |

---

## 4. Functional Requirements

### 4.1 Test Data Generation

| ID | Requirement |
|----|-------------|
| FR-1.1 | The user can generate a synthetic test dataset from the UI. |
| FR-1.2 | Generation parameters can be set: number of tickets, simulation duration, number of agents, arrival rate and pattern (steady, bursty, peak hours), urgency mix (% Critical/High/Medium/Low), category mix, and a random seed for reproducibility. |
| FR-1.3 | Each generated ticket has at least: `ticket_id`, `arrival_time`, `urgency`, `category`, `estimated_handle_time`, and an optional `customer_tier` and `description`. |
| FR-1.4 | Each generated agent has at least: `agent_id`, `name`, `skills` (categories they can handle), `shift_start`, `shift_end`. |
| FR-1.5 | Agent availability events (breaks, log-offs, returns) are generated with: `agent_id`, `event_type`, `start_time`, `end_time`. |
| FR-1.6 | The generator offers **preset scenarios** for the demo, at least: **Normal 1** (steady mixed load), **Normal 2** (load with agent breaks), and **Edge cases** (such as all agents on break when a Critical arrives, a burst of Critical tickets, a flood of Low tickets that risks starvation, a ticket whose category no available agent can handle, and an empty queue). |
| FR-1.7 | The same seed and parameters always produce the same dataset. |

### 4.2 Excel Storage

| ID | Requirement |
|----|-------------|
| FR-2.1 | Generated data is saved as an Excel workbook (`.xlsx`). |
| FR-2.2 | The workbook has separate sheets: `Tickets`, `Agents`, `AgentEvents`, and `Config` (generation parameters and seed). |
| FR-2.3 | The user can load an existing Excel workbook (generated, or hand-edited/created by the user) to run a simulation. |
| FR-2.4 | Loaded data is validated: missing columns, wrong types, unknown urgency values, and agents referenced in events but not in the roster are reported with a clear message instead of a crash. |
| FR-2.5 | Simulation results (per-ticket outcome and metrics) can be exported to Excel. |

### 4.3 Simulation Engine

| ID | Requirement |
|----|-------------|
| FR-3.1 | The engine is a **discrete-event simulation** on a simulated clock: ticket arrivals, agent becoming free, agent break start/end, agent log-off/log-on. |
| FR-3.2 | When an agent becomes available and the queue is not empty, the engine asks the **selected algorithm** which ticket that agent should take next. |
| FR-3.3 | When a ticket arrives, the engine adds it to the queue through the selected algorithm. |
| FR-3.4 | Default behaviour: an agent who goes on break finishes the current ticket first (no preemption). Preemption is optional and configurable. |
| FR-3.5 | Skill-based routing: an agent can only take tickets whose category is in their skills (can be turned off so all agents handle all categories). |
| FR-3.6 | The engine records a full **event log** (timestamp, event type, ticket, agent, queue snapshot) that drives both the visualisation and the metrics. |
| FR-3.7 | Simulations are deterministic: the same data and algorithm always produce the same result. |
| FR-3.8 | Ties (same priority) are broken by arrival time (first come, first served) unless the algorithm defines otherwise. |

### 4.4 Pluggable Algorithm Framework

| ID | Requirement |
|----|-------------|
| FR-4.1 | Algorithms are Python classes implementing a common base interface (for example, `QueueAlgorithm`) with at least: `name`, `description`, `add_ticket(ticket, now)`, `next_ticket(agent, now)`, `queue_snapshot(now)`, and an optional `on_tick(now)` for algorithms whose priorities change over time (aging). |
| FR-4.2 | A user adds a new algorithm by **dropping a `.py` file into a `algorithms/` plugin folder**. No framework code changes are needed. |
| FR-4.3 | The framework **auto-discovers** plugins at startup (and on a "Reload algorithms" action) and lists them in the UI algorithm picker with their name and description. |
| FR-4.4 | Algorithms can declare configurable parameters (such as an aging rate or SLA targets) that appear as inputs in the UI. |
| FR-4.5 | A broken plugin (syntax error, missing method, exception at runtime) is reported clearly in the UI and does not crash the application or affect other algorithms. |
| FR-4.6 | A plugin template file and short developer guide are provided. |
| FR-4.7 | Built-in reference algorithms shipped with the framework, at minimum: **FIFO** (first come, first served), **Strict Priority** (urgency first, then arrival time; heap-based), **Priority with Aging** (score grows with waiting time to prevent starvation), **SLA / Earliest Deadline First** (each urgency has a response-time target, nearest deadline first), and **Shortest Job First** (shortest estimated handle time first). Optional: Weighted Round Robin across urgency levels, Multi-level Feedback Queue. |

### 4.5 Visualisation

| ID | Requirement |
|----|-------------|
| FR-5.1 | An animated view shows the **queue**: tickets as coloured cards (colour = urgency, label = ID/category) in their current order inside the queue. |
| FR-5.2 | The view shows **each agent** as a lane or desk with their status: Idle, Busy (with current ticket and progress), On Break, Logged Off. |
| FR-5.3 | The animation shows tickets **arriving** into the queue, **moving** from the queue to an agent, and **completing**. |
| FR-5.4 | Playback controls: Play, Pause, Step forward/back one event, Reset, speed control, and a timeline scrubber. |
| FR-5.5 | A live simulated clock and running counters (in queue, in progress, completed) are shown during playback. |
| FR-5.6 | A **timeline / Gantt chart** shows each agent's activity over the whole simulation (which ticket, when, breaks). |
| FR-5.7 | Clicking or hovering on a ticket shows its details (arrival, wait time, urgency, category, assigned agent). |

### 4.6 Metrics, Rating and Dashboard

| ID | Requirement |
|----|-------------|
| FR-6.1 | After each run, a **dashboard** shows the metrics for that algorithm. |
| FR-6.2 | **Performance metrics:** average and maximum wait time (overall and **per urgency level**), average turnaround time, throughput (tickets resolved per hour), agent utilisation (% busy per agent and overall), maximum and average queue length, and tickets left unresolved at the end. |
| FR-6.3 | **Fitness-for-the-job metrics:** SLA breach rate per urgency (such as Critical not picked up within 15 min), **starvation** (longest wait of any Low ticket, count of tickets waiting longer than a threshold), fairness (spread of wait times within the same urgency, e.g. Jain's fairness index), and urgency-weighted wait (Critical waits count more than Low). |
| FR-6.4 | **Computational cost:** algorithm decision time (average time per `next_ticket` call) and total run time. |
| FR-6.5 | An overall **Fitness Score (0–100)** combines the metrics with configurable weights (defaults favour Critical response and SLA compliance), and the algorithm gets a rating (for example ★ to ★★★★★ or A–F). |
| FR-6.6 | **Compare mode:** the user can run several algorithms on the same dataset and see a side-by-side comparison table and charts (such as wait time by urgency per algorithm), with a ranking by Fitness Score. |
| FR-6.7 | Dashboard charts include at least: wait-time distribution by urgency, queue length over time, and agent utilisation. |

### 4.7 User Workflow

1. **Generate** test data (or pick a preset scenario), then **save** it to Excel.
2. **Load** an Excel dataset.
3. **Pick** a queue algorithm from the list (built-in or plugin) and set its parameters.
4. **Run** the simulation.
5. **Watch** the animated playback of the queue and agents.
6. **Review** the metrics dashboard and Fitness Score.
7. Optionally **compare** several algorithms on the same dataset and **export** the results to Excel.

---

## 5. Non-Functional Requirements

| ID | Requirement |
|----|-------------|
| NFR-1 | **Language:** all algorithms, the simulation engine, data generation and metrics are written in Python (3.10+). |
| NFR-2 | **Ease of run:** the app starts with a single command (such as `streamlit run app.py`) after `pip install -r requirements.txt`. |
| NFR-3 | **Performance:** a dataset of up to ~1,000 tickets and 10 agents simulates in under a few seconds; the animation stays smooth. |
| NFR-4 | **Reproducibility:** results are deterministic for a given dataset, algorithm and parameters. |
| NFR-5 | **Robustness:** bad input files and faulty plugins produce clear error messages, not crashes. |
| NFR-6 | **Testability:** the engine, built-in algorithms and metrics have automated unit tests (pytest). |
| NFR-7 | **Separation of concerns:** the engine, algorithms, data I/O, metrics and UI live in separate modules so algorithms can be tested without the UI. |
| NFR-8 | **Documentation:** a README covers setup, usage, how to write a plugin, the data format, and the metric definitions. |
| NFR-9 | **Demo-ready:** each presentation scenario can be run in under a minute. |

---

## 6. Proposed Technology Stack

| Layer | Choice | Reason |
|-------|--------|--------|
| Simulation engine and algorithms | Pure Python (`heapq`, `dataclasses`) | Meets the Python requirement; easy to test; no heavy dependencies. |
| Data generation | `numpy` / `random` | Poisson arrivals, weighted urgency mixes, seeds for reproducibility. |
| Excel I/O | `pandas` + `openpyxl` | Standard, reliable read/write of multi-sheet `.xlsx` files. |
| App framework / UI | **Streamlit** | Python-only web UI; quick to build forms, pickers, tabs and dashboards; one-command start. |
| Queue/agent animation | **Custom HTML5 component** (SVG/Canvas + JavaScript, embedded in Streamlit) driven by the engine's event log as JSON | Streamlit alone can't do smooth item-by-item animation; an embedded HTML5 view gives smooth playback with play/pause/step/scrub controls while all logic stays in Python. |
| Charts and dashboard | **Plotly** | Interactive charts (hover, zoom), Gantt timelines, native Streamlit support. |
| Plugin loading | `importlib` + base-class discovery from `algorithms/` | Drop-in `.py` files, no framework changes. |
| Testing | `pytest` | Unit tests for engine, algorithms and metrics. |

**Alternative considered:** FastAPI backend with a separate HTML/JS frontend. It's more flexible, but it needs two codebases and more setup. Streamlit with an embedded HTML5 animation component keeps the project mostly in Python and is quicker to build and demo.

---

## 7. Proposed Project Structure

```
nimbusdesk/
├── app.py                  # Streamlit entry point (UI pages/tabs)
├── engine/
│   ├── models.py           # Ticket, Agent, Event dataclasses
│   ├── simulator.py        # Discrete-event simulation loop
│   └── event_log.py        # Event recording for playback & metrics
├── algorithms/             # PLUGIN FOLDER — drop new .py files here
│   ├── base.py             # QueueAlgorithm base class (interface)
│   ├── fifo.py
│   ├── strict_priority.py
│   ├── priority_aging.py
│   ├── sla_edf.py
│   ├── shortest_job_first.py
│   └── _template.py        # Copy-and-edit template for new algorithms
├── data/
│   ├── generator.py        # Synthetic data + preset scenarios
│   ├── excel_io.py         # Read/write/validate Excel workbooks
│   └── samples/            # Pre-generated demo workbooks
├── metrics/
│   ├── metrics.py          # Performance & fitness metrics
│   └── scoring.py          # Weighted Fitness Score & rating
├── ui/
│   ├── components/queue_view/  # HTML5/JS animation component
│   └── dashboard.py        # Plotly dashboard & comparison views
├── tests/
├── docs/                   # Assumptions, pseudocode/flowchart, plugin guide
├── requirements.txt
└── README.md
```

---

## 8. Assumptions (initial — to be confirmed)

| ID | Assumption |
|----|-----------|
| A1 | Urgency has 4 levels: **Critical, High, Medium, Low**. |
| A2 | Categories: for example **Outage, Technical, Billing, Account, General Question** (configurable). |
| A3 | Time is simulated in minutes over one working day by default. |
| A4 | Each ticket's handle time is known in advance from the data (estimated), and the actual handle time equals the estimate (no randomness during a run). |
| A5 | One agent works on one ticket at a time; a ticket is handled by one agent from start to finish. |
| A6 | Agents finish their current ticket before a break or log-off (no preemption by default). |
| A7 | The roster is fixed for the day; only availability changes. |
| A8 | Tickets are never cancelled, merged or reassigned (no duplicate-incident merging in v1). |
| A9 | Tickets still unresolved at the end of the simulation are reported, not discarded. |
| A10 | Default SLA response targets: Critical 15 min, High 1 h, Medium 4 h, Low 8 h (configurable). |

## 9. Out of Scope (v1)

- Real-time integration with an actual ticketing system (e.g. email or a help desk API).
- User accounts, authentication and multi-user use.
- Machine-learning-based urgency prediction or automatic categorisation.
- Merging duplicate tickets into a single incident.
- Customer communication and ticket escalation workflows.

## 10. Presentation Mapping (course evaluation criteria)

| Criterion | Where it comes from in this project |
|-----------|-------------------------------------|
| 1. Problem statement | Section 1 of this document, restated by the team. |
| 2. Assumptions | Section 8 (final list). |
| 3. Decomposition | `docs/` pseudocode and flowchart of the engine and algorithms, **written before coding**. |
| 4. Algorithm choice and justification | Compare mode: side-by-side metrics and Fitness Score ranking across algorithms. |
| 5. Demo (2 normal + 1 edge) | Preset scenarios **Normal 1**, **Normal 2**, and an **Edge case**, each saved as an Excel workbook. |
| 6. AI usage | Log kept by the team of where AI was used (requirements, code, tests, docs). |
