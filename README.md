# NimbusDesk Queue Simulator

NimbusDesk is a Streamlit app for testing how a customer-support desk should order its ticket queue.

The scenario is a small support team with a few fixed agents. Tickets arrive over the day, each with an **urgency** (Critical, High, Medium, Low) and a **category** (billing, bug, security, …). Agents have skills, shifts, breaks and log-offs. When an agent becomes free, a **queue algorithm** decides which waiting ticket they take next.

The app simulates a whole working day for any algorithm you choose. It animates the queue and the agents, then measures how well the algorithm did. It can also compare algorithms side by side and work out how many agents the desk needs.

---

## Contents

- [Features](#features)
- [Quick start](#quick-start)
- [A five-minute demo walkthrough](#a-five-minute-demo-walkthrough)
- [Using the app](#using-the-app)
  - [Sidebar](#sidebar)
  - [Data tab](#data-tab)
  - [Simulate tab](#simulate-tab)
  - [Compare tab](#compare-tab)
  - [Staffing tab](#staffing-tab)
  - [Themes](#themes)
- [Demo presets and sample workbooks](#demo-presets-and-sample-workbooks)
- [Generating data](#generating-data)
- [Importing a Kaggle day](#importing-a-kaggle-day)
- [Excel workbook format](#excel-workbook-format)
- [Built-in algorithms](#built-in-algorithms)
- [Writing your own algorithm](#writing-your-own-algorithm)
- [Simulation rules](#simulation-rules)
- [Metrics and the Fitness Score](#metrics-and-the-fitness-score)
- [Staffing sweep and Erlang C](#staffing-sweep-and-erlang-c)
- [Results at a glance](#results-at-a-glance)
- [Project structure](#project-structure)
- [Running the tests](#running-the-tests)
- [Troubleshooting](#troubleshooting)
- [Documentation](#documentation)
- [Credits](#credits)

---

## Features

**Simulation**
- Discrete-event simulation of a support day on a minute-based clock. It is deterministic: the same data and algorithm always give the same result.
- Agents have skills (skill routing on or off), shifts, breaks and log-offs.
- No preemption: a break that is due while an agent is busy starts after the current ticket.
- Unfinished tickets are reported, never silently dropped.

**Algorithms**
- Five built-in queue algorithms: FIFO, Strict Priority, Priority with Aging, SLA / Earliest Deadline First, and Shortest Job First.
- A **plugin system**: drop a Python file into `algorithms/` and click **Reload algorithms**. No changes to the app are needed.
- Algorithms can declare tunable parameters (for example the aging rate), and the app shows them as inputs.
- An automatic **plugin contract test** checks every algorithm file. A broken plugin is reported in the sidebar and never crashes the app.

**Test data**
- Seven built-in **demo presets**: two normal days and five edge cases.
- Eight committed **sample workbooks**, one click each.
- A **data generator** with options for ticket count, day length, agents, arrival pattern, urgency and category mix, breaks, partial skills and seed.
- **Kaggle import**: any single day from the public "Synthetic IT Support Tickets" dataset (100,000 tickets), adapted into a simulation.
- **Excel import and export** with full validation. Errors are listed instead of crashing the app.

**Visualisation**
- An **animated queue player**: tickets arrive in the queue as cards coloured by urgency and move to agent desks.
- The player shows desk states (idle, busy, on break, logged off, off shift), a live clock, counters, a progress bar per ticket and a "Done" tray.
- Player controls: play/pause, step forward/back, reset, speed (1–60 simulated minutes per second), a timeline slider and keyboard shortcuts.
- Hovering over a ticket shows its details. Tickets that breached their SLA are marked.
- Dashboard charts: wait by urgency (box plot), queue length over time, utilisation per agent, an agent timeline (Gantt) and fitness sub-scores.
- Four colour themes, Light, Tokyo Night, Night Owl and SynthWave '84, applied to the app, the charts and the player.

**Evaluation**
- Performance metrics:
  - waits (average and maximum, overall and per urgency);
  - turnaround, throughput and utilisation;
  - queue length and unfinished tickets;
  - SLA breach rate;
  - starvation and fairness (Jain's index);
  - decision cost.
- A **Fitness Score from 0 to 100 with an A–F grade**, built from six weighted sub-scores. The weights can be changed in the sidebar.
- **Compare mode**: run several algorithms on the same day and rank them.
- **Staffing sweep**: re-run the day with 1 … N agents and find the smallest team that meets the SLA target.
- An **Erlang C** queueing-theory estimate shown next to the sweep result as a cross-check.

**Engineering**
- Runs fully offline, with no CDN calls and no telemetry.
- 211 automated tests, including golden baselines that lock every algorithm's score on the sample workbooks.

---

## Quick start

**Requirements:** Python 3.9 or newer, and macOS, Linux or Windows.

```bash
git clone https://github.com/nayrawankhede/nimbus-atp.git
cd nimbus-atp
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-lock.txt # exact tested versions (or requirements.txt for ranges)
streamlit run app.py
```

The app opens at **http://localhost:8501**. If that port is busy, Streamlit picks the next free one (8502, …) and prints it in the terminal.

To stop the app, press **Ctrl+C** in the terminal.

> The Kaggle dataset (34 MB) is included in the repository, so the Kaggle import works straight after cloning.

---

## A five-minute demo walkthrough

1. **Data tab** → under *1. Demo presets*, pick **Normal 1 — steady load** and click **Load preset**. A green banner confirms "52 tickets, 3 agents".
2. **Simulate tab** → choose **FIFO** and click **Run**.
   - Press ▶ in the player and watch tickets arrive and agents pick them up.
   - Step back with ◀, or drag the timeline slider.
   - Scroll down to the score (FIFO gets a **D**), the metric tables and the charts.
3. Still on **Simulate**, switch to **Strict Priority** and click **Run**. The grade jumps to **A**, and Critical tickets wait about 7 minutes instead of 33.
4. **Data tab** → load the preset **Edge — starvation flood**.
5. **Compare tab** → keep all five algorithms selected and click **Run comparison**.
   - Strict Priority leaves a Low ticket waiting about 304 minutes.
   - Priority with Aging cuts that to about 180 minutes and scores best.
6. **Data tab** → load **Normal 1** again.
7. **Staffing tab** → click **Run sweep**. Strict Priority and SLA/EDF need **3** agents and FIFO needs **4**. The Erlang C box shows the theoretical estimate (7) for comparison.
8. In the sidebar, try the **Theme** picker. **Tokyo Night** works well on a projector.

---

## Using the app

The app has a **sidebar** for settings and four tabs: **Data → Simulate → Compare → Staffing**. Load data first. The other tabs show "Load or generate a dataset in the Data tab first" until you do.

### Sidebar

| Control | What it does |
|---|---|
| **Theme** | Colour theme for the app, the charts and the queue player (see [Themes](#themes)). |
| **Reload algorithms** | Re-scans `algorithms/` to pick up new or edited plugin files. New algorithms are added to the Compare and Staffing selections; your other choices are kept. Plugin errors are shown in red under the button. |
| **Skill routing** | On (default): an agent only takes tickets in their skill categories. Off: every agent can handle every category. |
| **SLA targets (min to pickup)** | The maximum acceptable wait from arrival to pickup, per urgency. Defaults: Critical 15, High 60, Medium 240, Low 480. |
| **Score weights** | Six sliders (0–1) for the Fitness Score's sub-scores. They are normalised by their sum, so only the ratios matter. |
| **Staffing target → Max SLA breach %** | The breach rate the staffing sweep must stay under (default 5%). |

When you load a workbook whose `Config` sheet includes SLA targets, weights, skill routing or a breach target, the sidebar takes those values.

### Data tab

There are four ways to get a dataset. Whichever you use becomes the **current dataset**.

**1. Demo presets.** Pick a preset from the list and click **Load preset**. Under it, every workbook in `data/samples/` has its own **Load** button. See [Demo presets and sample workbooks](#demo-presets-and-sample-workbooks).

**2. Generate.** Fill in the form and click **Generate**. See [Generating data](#generating-data) for every option.

**3. Import a Kaggle day.** Pick a **Day** (it defaults to a typical day) and a number of **Agents**, then click **Import**. The caption shows how many tickets that day has. If the Kaggle CSV is missing, this section shows a "CSV not found" note instead.

**4. Upload a workbook.** Choose an `.xlsx` file and click **Load uploaded workbook**. The file is validated: errors stop the load and are listed, and warnings are shown but the data loads. See [Excel workbook format](#excel-workbook-format).

**Current dataset.** Below the four sources you see:
- a summary of the current dataset;
- expandable previews of its four sheets: Tickets, Agents, AgentEvents and Config;
- **Download as Excel**, which saves the dataset in the same workbook format, so a generated day can be edited in Excel and uploaded again.

### Simulate tab

1. Choose an **Algorithm**. Its description appears under the dropdown.
2. Adjust its **parameters**, if it has any. For example, Priority with Aging has an *aging rate*.
3. Click **Run**.

The results appear below, in this order.

**Queue player.** An animated replay of the run:
- **Header:** the algorithm name, a simulated clock (HH:MM), and counters for *Waiting*, *In progress* and *Done*.
- **Queue panel:** waiting tickets as cards in the order the algorithm would serve them. Colours are Critical red, High orange, Medium blue and Low grey. When the queue holds more than the panel shows (up to 30 cards), the rest appear as "+N more".
- **Agent desks:** one per agent, with a status label (*Idle*, *Busy*, *Break*, *Logged off*, *Off shift*), the current ticket, a progress bar and the time left.
- **Done tray:** a running count of completed tickets out of the total.
- **SLA badge:** a card with a red ring and an "SLA" tag has waited past its urgency's SLA.
- **Tooltip:** hover over any card to see its ticket ID, urgency, category, arrival, wait, agent and breach status.
- **Controls:**

  | Button | Key | Action |
  |---|---|---|
  | ⏮ | Home | Reset to the start |
  | ◀ | ← | Step back one event |
  | ▶ / ⏸ | Space | Play / pause |
  | ▶\| | → | Step forward one event |
  | speed menu | | 1, 5, 15, 30 or 60 simulated minutes per second |
  | slider | | Jump to any point in the run |

  The line next to the slider describes the current event, for example "00:14 Agent 2 picks up T002". At speeds above 30 min/s, card animation switches off ("motion off") to keep playback smooth.

**Headline metrics.** Score / Grade, Avg wait, Critical avg wait, SLA breach %, Utilisation and Unfinished.

**Metric tables:**
- *Performance*: averages, maximums, turnaround, throughput, utilisation, queue length and tickets never started.
- *Per urgency*: count, average and maximum wait, breach rate and Jain fairness for each urgency.
- *Fitness and cost*: max Low wait, tickets over 240 min, urgency-weighted wait, average decision time and run time.

**Charts:**
- fitness sub-scores;
- wait by urgency (box plot);
- queue length over time;
- utilisation by agent, with an 85% target line;
- agent timeline: a Gantt chart of busy periods coloured by urgency, with breaks hatched.

Results are kept until you change the dataset. Running again replaces them.

### Compare tab

1. Select the **Algorithms** to compare. All are selected by default, and each one's current parameters are listed.
2. Click **Run comparison**.

The output is:
- a **ranking table** (Score, Grade, Avg wait, Critical avg wait, Max Low wait, SLA breach %, Utilisation %, Unfinished, Avg decision ms), sorted by score with the winner highlighted;
- a grouped bar chart of **average wait by urgency** per algorithm;
- a **score card** per algorithm.

If you change a sidebar setting or a parameter after running, a warning says the comparison is out of date (the staffing target alone does not, since it does not change these results). Press **Run comparison** again to refresh it. An algorithm that crashes is reported separately and left out of the ranking.

### Staffing tab

This tab answers: **"How many agents does this day need?"**

1. Select the **Algorithms** to test.
2. Set **Max agents** (2–10, default 8).
3. Click **Run sweep**.

The sweep re-runs the day with 1, 2, … N agents for each algorithm. The output is:
- a three-panel chart of **SLA breach rate**, **average wait** and **utilisation** against the number of agents. A ★ marks each algorithm's smallest sufficient team, and a dashed line marks the breach target.
- a line per algorithm: "*Strict Priority needs 3 agents*", or the best result found when the target can't be met.
- the **Erlang C estimate (theory)**, showing the peak arrivals per hour, the mean handle time, the target and the number of agents Erlang C recommends.

If you change a setting, the algorithms or Max agents after running, a warning says the sweep is out of date.

See [Staffing sweep and Erlang C](#staffing-sweep-and-erlang-c) for the exact rules.

### Themes

Use the **Theme** picker at the top of the sidebar.

| Theme | Look |
|---|---|
| **Light** | Streamlit's default light look (default) |
| **Tokyo Night** | Deep navy with soft blue, orange and pink accents |
| **Night Owl** | Dark ocean blue with high-contrast text |
| **SynthWave '84** | Retro purple with neon cyan, orange and pink |

- The theme applies to everything: widgets, tables, every chart and the queue player. In all three dark themes, text and ticket-card text meet the WCAG 4.5:1 contrast ratio.
- The choice is saved in the URL. A link like `http://localhost:8501/?theme=tokyo-night` opens the app in that theme. The values are `light`, `tokyo-night`, `night-owl` and `synthwave-84`.
- The theme is shared by every browser tab connected to the same running app. Picking a theme in one tab applies it to the others on their next action.

---

## Demo presets and sample workbooks

Each preset is built in code and is also saved as a committed workbook in `data/samples/`.

| Preset (Data tab) | Workbook | Scenario | What it shows |
|---|---|---|---|
| Normal 1 — steady load | `normal_1.xlsx` | 52 tickets, 3 agents, no breaks | Baseline busy day: urgency-aware algorithms clearly beat FIFO |
| Normal 2 — with breaks | `normal_2.xlsx` | Same load, two staggered 15-min breaks per agent | How breaks hurt each algorithm (Shortest Job First most) |
| Edge — all agents on break | `edge_all_on_break.xlsx` | Critical `TC01` arrives at minute 120 while every agent is on break (110–140) | A problem no ordering can fix |
| Edge — Critical burst | `edge_critical_burst.xlsx` | A backlog of long Low/Medium tickets, then 8 Criticals arrive one minute apart | No preemption: Criticals wait behind work already in progress |
| Edge — starvation flood | `edge_starvation.xlsx` | A flood of Low tickets, then a steady stream of High and Critical on 2 agents | Strict Priority starves Low tickets; aging bounds the wait |
| Edge — no agent has the skill | `edge_no_skill.xlsx` | A `security_concern` ticket no agent can handle | Unserved tickets are reported, not lost |
| Edge — quiet day | `edge_quiet.xlsx` | Only 5 tickets | Every algorithm behaves the same when there is no queue |
| — | `kaggle_typical_day.xlsx` | The typical Kaggle day (2022-01-30), 3 agents | Real-looking traffic over a 24-hour day |

To rebuild the workbooks and the golden test baselines after changing a preset, run this from the project root (safe to re-run):

```bash
.venv/bin/python -m scripts.build_samples
```

---

## Generating data

The **Generate** form on the Data tab creates a random but reproducible day.

| Field | Default | Meaning |
|---|---|---|
| Tickets | 60 | Number of tickets (0–5000) |
| Day length (min) | 480 | Length of the simulated day; agents' shifts cover it |
| Agents | 3 | Number of agents (0–50) |
| Arrival pattern | steady | **steady**: uniform over the first 90% of the day. **peak**: two rush hours around 25% and 65% of the day. **bursty**: four tight bursts. |
| Urgency mix | 5 / 20 / 35 / 40 | Relative weights for Critical / High / Medium / Low |
| Category mix | all equal | Relative weights for the eight categories |
| Breaks per agent | 0 | Number of breaks, staggered so agents don't all leave at once |
| Break length (min) | 15 | Length of each break |
| Seed | 42 | Random seed; the same seed gives the same day |
| Partial skills | off | When on, each agent handles 5 of the 8 categories instead of all of them |

Handle times are drawn per category from a log-normal distribution:

| Category | Mean (min) | Category | Mean (min) |
|---|---:|---|---:|
| `how_to` | 10 | `bug` | 45 |
| `account_access` | 15 | `billing_problem` | 20 |
| `performance` | 35 | `security_concern` | 30 |
| `feature_request` | 12 | `other` | 15 |

Each draw is clipped to the range 2 min to 3 × the mean.

---

## Importing a Kaggle day

The dataset is included in the repository at `data/raw/kaggle_it_support_tickets/synthetic_it_support_tickets.csv` (34 MB, 100,000 tickets), so no download is needed.

If the file is missing (for example in a copy made without it), download it again:

```bash
curl -L -o archive.zip https://www.kaggle.com/api/v1/datasets/download/ahsanneural/synthetic-it-support-tickets
mkdir -p data/raw/kaggle_it_support_tickets
unzip archive.zip -d data/raw/kaggle_it_support_tickets/
rm archive.zip
```

The app expects `data/raw/kaggle_it_support_tickets/synthetic_it_support_tickets.csv`. It only reads the file and never modifies it. When it imports one day:

- `created_at` → `arrival_time`, in minutes since midnight (the day runs 0–1440).
- `priority` low / medium / high / urgent → Low / Medium / High / Critical.
- `issue_type` → `category`.
- `handle_time` is synthesised per category with a fixed seed, because the dataset has none.
- Agents are generated with staggered 8-hour shifts round the clock. The number of agents is the import setting (default 3).

The **Day** picker defaults to a *typical day*: the earliest date whose ticket count is closest to the median, about 68 tickets (2022-01-30).

---

## Excel workbook format

A workbook has four sheets. Times are minutes from the start of the simulated day. Excel time cells (including 24:00 and later) and `HH:MM` text are also accepted.

| Sheet | Column | Required | Meaning |
|---|---|:---:|---|
| `Tickets` | `ticket_id` | yes | Unique ID |
| | `arrival_time` | yes | Minutes from the start of the day |
| | `urgency` | yes | `Critical`, `High`, `Medium` or `Low` |
| | `category` | yes | `how_to`, `account_access`, `performance`, `feature_request`, `bug`, `billing_problem`, `security_concern` or `other` |
| | `handle_time` | yes | Minutes of agent work |
| | `source` | no | `generated` or `kaggle` |
| | `description` | no | Free text |
| `Agents` | `agent_id` | yes | Unique ID; free agents are offered tickets in this order |
| | `name` | yes | Display name |
| | `skills` | yes | Comma-separated categories, or `*` for all |
| | `shift_start`, `shift_end` | yes | Minutes |
| `AgentEvents` | `agent_id` | yes | Must name an agent in `Agents` |
| | `event_type` | yes | `break` or `logoff` |
| | `start_time` | yes | Minutes |
| | `end_time` | no | Minutes. A blank `logoff` end means logged off for the rest of the shift |
| `Config` | `key`, `value` | no | Generation parameters, seed and source. Optional run settings: `sla` and `weights` (JSON objects), `skill_routing`, `max_breach` |

Validation lists, instead of crashing:
- missing sheets or columns;
- wrong types;
- unknown urgencies or categories;
- duplicate IDs;
- events for unknown agents;
- negative times.

It also warns (and still loads) about overlapping events, events outside a shift, skills that are not a known category (a typo such as `billing`), and categories no agent can handle.

The easiest way to make a valid workbook is to generate a day, click **Download as Excel**, edit it, and upload it again.

---

## Built-in algorithms

Each algorithm has pseudocode and a flowchart in [`docs/algorithms/`](docs/algorithms/).

| Algorithm | Picks next | Strength | Weakness |
|---|---|---|---|
| [FIFO](docs/algorithms/fifo.md) | The oldest ticket | Simple and fair by arrival; Low tickets never starve | Ignores urgency, so Criticals wait behind everything |
| [Strict Priority](docs/algorithms/strict_priority.md) | Highest urgency, then oldest | Criticals served fast | Low tickets can starve on busy days |
| [Priority with Aging](docs/algorithms/priority_aging.md) | Highest *urgency weight + minutes waiting × aging rate* | Urgent first, but old tickets eventually rise | Needs tuning (`aging_rate`, default 2.0) |
| [SLA / Earliest Deadline First](docs/algorithms/sla_edf.md) | Earliest deadline (arrival + SLA for its urgency) | Directly targets SLA compliance | Can still starve Low tickets, whose deadlines are far off |
| [Shortest Job First](docs/algorithms/shortest_job_first.md) | Shortest `handle_time` | High throughput, short average waits | Sees the exact handle time in advance (flattering), and ignores urgency |

All five respect skill routing. Ties are broken by arrival time, then `ticket_id`.

---

## Writing your own algorithm

Custom algorithms are plain Python files in `algorithms/`:

1. Copy `algorithms/_template.py` to a new file whose name doesn't start with `_`, for example `algorithms/my_algo.py`.
2. Rename the class and give it a unique `name` and a `description`.
3. Fill in the three methods marked `TODO`:
   - `add_ticket(ticket, now)`: a ticket has arrived; store it.
   - `next_ticket(agent, now)`: an agent is free; return a waiting ticket the agent can handle, or `None`.
   - `queue_snapshot(now)`: the waiting tickets in your serving order (the player displays this).
4. Optional: declare tunable `params` (`ParamSpec`) to make the app show input fields for them.
5. Click **Reload algorithms** in the sidebar. The algorithm appears in every tab.
6. Run the tests. `tests/test_plugin_contract.py` checks every file in `algorithms/` automatically:

   ```bash
   .venv/bin/python -m pytest tests/test_plugin_contract.py
   ```

If your algorithm is a fixed sort key ("smallest X first"), subclass `HeapQueueAlgorithm` and write only `_key(ticket)`.

The step-by-step guide, with a worked example, is [docs/plugin_guide.md](docs/plugin_guide.md). The flowchart skeleton for documenting your algorithm is [docs/algorithms/_flowchart_template.md](docs/algorithms/_flowchart_template.md).

---

## Simulation rules

Every algorithm is judged under the same rules:

- **Time** is in minutes, from the start of the simulated day.
- **One agent, one ticket at a time.** A ticket takes exactly its `handle_time`.
- **No preemption.** A ticket in progress is never interrupted. A break that is due while an agent is busy starts once the ticket is finished, and keeps its full length.
- **Log-offs:** a `logoff` with an end time is a temporary absence. A blank end time means off for the rest of the shift.
- **Skill routing** (on by default): agents only receive tickets in their skill categories.
- **Determinism:**
  - When several events happen at the same moment, they are applied in this order: completions, then break ends and shift starts, then break and log-off starts and shift ends, then arrivals.
  - Free agents are then offered tickets in `agent_id` order.
- **End of run:** the later of the last event and the last shift end, so every algorithm is measured over the same window.
- **Tickets are never cancelled.** A ticket that is never picked up stays in the results as unfinished, with a *censored* wait (end of run minus arrival).

The full list is in the design document: [docs/02-nimbusdesk-queue-simulator-design.md](docs/02-nimbusdesk-queue-simulator-design.md), sections 5.3 and 6.

---

## Metrics and the Fitness Score

**Wait** is the time from arrival to pickup. Unfinished tickets use their censored wait, so they count against an algorithm and never in its favour.

| Metric | Definition |
|---|---|
| Average / max wait | Over all tickets, and per urgency |
| Turnaround | Arrival to completion, for completed tickets |
| Throughput | Completed tickets per hour, from the first arrival to the end of the run |
| Utilisation | Busy time ÷ (shift length − break and log-off time actually taken), per agent and overall |
| Queue length | Maximum and time-weighted average |
| Unfinished | Tickets not completed by the end of the run |
| SLA breach rate | Share of tickets whose wait exceeds their urgency's SLA. An unstarted ticket counts only once its deadline has passed |
| Starvation | Longest Low wait, and the number of tickets that waited over 240 min |
| Fairness | Jain's index of waits within each urgency, (Σw)² / (n·Σw²); 1 means perfectly even |
| Urgency-weighted wait | Average wait weighted Critical 8, High 4, Medium 2, Low 1 |
| Cost | Average time per `next_ticket` call, and total run time |

The **Fitness Score (0–100)** is a weighted average of six sub-scores, each scored 0–100:

| Sub-score | Default weight | Scores 100 when |
|---|---:|---|
| Critical response | 0.30 | Every Critical ticket is picked up within its SLA |
| SLA compliance | 0.25 | No ticket breaches its SLA |
| Starvation | 0.15 | The longest Low wait is 0 (falls linearly to 0 at twice the Low SLA) |
| Fairness | 0.10 | Waits are perfectly even within each urgency |
| Throughput | 0.10 | Every ticket is completed |
| Utilisation | 0.10 | Agents are at least 85% utilised |

**Grades:** A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 60, otherwise F.

---

## Staffing sweep and Erlang C

**The sweep:**
- It re-runs the current day with 1 … N agents for each chosen algorithm.
- The sweep agents handle every category, cover the dataset's shift window and copy its break pattern. So the sweep tests **team size**, not skill mix.
- **"Enough agents"** means both of these hold:
  - every Critical ticket is picked up within the Critical SLA;
  - at most the sidebar's *Max SLA breach %* (default 5%) of all tickets breach.
- The app reports the smallest such team per algorithm, or the best team size found if none meets the target.

**Erlang C** is a theoretical cross-check:
- It treats the desk as an M/M/c queue at the **peak-hour arrival rate** and the mean handle time.
- It finds the smallest number of agents with at least 80% of tickets waiting no longer than the Critical SLA.
- It ignores priorities and breaks and applies the peak rate to the whole day, so it usually recommends **more** agents than the simulation. On Normal 1 it says 7, against 3 in the simulation. That gap is a useful talking point: priority ordering lets a smaller team meet the target.

---

## Results at a glance

These are the default settings on the committed samples. The full table is in [docs/results_summary.md](docs/results_summary.md).

| Sample | FIFO | Strict Priority | Priority with Aging | SLA / EDF | Shortest Job First |
|---|:---:|:---:|:---:|:---:|:---:|
| Normal 1 | 64.2 D | 93.1 A | 78.7 C | 93.1 A | 86.1 B |
| Normal 2 | 64.2 D | 91.1 A | **94.2 A** | 91.6 A | 69.6 D |
| Starvation flood | 66.6 D | 90.6 A | **92.6 A** | 90.6 A | 74.4 C |
| Kaggle typical day | 66.9 D | 63.3 D | **87.4 B** | 76.0 C | 61.9 D |

- **Strict Priority starves Low tickets, and aging fixes it.** On the starvation flood the longest Low wait is 304 min under Strict Priority, against 180 min under Priority with Aging.
- **Ordering saves headcount.** On Normal 1, Strict Priority and SLA/EDF meet the target with 3 agents, while FIFO and Shortest Job First need 4.
- **Some problems need staff, not ordering.** When all agents are on break, every algorithm gets a D.

---

## Project structure

```
nimbus-atp/
├── app.py                     Streamlit app: sidebar and the Data/Simulate/Compare/Staffing tabs
├── engine/
│   ├── models.py              Ticket, Agent, AgentEvent, Dataset, SimSettings, default SLAs
│   ├── simulator.py           Discrete-event engine: simulate(dataset, algorithm, settings)
│   └── event_log.py           Event types and SimResult (single source for player and metrics)
├── algorithms/
│   ├── base.py                QueueAlgorithm interface, HeapQueueAlgorithm helper, ParamSpec
│   ├── registry.py            Discovers and validates plugin files
│   ├── _template.py           Starting point for your own algorithm
│   └── fifo.py, strict_priority.py, priority_aging.py, sla_edf.py, shortest_job_first.py
├── metrics/
│   ├── metrics.py             All performance metrics
│   ├── scoring.py             Fitness Score and grade
│   └── staffing.py            Staffing sweep and Erlang C
├── data/
│   ├── generator.py           Synthetic data and the demo presets
│   ├── excel_io.py            Workbook load/save with validation
│   ├── kaggle_import.py       Kaggle day-slice importer
│   ├── samples/               Committed demo workbooks
│   └── raw/                   Kaggle dataset (CSV, read-only)
├── ui/
│   ├── queue_view.py          Builds the player payload and embeds it
│   ├── components/queue_view/player.html   HTML5/JS animated player (no external libraries)
│   ├── dashboard.py           Plotly charts and the comparison table
│   └── themes.py              Colour themes
├── scripts/build_samples.py   Rebuilds sample workbooks and golden baselines
├── tests/                     Test suite (pytest)
├── docs/                      Requirements, design, plan, algorithm docs, flowcharts, plugin guide, results
├── .streamlit/config.toml     Local-only server, no telemetry
├── requirements.txt           Dependency ranges
└── requirements-lock.txt      Exact tested versions
```

---

## Running the tests

```bash
.venv/bin/python -m pytest
```

The suite (211 tests, a few seconds) covers:
- the engine, availability rules and each algorithm;
- the **plugin contract**, which runs against every file in `algorithms/`, your own included;
- metrics, scoring and staffing;
- Excel validation and the Kaggle importer;
- the player, charts and themes;
- an end-to-end smoke test of the app.

`tests/test_golden.py` locks the five algorithms' scores on the sample workbooks (`tests/golden/baselines.json`). If you deliberately change a preset or the scoring rules, rebuild the baselines with `.venv/bin/python -m scripts.build_samples`.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| "Port 8501 is already in use", or the app opens on 8502 | Another copy of the app is running. Stop it with Ctrl+C in its terminal, or use the URL that is printed. |
| The "Import a Kaggle day" section says the CSV was not found | The CSV is missing from `data/raw/kaggle_it_support_tickets/`. Run `git pull`, or download it as in [Importing a Kaggle day](#importing-a-kaggle-day). Everything else works without it. |
| My new algorithm doesn't appear | Click **Reload algorithms**. Check that the file name doesn't start with `_` and that the class has a unique `name`. Errors appear in red in the sidebar. |
| An uploaded workbook won't load | Read the listed errors. They name the sheet, column and row. Comparing with a downloaded workbook usually shows the difference. |
| The Compare or Staffing tab says results are out of date | A setting changed after the run. Click **Run comparison** or **Run sweep** again. |
| "For better performance, install the Watchdog module" | Optional. It only speeds up reloading when source files change. |

---

## Documentation

| Document | Contents |
|---|---|
| [docs/01-nimbusdesk-queue-simulator-requirements.md](docs/01-nimbusdesk-queue-simulator-requirements.md) | Requirements |
| [docs/02-nimbusdesk-queue-simulator-design.md](docs/02-nimbusdesk-queue-simulator-design.md) | Design, simulation rules and decisions |
| [docs/atp-problem-requirements.docx](docs/atp-problem-requirements.docx) | The original course brief |
| [docs/03-nimbusdesk-queue-simulator-plan.md](docs/03-nimbusdesk-queue-simulator-plan.md) | Implementation plan |
| [docs/algorithm_guide.md](docs/algorithm_guide.md) | When to use each algorithm, with its scores on every sample day |
| [docs/assumptions.md](docs/assumptions.md) | The simplifications every simulation run relies on |
| [docs/algorithms/](docs/algorithms/) | Pseudocode and flowcharts for each algorithm |
| [docs/flowcharts/](docs/flowcharts/) | Starvation-flood and simulation-engine flowcharts, and the algorithm slides |
| [docs/plugin_guide.md](docs/plugin_guide.md) | How to write a queue algorithm plugin |
| [docs/results_summary.md](docs/results_summary.md) | Every algorithm on every sample, staffing results and takeaways |

---

## Credits

- **Kaggle data:** "Synthetic IT Support Tickets" by Muhammad Ahsan, Kaggle, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The CSV is redistributed unchanged in `data/raw/kaggle_it_support_tickets/` under that licence. `data/samples/kaggle_typical_day.xlsx` is derived from it, with synthesised handle times and agents.
- **Theme palettes:** Tokyo Night (enkia), Night Owl (Sarah Drasner), SynthWave '84 (Robb Owen).
- **AI usage:** Claude (Anthropic) was used for the design, framework, built-in algorithms, plugin kit and documentation.
