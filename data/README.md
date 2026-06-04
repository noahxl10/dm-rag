# Time-Based Message RAG Test Data

These fixtures emulate timestamp-sensitive Teams/Graph data for local evals.

## Raw Shapes

- `microsoft_graph_teams_messages.json` uses a Graph-like JSON response shape with `@odata.context`, `value`, `createdDateTime`, `lastModifiedDateTime`, `chatId` or `channelIdentity`, `from`, HTML `body.content`, mentions, and reactions.
- `codex_teams_connector_messages.json` uses a connector-normalized shape similar to what a Codex Teams connector exposes to the model: canonical `path`, container metadata, sender, `sent_at`, and plain message text.
- `time_boundary_eval_cases.json` contains eval cases for project, conversation, and date boundaries.

## Timestamp Guidance

Use `createdDateTime` / `sent_at` as the event time for RAG chronology. Use `lastModifiedDateTime`, `lastEditedDateTime`, `etag`, and connector paths for sync/update bookkeeping. Keep both structured timestamp metadata and timestamp headers inside chunk text.

Important boundary traps represented here:

- Same project and same day, different conversation: `acme-impl` vs `acme-pricing`.
- Same day and nearby timestamp, different project: `acme` vs `bankco`.
- Same conversation, next-day update: May 29 should not answer a May 28 question.
- Message body mentions future dates like June 14/June 15, but retrieval should still filter by message event timestamp.
