# SLA / Earliest Deadline First (EDF)

## Idea
Serve the ticket whose SLA deadline is nearest. Deadline = arrival_time + SLA[urgency] (defaults: Critical 15, High 60, Medium 240, Low 480 minutes). The earliest deadline wins; ties go to urgency rank, then arrival, then ticket id. A Low ticket that has waited long can outrank a fresh High one.

Like every built-in algorithm, it skips to the first ticket the agent can handle in its own order (skill routing, A14).

## Pseudocode
```
deadline(ticket) = ticket.arrival_time + SLA[ticket.urgency]

add_ticket(ticket, now):
    push (deadline, urgency_rank, arrival_time, ticket_id, ticket) onto the heap

next_ticket(agent, now):
    skipped = []
    while heap not empty:
        item = pop smallest from the heap
        if agent can handle item.ticket.category:
            push every item in skipped back onto the heap
            return item.ticket
        skipped.append(item)
    push every item in skipped back onto the heap
    return None
```

## Flowchart
```mermaid
flowchart TD
    A["next_ticket(agent, now)"] --> B{"Heap empty?"}
    B -- "yes" --> N["Put skipped items back, return None"]
    B -- "no" --> C["Pop the ticket with the earliest deadline"]
    C --> D{"Agent can handle its category?"}
    D -- "yes" --> R["Put skipped items back, return the ticket"]
    D -- "no" --> E["Remember it as skipped"]
    E --> B
```

## Complexity
add_ticket is O(log n). next_ticket is O((s + 1) log n) when s tickets are skipped. Deadlines never change, so a heap is enough. Memory O(n). `queue_snapshot` (called after every event, for the player) copies a second list kept in key order, so it is O(n) rather than an O(n log n) sort; keeping that list adds a binary search and a list shift to each add and pick.

## Strengths
- Directly targets the SLA, so it tends to give the fewest breaches.
- No starvation: every ticket has a finite deadline and eventually becomes the earliest.
- Cheap to run.

## Weaknesses
- A fresh Critical (deadline in 15 minutes) can sit behind an older Medium whose deadline is sooner, so critical response may be worse than Strict Priority.
- Behaves badly when overloaded: once many deadlines are already missed, order stops reflecting urgency.
