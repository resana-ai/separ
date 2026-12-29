# Work that waits or was refused

Separ keeps what it could not do yet in two tables: `outbox_events` (events for Kafka) and `open_work` (events from Core that failed, answers to privacy requests, notices). Nothing in them is dropped by itself, except that refused rows are removed after 90 days.

| Alert | Meaning |
|---|---|
| `SeparDeletionOpen` | A person asked to be deleted, and their data is still here. Files and grants that Core did not remove after five tries count too: `SELECT kind, attempts, created_at FROM core_cleanups WHERE attempts >= 5`. |
| `SeparPrivacyAnswerOpen` | Separ did its part of a privacy request, or tries to, and Core has not taken the answer. |
| `SeparOldestWaiting` | Something has waited longer than five minutes. One old row: that row fails. Many: Core, Kafka or the worker stands still. |
| `SeparRefused` | Core or Kafka will never take a row. The others went on. |
| `SeparMeasureMissing` | The API does not answer `/metrics`, or cannot read its database. |

## See the rows

`body` and `payload` can hold a person's data: do not copy them into a ticket.

```sql
SELECT id, kind, body->>'type' AS type, attempts, error, next_try_at, refused_at, created_at
FROM open_work ORDER BY created_at;

SELECT seq, topic, key, attempts, error, retry_at, refused_at, created_at
FROM outbox_events WHERE published_at IS NULL ORDER BY created_at LIMIT 50;
```

`error` is the kind of failure and Core's status: 503 is an outage, 403 a missing permission or a product that was removed, 404 and 409 something Core no longer has, `KeyError` an event of another shape than expected.

## Send them again

Remove the cause first. Waiting rows then go by themselves, within an hour at most. To send them now:

```sql
UPDATE open_work SET next_try_at = now(), refused_at = NULL WHERE id = '…';
UPDATE outbox_events SET retry_at = NULL, refused_at = NULL WHERE seq = …;
```

Repeating does no harm: Separ records each event it has handled, and Core and the other products know a repeated notice or event by its key.

Never delete an open row of a deletion, a payment or a privacy answer. If Core has closed the request, let Core's team confirm that the person's request is answered, and only then remove the `result` row.

## Going back to an older version

The migration that removes `open_work` stops while open rows or refused events are left, because the older version cannot see the first and would try the second for ever. Finish or settle them first.
