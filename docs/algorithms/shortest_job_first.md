# Shortest Job First (SJF)

## Idea
Serve the ticket with the smallest handle time first. Sort key: `(handle_time, arrival_time, ticket_id)`. It uses the exact handle time, which a real desk would not know in advance (assumption A4). That flatters SJF, and it is stated openly when results are compared.

Like every built-in algorithm, it skips to the first ticket the agent can handle in its own order (skill routing, A14).

## Pseudocode
```
add_ticket(ticket, now):
    push (handle_time, arrival_time, ticket_id, ticket) onto the heap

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
    B -- "no" --> C["Pop the ticket with the shortest handle time"]
    C --> D{"Agent can handle its category?"}
    D -- "yes" --> R["Put skipped items back, return the ticket"]
    D -- "no" --> E["Remember it as skipped"]
    E --> B
```

## Complexity
add_ticket is O(log n). next_ticket is O((s + 1) log n) when s tickets are skipped. Memory O(n). `queue_snapshot` (called after every event, for the player) copies a second list kept in key order, so it is O(n) rather than an O(n log n) sort; keeping that list adds a binary search and a list shift to each add and pick.

## Strengths
- Minimises the average wait time and clears the most tickets (best throughput).
- Cheap to run.

## Weaknesses
- Starvation: long tickets can wait indefinitely while short ones keep arriving.
- Ignores urgency completely, so a Critical long ticket waits behind trivial Low ones.
- Needs the exact handle time, which is unrealistic in practice.
