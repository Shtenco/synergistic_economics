# SYNERGY LEAGUES API v1 boundary

**Status:** executable WSGI command boundary on the API feature branch; external identity, authorization, profile, and evidence adapters are required and are not deployed.

## What this increment does

- Exposes versioned work-order create/read/command routes in `prototype/league_api.py`.
- Requires a trusted middleware callback to resolve an immutable principal with a security domain and subject ID. Tenant scope comes from that principal, never from request JSON.
- Calls a separate authorizer for every read or command. Missing or failing authorization denies the request.
- Requires `Idempotency-Key` on every write and `If-Match` on state transitions.
- Uses the existing SQLite snapshot/event transaction for writes. A domain event and its outbox eligibility are committed with the aggregate update.
- Requires injected participant-profile and evidence-verifier adapters for operations that depend on them. The API fails closed when those adapters are absent.
- Returns an ETag with work-order versions and uses no-store cache headers.

## Routes

See [synergy-leagues-api-v1.openapi.yaml](../schemas/synergy-leagues-api-v1.openapi.yaml) for the complete request and response contract.

| Method | Route | Required policy action |
|---|---|---|
| POST | `/v1/work-orders` | `work-order:create` |
| GET | `/v1/work-orders/{order_id}` | `work-order:read` |
| POST | `/v1/work-orders/{order_id}/commands/apply` | `work-order:apply` |
| POST | `/v1/work-orders/{order_id}/commands/assign` | `work-order:assign` |
| POST | `/v1/work-orders/{order_id}/commands/submit` | `work-order:submit` |
| POST | `/v1/work-orders/{order_id}/commands/accept` | `work-order:accept` |
| POST | `/v1/work-orders/{order_id}/commands/request-revision` | `work-order:request-revision` |
| POST | `/v1/work-orders/{order_id}/commands/cancel` | `work-order:cancel` |

The server derives the buyer/reviewer/submitter identity from the verified principal. An API caller cannot set those identities in the request body.

## Outbox and metaverse boundary

The economic event log is the durable source for the transactional outbox: the event row is written in the same SQLite transaction as its work-order snapshot. The delivery marker is separate and append-only. A publisher reads pending rows, constructs a `synergy.event.v1` envelope, obtains a producer attestation from an injected signing service, sends it, then records delivery. A crash after send and before the marker can redeliver; consumers must deduplicate by stable `event_id`.

The event type reflects the current state: `league.work_order.open`, `league.work_order.assigned`, `league.work_order.submitted`, `league.work_order.revision_requested`, `league.work_order.accepted`, or `league.work_order.cancelled`. The metaverse consumer rejects a status/type mismatch and stores only the latest event type and aggregate version.

Only this minimal projection is exported:

```json
{
  "tenant_id": "tenant-from-authenticated-principal",
  "entity": {
    "schema_id": "synergy.league.work-order-ref",
    "work_order_id": "opaque-work-order-id",
    "version": 2,
    "status": "submitted"
  }
}
```

Budgets, participants, evidence references, contracts, payment state, and settlement data are excluded. A signing adapter must add a non-empty attestation accepted by the consumer's independently governed verifier. No key-management or event transport provider is included in this prototype.

The metaverse may store this as a read-only economic reference. It cannot accept commands that change work-order status or authorize payment. A spatial binding is a separate explicit action and remains subject to the metaverse visibility policy.

## Operational limits

This remains a single-host SQLite prototype. The API is a WSGI callable, not a deployed server. It has no token parser, user registry, organization membership resolver, rate limiter, abuse controls, production audit service, key rotation, evidence registry, dispute service, or payment adapter. Do not expose it on a network until trusted middleware and deployment controls are connected and independently reviewed.
