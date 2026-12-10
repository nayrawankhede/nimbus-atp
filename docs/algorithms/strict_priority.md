# Strict Priority

## Idea
Always serve the most urgent ticket first. Sort key: `(urgency rank, arrival_time, ticket_id)`, with Critical = 0 and Low = 3. A heap keeps the best ticket on top. Within one urgency it behaves like FIFO.

Like every built-in algorithm, it skips to the first ticket the agent can handle in its own order (skill routing, A14).

## Pseudocode
```
add_ticket(ticket, now):
    push (urgency_rank, arrival_time, ticket_id, ticket) onto the heap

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
    B -- "no" --> C["Pop the smallest key: most urgent, then oldest"]
    C --> D{"Agent can handle its category?"}
    D -- "yes" --> R["Put skipped items back, return the ticket"]
    D -- "no" --> E["Remember it as skipped"]
    E --> B
```

## Complexity
add_ticket is O(log n). next_ticket is O(log n) when the top ticket is eligible, and O((s + 1) log n) when s tickets are skipped. Memory O(n). `queue_snapshot` (called after every event, for the player) copies a second list kept in key order, so it is O(n) rather than an O(n log n) sort; keeping that list adds a binary search and a list shift to each add and pick.

## Strengths
- Critical tickets are picked up as fast as possible.
- Cheap to run and easy to explain.
- Best critical response of the simple baselines.

## Weaknesses
- Starvation: under heavy load, Low (and Medium) tickets can wait the whole day while newer higher-urgency tickets keep arriving.
- Ignores SLA deadlines, so a Low ticket far past its deadline still loses to a fresh Critical.
