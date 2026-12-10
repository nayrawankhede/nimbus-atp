# Priority with Aging

## Idea
Strict Priority, but waiting tickets slowly gain importance so that nobody starves. Score = weight + waiting minutes x aging_rate. Weights: Critical 1000, High 300, Medium 100, Low 0. Default aging_rate is 2.0 points per minute. The highest score wins; ties go to urgency rank, then arrival, then ticket id. Scores are rounded to 9 decimals before comparing, so float noise (~1e-13) cannot break an exact tie.

Like every built-in algorithm, it skips to the first ticket the agent can handle in its own order (skill routing, A14).

## Pseudocode
```
score(ticket, now) = weight[ticket.urgency] + (now - ticket.arrival_time) * aging_rate

add_ticket(ticket, now):
    append ticket to the waiting list

next_ticket(agent, now):
    best = None
    for ticket in waiting list:
        if agent cannot handle ticket.category: continue
        key = (-score(ticket, now), urgency_rank, arrival_time, ticket_id)
        if best is None or key < best.key:
            best = (key, ticket)
    if best is None: return None
    remove best.ticket from the list
    return best.ticket
```

## Flowchart
```mermaid
flowchart TD
    A["next_ticket(agent, now)"] --> B["For each waiting ticket the agent can handle"]
    B --> C["Score = weight + waiting minutes x aging_rate"]
    C --> D["Keep the best: highest score, then urgency rank, then arrival, then id"]
    D --> E{"More tickets?"}
    E -- "yes" --> B
    E -- "no" --> F{"Found one?"}
    F -- "no" --> N["Return None"]
    F -- "yes" --> R["Remove it and return it"]
```

## Complexity
add_ticket is O(1). next_ticket scans the whole list: O(n), because scores change with time and cannot sit in a fixed heap. Memory O(n).

## Strengths
- Keeps urgency ordering when the queue is short.
- A Low ticket eventually overtakes newer Critical ones, so starvation is bounded.
- One simple knob (aging_rate) to tune.

## Weaknesses
- O(n) per pick, slower on very large queues.
- The weights and aging rate are judgement calls; a high rate drifts towards FIFO, a low rate towards Strict Priority.
- Does not look at SLA deadlines directly.
