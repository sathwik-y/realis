# Job messages

Every message on the queue (Redis Streams locally, SQS in prod) shares one envelope:

```json
{ "type": "RUN_PIPELINE", "version": 1, "payload": { }, "enqueued_at": "2026-06-14T10:00:00Z" }
```

- `type` — one of the job types below.
- `version` — schema version (currently `1`).
- `payload` — type-specific, schema'd in this folder.
- `enqueued_at` — ISO-8601 UTC.

Producer = Spring Boot (`app-api`). Consumer = Python engine worker. Unknown `type` or
`version` is logged and dead-lettered, never silently dropped.

| type | payload | produced when |
|---|---|---|
| `PING` | `{ "nonce": str }` | health round-trip test (`POST /internal/ping`) |
| `RUN_PIPELINE` | `{ "run_id": uuid }` | user confirms a run |
| `REPROBE_ENDPOINT` | `{ "run_id": uuid, "endpoint_id": uuid }` | single-endpoint re-probe |
| `SCHEDULED_RERUN` | `{ "vendor_id": uuid }` | Quartz cron fires |
| `PUBLISH_FINDING` | `{ "finding_id": uuid }` | user promotes a finding to public |
