"""StarkCore v2 security kernel prototype.

Contracts: docs/06-DISENO-STARKCORE-V2.md.
In-memory stores are reference adapters, not production persistence.
Production requires shared atomic replay storage, durable audit storage and
an authoritative state provider with transaction/consistency guarantees.
"""
from __future__ import annotations
import base64, hashlib, hmac, json, threading, time, uuid
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Optional


class Decision(str, Enum):
    ALLOW="ALLOW"; DENY="DENY"; UNKNOWN="UNKNOWN"; PENDING="PENDING"
    INVALID="INVALID"; NOT_APPLICABLE="NOT_APPLICABLE"


class KeyState(str, Enum):
    ACTIVE="ACTIVE"; VERIFY_ONLY="VERIFY_ONLY"; REVOKED="REVOKED"


@dataclass(frozen=True)
class SigningKey:
    kid: str
    secret: bytes
    state: KeyState
    created_at: float
    verify_until: Optional[float] = None


class KeyStore:
    def __init__(self):
        self._keys = {}; self._lock = threading.RLock()

    def add_key(self, kid: str, secret: bytes, state=KeyState.ACTIVE, verify_until=None):
        if not kid or not isinstance(secret, bytes) or len(secret) < 32:
            raise ValueError("kid required; HMAC key must be at least 32 bytes")
        with self._lock:
            if kid in self._keys: raise ValueError("kid is immutable and already exists")
            if state is KeyState.ACTIVE and any(k.state is KeyState.ACTIVE for k in self._keys.values()):
                raise ValueError("only one ACTIVE signing key is allowed")
            if state is KeyState.VERIFY_ONLY and verify_until is None:
                raise ValueError("VERIFY_ONLY requires verify_until")
            self._keys[kid] = SigningKey(kid, secret, state, time.time(), verify_until)

    def rotate(self, new_kid: str, new_secret: bytes, verify_until: float):
        """Atomically retire the active signer into a bounded VERIFY_ONLY window."""
        if verify_until <= time.time():
            raise ValueError("verify_until must be in the future")
        if not new_kid or not isinstance(new_secret, bytes) or len(new_secret) < 32:
            raise ValueError("new kid and at least 32-byte key required")
        with self._lock:
            active = [k for k in self._keys.values() if k.state is KeyState.ACTIVE]
            if len(active) != 1:
                raise RuntimeError("exactly one ACTIVE key required before rotation")
            if new_kid in self._keys:
                raise ValueError("kid is immutable and already exists")
            old = active[0]
            self._keys[old.kid] = SigningKey(old.kid, old.secret, KeyState.VERIFY_ONLY,
                                             old.created_at, verify_until)
            self._keys[new_kid] = SigningKey(new_kid, new_secret, KeyState.ACTIVE, time.time())

    def get_for_sign(self):
        with self._lock:
            active = [k for k in self._keys.values() if k.state is KeyState.ACTIVE]
            if len(active) != 1: raise RuntimeError("exactly one ACTIVE key required")
            return active[0]

    def get_for_verify(self, kid, now=None):
        now = time.time() if now is None else now
        with self._lock:
            key = self._keys.get(kid)
            if key is None or key.state is KeyState.REVOKED: return None
            if key.state is KeyState.VERIFY_ONLY and (key.verify_until is None or now > key.verify_until):
                return None
            return key

    def revoke(self, kid):
        with self._lock:
            old = self._keys[kid]
            self._keys[kid] = SigningKey(old.kid, old.secret, KeyState.REVOKED,
                                         old.created_at, old.verify_until)


@dataclass(frozen=True)
class TokenClaims:
    sub: str; jti: str; kid: str; iat: float; exp: float
    aud: str; iss: str; is_service: bool = False; nbf: Optional[float] = None


class ReplayCache:
    """Process-local adapter. Replace with shared atomic storage in production."""
    def __init__(self):
        self._consumed = {}; self._lock = threading.Lock()

    def consume_once(self, jti, exp, now=None):
        now = time.time() if now is None else now
        with self._lock:
            self._consumed = {k:v for k,v in self._consumed.items() if v > now}
            if jti in self._consumed: return False
            self._consumed[jti] = exp
            return True


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class TokenServiceV2:
    def __init__(self, keystore, replay, issuer="starkcore", clock_skew=30.0):
        self.ks, self.replay = keystore, replay
        self.issuer, self.clock_skew = issuer, clock_skew

    def issue(self, sub, ttl=3600, aud="starkcore", is_service=False, one_time=False):
        if not sub or not aud or ttl <= 0: raise ValueError("sub, aud and positive ttl required")
        key = self.ks.get_for_sign(); now = time.time()
        header = {"alg":"HS256", "kid":key.kid, "typ":"SCV2"}
        payload = {"sub":sub, "jti":str(uuid.uuid4()), "iat":now, "exp":now+ttl,
                   "nbf":now, "aud":aud, "iss":self.issuer,
                   "is_service":bool(is_service), "one_time":bool(one_time)}
        h = _b64(json.dumps(header, sort_keys=True, separators=(",",":")).encode())
        p = _b64(json.dumps(payload, sort_keys=True, separators=(",",":")).encode())
        signing_input = h + "." + p
        mac = hmac.new(key.secret, signing_input.encode("ascii"), hashlib.sha256).digest()
        return signing_input + "." + _b64(mac)

    def verify(self, token, expected_aud, consume=False, now=None):
        now = time.time() if now is None else now
        try:
            if not isinstance(token, str) or not expected_aud: return None
            hp, pp, signature = token.split(".")
            header, payload = json.loads(_unb64(hp)), json.loads(_unb64(pp))
            if not isinstance(header, dict) or not isinstance(payload, dict): return None
            if set(header) != {"alg","kid","typ"} or header["alg"] != "HS256" or header["typ"] != "SCV2": return None
            required = {"sub","jti","iat","exp","nbf","aud","iss","is_service","one_time"}
            if set(payload) != required: return None
            if any(not isinstance(payload[k], str) or not payload[k] for k in ("sub","jti","aud","iss")): return None
            if not isinstance(payload["is_service"], bool) or not isinstance(payload["one_time"], bool): return None
            if payload["aud"] != expected_aud or payload["iss"] != self.issuer: return None
            if any(isinstance(payload[k], bool) or not isinstance(payload[k], (int,float)) for k in ("iat","exp","nbf")): return None
            if payload["iat"] > now+self.clock_skew or payload["nbf"] > now+self.clock_skew: return None
            if payload["exp"] <= now or payload["exp"] <= payload["iat"]: return None
            key = self.ks.get_for_verify(header["kid"], now)
            if key is None: return None
            signing_input = hp + "." + pp
            expected = _b64(hmac.new(key.secret, signing_input.encode("ascii"), hashlib.sha256).digest())
            if not hmac.compare_digest(expected, signature): return None
            if consume and payload["one_time"] and not self.replay.consume_once(payload["jti"], payload["exp"], now):
                return None
            return TokenClaims(payload["sub"], payload["jti"], header["kid"],
                               float(payload["iat"]), float(payload["exp"]),
                               payload["aud"], payload["iss"], payload["is_service"], float(payload["nbf"]))
        except (ValueError, TypeError, KeyError, AttributeError, UnicodeDecodeError, json.JSONDecodeError):
            return None


@dataclass(frozen=True)
class Principal:
    actor_id: str
    active: bool
    roles: frozenset[str]
    permissions: frozenset[str]
    is_service: bool = False
    team_id: Optional[str] = None


@dataclass(frozen=True)
class AuditEntry:
    audit_id: str; timestamp: float; actor_id: str; actor_type: str
    action: str; resource: str; decision: str; reason: str
    policy_version: str; evidence_refs: tuple[str,...] = ()


class AuditLog:
    """Append-only API; durable storage and tamper evidence require a production adapter."""
    def __init__(self):
        self._entries = []; self._lock = threading.RLock()

    def append(self, actor_id, actor_type, action, resource, decision, reason,
               evidence_refs=(), policy_version="1"):
        if not actor_id or actor_type not in {"human","service","system"}:
            raise ValueError("verified actor identity and actor_type are mandatory")
        entry = AuditEntry(str(uuid.uuid4()), time.time(), actor_id, actor_type,
                           action, resource, decision.value, reason, policy_version,
                           tuple(evidence_refs))
        with self._lock: self._entries.append(entry)
        return entry

    def snapshot(self):
        with self._lock: return tuple(self._entries)


class StarkCoreV2:
    """Fail-closed kernel. ALLOW requires live state, permission and resource ACL."""
    def __init__(self, token_service=None):
        self.tokens = token_service; self.audit = AuditLog()
        self._principals = {}; self._explicit_denies = set(); self._resource_acl = set()
        self._policy_version = "1"
        self._lock = threading.RLock()

    def register_principal(self, principal):
        if not principal.actor_id: raise ValueError("actor_id required")
        with self._lock: self._principals[principal.actor_id] = principal

    def grant(self, actor_id, action, resource):
        with self._lock: self._resource_acl.add((actor_id, action, resource))

    def deny(self, actor_id, action, resource):
        with self._lock: self._explicit_denies.add((actor_id, action, resource))

    def _record(self, actor_id, actor_type, action, resource, decision, reason, evidence_refs=()):
        self.audit.append(actor_id, actor_type, action, resource, decision, reason,
                          evidence_refs, self._policy_version)

    def revoke_policy_deny(self, admin_id, actor_id, action, resource, reason, evidence_ref):
        with self._lock:
            admin = self._principals.get(admin_id)
            if admin is None or not admin.active or "policy:revoke" not in admin.permissions or not reason or not evidence_ref:
                self._record(admin_id or "system:security", "human" if admin_id else "system",
                             "policy:revoke", resource, Decision.DENY, "policy-admin authority, reason and evidence required")
                return False
            self._explicit_denies.discard((actor_id, action, resource))
            self._policy_version = str(int(self._policy_version)+1)
            self._record(admin_id, "service" if admin.is_service else "human",
                         "policy:revoke", resource, Decision.ALLOW, reason, (evidence_ref,))
            return True

    def authorize(self, actor_id, action, resource):
        with self._lock:
            principal = self._principals.get(actor_id)
            actor_type = "system" if principal is None else ("service" if principal.is_service else "human")
            audit_actor = actor_id or "system:unknown"
            if principal is None:
                self._record(audit_actor, "system", action, resource, Decision.UNKNOWN, "principal state unavailable")
                return Decision.UNKNOWN
            if not principal.active:
                self._record(actor_id, actor_type, action, resource, Decision.DENY, "principal inactive")
                return Decision.DENY
            if (actor_id, action, resource) in self._explicit_denies:
                self._record(actor_id, actor_type, action, resource, Decision.DENY, "explicit policy denial")
                return Decision.DENY
            if action not in principal.permissions:
                self._record(actor_id, actor_type, action, resource, Decision.DENY, "permission absent from live principal state")
                return Decision.DENY
            if (actor_id, action, resource) not in self._resource_acl:
                self._record(actor_id, actor_type, action, resource, Decision.DENY, "no resource-specific ACL grant")
                return Decision.DENY
            self._record(actor_id, actor_type, action, resource, Decision.ALLOW, "live permission and resource ACL grant")
            return Decision.ALLOW

    def authorize_token(self, token, expected_aud, action, resource, consume=False):
        if self.tokens is None: return Decision.UNKNOWN
        claims = self.tokens.verify(token, expected_aud=expected_aud, consume=consume)
        if claims is None: return Decision.INVALID
        principal = self._principals.get(claims.sub)
        if principal is None or principal.is_service != claims.is_service: return Decision.UNKNOWN
        return self.authorize(claims.sub, action, resource)

    def query_audit(self, requester_id):
        principal = self._principals.get(requester_id)
        if principal is None or not principal.active or "audit:read" not in principal.permissions:
            raise PermissionError("audit read not authorized")
        return self.audit.snapshot()

    @staticmethod
    def evaluate_evidence(evidence_present, independently_verified):
        if not evidence_present or independently_verified is None: return "UNKNOWN"
        return "VERIFIED" if independently_verified else "REFUTED"
