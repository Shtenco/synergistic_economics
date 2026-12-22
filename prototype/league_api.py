"""Authenticated WSGI boundary for the SYNERGY LEAGUES work-order prototype.

The deployment must inject trusted identity, authorization, participant-profile,
and evidence-verification adapters. This module does not parse bearer tokens,
provision accounts, or make those production adapters.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import json
import re
from typing import Any, Callable, Iterable
from urllib.parse import unquote

from league_store import (
    LeagueCommandConflict,
    LeagueOrderNotFound,
    LeagueStoreError,
    LeagueVersionConflict,
    SQLiteLeagueStore,
)
from synergy_leagues import (
    LeagueError,
    ParticipantProfile,
    PayoutShare,
    WorkOrder,
)


class LeagueAPIError(RuntimeError):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code


class LeaguePrincipal:
    """Identity and tenant context returned by trusted authentication middleware."""

    def __init__(self, security_domain: str, subject_id: str):
        if not isinstance(security_domain, str) or not security_domain.strip():
            raise ValueError("principal security_domain is required")
        if not isinstance(subject_id, str) or not subject_id.strip():
            raise ValueError("principal subject_id is required")
        self.security_domain = security_domain.strip()
        self.subject_id = subject_id.strip()


PrincipalResolver = Callable[[dict[str, Any]], LeaguePrincipal | None]
Authorizer = Callable[[LeaguePrincipal, str, WorkOrder | None], bool]
ProfileResolver = Callable[[LeaguePrincipal], ParticipantProfile | None]
EvidenceValidator = Callable[[LeaguePrincipal, str], bool]


def _order_document(order: WorkOrder) -> dict[str, Any]:
    return {
        "order_id": order.order_id,
        "buyer_id": order.buyer_id,
        "title": order.title,
        "description": order.description,
        "required_skills": list(order.required_skills),
        "budget": str(order.budget),
        "currency": order.currency,
        "created_at": order.created_at,
        "deadline": order.deadline,
        "status": order.status.value,
        "applications": list(order.applications),
        "assignee_id": order.assignee_id,
        "payout_shares": [
            {"recipient_id": item.recipient_id, "basis_points": item.basis_points}
            for item in order.payout_shares
        ],
        "delivery_evidence_refs": list(order.delivery_evidence_refs),
        "reviewer_id": order.reviewer_id,
        "version": order.version,
    }


def _strict_object(value: Any, allowed: set[str], required: set[str] = frozenset()) -> dict[str, Any]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise LeagueAPIError(400, "invalid_json_object", "request body must be a JSON object")
    unknown = set(value) - allowed
    missing = required - set(value)
    if unknown or missing:
        raise LeagueAPIError(
            400,
            "invalid_fields",
            "request fields mismatch; unknown=" + ",".join(sorted(unknown))
            + "; missing=" + ",".join(sorted(missing)),
        )
    return value


class LeagueWSGIApplication:
    """Small REST command surface; no unauthenticated/default authorization path."""

    MAX_BODY_BYTES = 65_536

    def __init__(
        self,
        store: SQLiteLeagueStore,
        *,
        principal_resolver: PrincipalResolver,
        authorizer: Authorizer,
        profile_resolver: ProfileResolver | None = None,
        evidence_validator: EvidenceValidator | None = None,
    ):
        if not isinstance(store, SQLiteLeagueStore):
            raise TypeError("store must be SQLiteLeagueStore")
        if not callable(principal_resolver) or not callable(authorizer):
            raise TypeError("trusted principal_resolver and authorizer are required")
        if profile_resolver is not None and not callable(profile_resolver):
            raise TypeError("profile_resolver must be callable")
        if evidence_validator is not None and not callable(evidence_validator):
            raise TypeError("evidence_validator must be callable")
        self.store = store
        self.principal_resolver = principal_resolver
        self.authorizer = authorizer
        self.profile_resolver = profile_resolver
        self.evidence_validator = evidence_validator

    def __call__(self, environ: dict[str, Any], start_response: Callable):
        try:
            result, headers = self._dispatch(environ)
            status = result.pop("_http_status", 200)
        except LeagueAPIError as exc:
            status = exc.status
            result = {"error": {"code": exc.code, "message": str(exc)}}
            headers = []
        except LeagueOrderNotFound:
            status = 404
            result = {"error": {"code": "not_found", "message": "work order not found"}}
            headers = []
        except (LeagueVersionConflict, LeagueCommandConflict):
            status = 409
            result = {"error": {"code": "conflict", "message": "version or idempotency conflict"}}
            headers = []
        except LeagueError as exc:
            status = 422
            result = {"error": {"code": "domain_rejected", "message": str(exc)}}
            headers = []
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            status = 400
            result = {"error": {"code": "invalid_request", "message": str(exc)}}
            headers = []
        except LeagueStoreError:
            status = 409
            result = {"error": {"code": "store_conflict", "message": "work-order command was rejected"}}
            headers = []
        except Exception:
            status = 500
            result = {"error": {"code": "internal_error", "message": "request failed"}}
            headers = []

        encoded = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        phrase = {
            200: "OK", 201: "Created", 400: "Bad Request", 401: "Unauthorized",
            403: "Forbidden", 404: "Not Found", 409: "Conflict", 413: "Payload Too Large",
            415: "Unsupported Media Type", 422: "Unprocessable Entity", 500: "Internal Server Error",
            503: "Service Unavailable",
        }.get(status, "Error")
        response_headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(encoded))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
        ]
        response_headers.extend(headers)
        start_response(f"{status} {phrase}", response_headers)
        return [encoded]

    def _dispatch(self, environ: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]]]:
        try:
            principal = self.principal_resolver(environ)
        except Exception as exc:
            raise LeagueAPIError(401, "unauthenticated", "trusted authentication failed") from exc
        if not isinstance(principal, LeaguePrincipal):
            raise LeagueAPIError(401, "unauthenticated", "authenticated principal is required")

        method = str(environ.get("REQUEST_METHOD", "")).upper()
        path = str(environ.get("PATH_INFO", "")).strip("/")
        parts = [unquote(part) for part in path.split("/") if part]
        if parts[:2] != ["v1", "work-orders"]:
            raise LeagueAPIError(404, "not_found", "route not found")

        if len(parts) == 2 and method == "POST":
            body = self._read_body(environ)
            created = self._create(principal, body, environ)
            return created, [("ETag", f'"{created["order"]["version"]}"')]
        if len(parts) == 3 and method == "GET":
            order = self._get_order(principal, parts[2])
            self._authorize(principal, "work-order:read", order)
            return {"order": _order_document(order)}, [("ETag", f'"{order.version}"')]

        if len(parts) == 5 and parts[3] == "commands" and method == "POST":
            order_id, command = parts[2], parts[4]
            body = self._read_body(environ, allow_empty=True)
            idempotency_key = self._header(environ, "HTTP_IDEMPOTENCY_KEY")
            expected_version = self._expected_version(environ)
            current = self._order_at_version(principal, order_id, expected_version)

            if command == "apply":
                if body:
                    raise LeagueAPIError(400, "body_not_allowed", "apply command does not accept a request body")
                self._authorize(principal, "work-order:apply", current)
                replay = self._replay_result(
                    principal, order_id, expected_version, idempotency_key, "WORK_ORDER_APPLIED",
                    lambda result: True,
                )
                if replay is not None:
                    return self._order_response(replay, True)
                if self.profile_resolver is None:
                    raise LeagueAPIError(503, "profile_adapter_unavailable", "profile registry adapter is not configured")
                try:
                    profile = self.profile_resolver(principal)
                except Exception as exc:
                    raise LeagueAPIError(503, "profile_adapter_failed", "participant profile lookup failed") from exc
                if not isinstance(profile, ParticipantProfile) or profile.participant_id != principal.subject_id:
                    raise LeagueAPIError(403, "profile_unavailable", "verified participant profile is required")
                updated = current.apply(profile, expected_version=expected_version)
                return self._save(principal, current, updated, expected_version, idempotency_key, "WORK_ORDER_APPLIED")

            if command == "assign":
                self._authorize(principal, "work-order:assign", current)
                data = _strict_object(body, {"participant_id", "payout_shares"}, {"participant_id"})
                share_data = data.get("payout_shares", [])
                if not isinstance(share_data, list):
                    raise LeagueAPIError(400, "invalid_payout_shares", "payout_shares must be an array")
                shares = tuple(PayoutShare(**item) for item in share_data)
                expected_shares = shares or (PayoutShare(data["participant_id"], 10_000),)
                replay = self._replay_result(
                    principal, order_id, expected_version, idempotency_key, "WORK_ORDER_ASSIGNED",
                    lambda result: result.assignee_id == data["participant_id"]
                    and result.payout_shares == expected_shares,
                )
                if replay is not None:
                    return self._order_response(replay, True)
                updated = current.assign(
                    data["participant_id"], expected_version=expected_version, payout_shares=shares,
                )
                return self._save(principal, current, updated, expected_version, idempotency_key, "WORK_ORDER_ASSIGNED")

            if command == "submit":
                self._authorize(principal, "work-order:submit", current)
                data = _strict_object(body, {"evidence_refs"}, {"evidence_refs"})
                refs = data["evidence_refs"]
                if not isinstance(refs, list) or not refs:
                    raise LeagueAPIError(400, "evidence_required", "evidence_refs must be a non-empty array")
                replay = self._replay_result(
                    principal, order_id, expected_version, idempotency_key, "WORK_ORDER_SUBMITTED",
                    lambda result: result.delivery_evidence_refs == tuple(refs),
                )
                if replay is not None:
                    return self._order_response(replay, True)
                if self.evidence_validator is None:
                    raise LeagueAPIError(503, "evidence_adapter_unavailable", "evidence registry adapter is not configured")
                if any(not isinstance(ref, str) for ref in refs):
                    raise LeagueAPIError(400, "invalid_evidence_ref", "evidence references must be strings")
                if not self._verify_evidence_refs(principal, refs):
                    raise LeagueAPIError(422, "evidence_rejected", "one or more evidence references are not authorized")
                updated = current.submit(
                    principal.subject_id, refs, expected_version=expected_version,
                )
                return self._save(principal, current, updated, expected_version, idempotency_key, "WORK_ORDER_SUBMITTED")

            if command in {"accept", "request-revision"}:
                action = "work-order:accept" if command == "accept" else "work-order:request-revision"
                event_type = "WORK_ORDER_ACCEPTED" if command == "accept" else "WORK_ORDER_REVISION_REQUESTED"
                if body:
                    raise LeagueAPIError(400, "body_not_allowed", command + " command does not accept a request body")
                self._authorize(principal, action, current)
                replay = self._replay_result(
                    principal, order_id, expected_version, idempotency_key, event_type, lambda result: True,
                )
                if replay is not None:
                    return self._order_response(replay, True)
                if self.evidence_validator is None:
                    raise LeagueAPIError(503, "evidence_adapter_unavailable", "evidence registry adapter is not configured")
                if not current.delivery_evidence_refs or not self._verify_evidence_refs(
                    principal, current.delivery_evidence_refs
                ):
                    raise LeagueAPIError(422, "evidence_rejected", "delivery evidence is not currently verifiable")
                if command == "accept":
                    updated = current.accept(principal.subject_id, expected_version=expected_version)
                else:
                    updated = current.request_revision(principal.subject_id, expected_version=expected_version)
                return self._save(principal, current, updated, expected_version, idempotency_key, event_type)

            if command == "cancel":
                self._authorize(principal, "work-order:cancel", current)
                if body:
                    raise LeagueAPIError(400, "body_not_allowed", "cancel command does not accept a request body")
                replay = self._replay_result(
                    principal, order_id, expected_version, idempotency_key, "WORK_ORDER_CANCELLED",
                    lambda result: True,
                )
                if replay is not None:
                    return self._order_response(replay, True)
                updated = current.cancel(principal.subject_id, expected_version=expected_version)
                return self._save(principal, current, updated, expected_version, idempotency_key, "WORK_ORDER_CANCELLED")

            raise LeagueAPIError(404, "not_found", "command route not found")

        raise LeagueAPIError(405, "method_not_allowed", "method is not allowed for this route")

    def _create(self, principal: LeaguePrincipal, body: dict[str, Any], environ: dict[str, Any]):
        self._authorize(principal, "work-order:create", None)
        data = _strict_object(
            body,
            {"order_id", "title", "description", "required_skills", "budget", "currency", "deadline"},
            {"order_id", "title", "description", "required_skills", "budget", "currency", "deadline"},
        )
        if not isinstance(data["required_skills"], list):
            raise LeagueAPIError(400, "invalid_skills", "required_skills must be an array")
        key = self._header(environ, "HTTP_IDEMPOTENCY_KEY")
        prior = self._find_event_for_key(principal, key)
        if prior is not None:
            if (
                prior["event_type"] != "WORK_ORDER_CREATED"
                or prior["actor_id"] != principal.subject_id
                or prior["order_id"] != data["order_id"]
                or prior["aggregate_version"] != 1
            ):
                raise LeagueAPIError(409, "idempotency_conflict", "Idempotency-Key was used for another command")
            existing = prior["order"]
            candidate = WorkOrder(
                order_id=data["order_id"],
                buyer_id=principal.subject_id,
                title=data["title"],
                description=data["description"],
                required_skills=tuple(data["required_skills"]),
                budget=Decimal(str(data["budget"])),
                currency=data["currency"],
                created_at=existing.created_at,
                deadline=data["deadline"],
            )
            if _order_document(candidate) != _order_document(existing):
                raise LeagueAPIError(409, "idempotency_conflict", "Idempotency-Key was reused with different content")
            return {"order": _order_document(existing), "replayed": True, "_http_status": 200}

        created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        order = WorkOrder(
            order_id=data["order_id"],
            buyer_id=principal.subject_id,
            title=data["title"],
            description=data["description"],
            required_skills=tuple(data["required_skills"]),
            budget=Decimal(str(data["budget"])),
            currency=data["currency"],
            created_at=created_at,
            deadline=data["deadline"],
        )
        try:
            created = self.store.create(
                principal.security_domain, order, event_id=self._event_id(), idempotency_key=key,
                actor_id=principal.subject_id,
            )
        except LeagueCommandConflict:
            # A concurrent identical create may have committed after the first lookup.
            prior = self._find_event_for_key(principal, key)
            if prior is None or prior["event_type"] != "WORK_ORDER_CREATED" or prior["actor_id"] != principal.subject_id:
                raise
            existing = prior["order"]
            comparable = WorkOrder(
                order_id=data["order_id"], buyer_id=principal.subject_id,
                title=data["title"], description=data["description"],
                required_skills=tuple(data["required_skills"]),
                budget=Decimal(str(data["budget"])), currency=data["currency"],
                created_at=existing.created_at, deadline=data["deadline"],
            )
            if _order_document(comparable) != _order_document(existing):
                raise LeagueAPIError(409, "idempotency_conflict", "Idempotency-Key was reused with different content")
            return {"order": _order_document(existing), "replayed": True, "_http_status": 200}
        return {"order": _order_document(order), "replayed": not created, "_http_status": 201 if created else 200}

    def _save(
        self,
        principal: LeaguePrincipal,
        current: WorkOrder,
        updated: WorkOrder,
        expected_version: int,
        idempotency_key: str,
        event_type: str,
    ):
        changed = self.store.save(
            principal.security_domain,
            updated,
            expected_version=expected_version,
            event_id=self._event_id(),
            idempotency_key=idempotency_key,
            event_type=event_type,
            actor_id=principal.subject_id,
        )
        return self._order_response(updated, not changed)

    def _order_response(self, order: WorkOrder, replayed: bool):
        return (
            {"order": _order_document(order), "replayed": replayed},
            [("ETag", f'"{order.version}"')],
        )

    def _order_at_version(self, principal: LeaguePrincipal, order_id: str, version: int) -> WorkOrder:
        events = self.store.events(principal.security_domain, order_id)
        for event in events:
            if event["aggregate_version"] == version:
                return event["order"]
        current = self.store.get(principal.security_domain, order_id)
        if current.version == version:
            return current
        raise LeagueAPIError(409, "version_conflict", "If-Match does not identify a stored work-order version")

    def _find_event_for_key(self, principal: LeaguePrincipal, idempotency_key: str):
        for event in self.store.events(principal.security_domain):
            if event["idempotency_key"] == idempotency_key:
                return event
        return None

    def _replay_result(
        self,
        principal: LeaguePrincipal,
        order_id: str,
        expected_version: int,
        idempotency_key: str,
        event_type: str,
        matches: Callable[[WorkOrder], bool],
    ) -> WorkOrder | None:
        for event in self.store.events(principal.security_domain, order_id):
            if event["idempotency_key"] != idempotency_key:
                continue
            if (
                event["event_type"] != event_type
                or event["actor_id"] != principal.subject_id
                or event["aggregate_version"] != expected_version + 1
                or not matches(event["order"])
            ):
                raise LeagueAPIError(409, "idempotency_conflict", "Idempotency-Key was reused with different content")
            return event["order"]
        return None

    def _verify_evidence_refs(self, principal: LeaguePrincipal, refs: Iterable[str]) -> bool:
        if self.evidence_validator is None:
            raise LeagueAPIError(503, "evidence_adapter_unavailable", "evidence registry adapter is not configured")
        try:
            return all(self.evidence_validator(principal, ref) is True for ref in refs)
        except Exception as exc:
            raise LeagueAPIError(503, "evidence_adapter_failed", "evidence verification failed") from exc

    def _authorize(self, principal: LeaguePrincipal, action: str, order: WorkOrder | None) -> None:
        try:
            permitted = self.authorizer(principal, action, order)
        except Exception:
            permitted = False
        if permitted is not True:
            raise LeagueAPIError(403, "forbidden", "principal is not authorized for this operation")

    @staticmethod
    def _event_id() -> str:
        import uuid
        return str(uuid.uuid4())

    def _read_body(self, environ: dict[str, Any], *, allow_empty: bool = False) -> dict[str, Any]:
        raw_length = environ.get("CONTENT_LENGTH", "")
        if not raw_length:
            if allow_empty:
                return {}
            raise LeagueAPIError(400, "body_required", "JSON request body is required")
        try:
            length = int(raw_length)
        except (TypeError, ValueError) as exc:
            raise LeagueAPIError(400, "invalid_content_length", "Content-Length is invalid") from exc
        if length < 0:
            raise LeagueAPIError(400, "invalid_content_length", "Content-Length is invalid")
        if length == 0 and allow_empty:
            return {}
        if length > self.MAX_BODY_BYTES:
            raise LeagueAPIError(413, "body_too_large", "request body exceeds the configured limit")
        if str(environ.get("CONTENT_TYPE", "")).split(";", 1)[0].strip().lower() != "application/json":
            raise LeagueAPIError(415, "unsupported_media_type", "application/json is required")
        stream = environ.get("wsgi.input")
        if stream is None:
            raise LeagueAPIError(400, "body_unavailable", "request body is unavailable")
        data = stream.read(length)
        if len(data) != length:
            raise LeagueAPIError(400, "incomplete_body", "request body ended early")
        try:
            document = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LeagueAPIError(400, "invalid_json", "request body must be valid UTF-8 JSON") from exc
        if not isinstance(document, dict):
            raise LeagueAPIError(400, "invalid_json_object", "request body must be a JSON object")
        return document

    @staticmethod
    def _header(environ: dict[str, Any], name: str) -> str:
        value = environ.get(name)
        if not isinstance(value, str) or not value.strip():
            raise LeagueAPIError(400, "header_required", name.removeprefix("HTTP_").replace("_", "-").lower() + " header is required")
        value = value.strip()
        if len(value) > 200 or any(ord(char) < 32 for char in value):
            raise LeagueAPIError(400, "invalid_header", "request header value is invalid")
        return value

    def _expected_version(self, environ: dict[str, Any]) -> int:
        value = self._header(environ, "HTTP_IF_MATCH")
        match = re.fullmatch(r'"?([1-9][0-9]*)"?', value)
        if not match:
            raise LeagueAPIError(400, "invalid_if_match", "If-Match must contain a positive aggregate version")
        return int(match.group(1))
