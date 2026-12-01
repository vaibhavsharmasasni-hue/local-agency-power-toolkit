"""VAM MCP 006: owner-only, read-only LOCAL acceptance bridge.

Standalone MCP SDK process. No backend code changes, no outbound tunnel.
OAuth credentials and grants are process-local and expire. Restart revokes all.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import getpass
import hashlib
import hmac
import html
import json
import logging
import os
import re
import secrets
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl, parse_qs

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.auth.provider import (
    AccessToken, AuthorizationCode, AuthorizationParams, RefreshToken,
    AuthorizeError, RegistrationError, TokenError,
)
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.transport_security import TransportSecuritySettings
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from mcp.types import ToolAnnotations
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, PlainTextResponse, JSONResponse

LOCAL_BASE = "http://127.0.0.1:8002"
EXPECTED_PUBLIC_BASE = "https://desktop-mcrdme9.tail1de630.ts.net:8443"
BASE = os.environ.get("VAM_MCP_PUBLIC_BASE", LOCAL_BASE).rstrip("/")
if BASE not in {LOCAL_BASE, EXPECTED_PUBLIC_BASE}:
    raise RuntimeError("Unapproved MCP issuer; do not infer it from request headers")
REMOTE = BASE != LOCAL_BASE
ISSUER = BASE + "/"
HOST = urlsplit(BASE).netloc
RESOURCE = BASE + "/mcp"
BACKEND = "http://127.0.0.1:8001"
SCOPE = "vam:read"
LOCAL_CALLBACK = "http://127.0.0.1:9999/callback"
# Remote mode allows only the documented stable ChatGPT OAuth callback.
CHATGPT_CALLBACK = "https://chatgpt.com/connector_platform_oauth_redirect"
CALLBACKS = {CHATGPT_CALLBACK} if REMOTE else {LOCAL_CALLBACK}
AUDIT = logging.getLogger("vam.mcp.audit")
OWNER_PATH = Path(__file__).resolve().parents[3] / ".mcp-venv" / "vam_owner_identity.json"
DCR_PATH = OWNER_PATH.with_name("vam_approved_oauth_clients.dpapi")
SEC_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
}

@dataclass(frozen=True)
class Owner:
    email: str
    subject: str
    tenant: str

@dataclass(frozen=True)
class Identity:
    owner: Owner
    expires: int

class AuthFailure(Exception):
    pass

def digest(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def safe_eq(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))

def checked_owner(d: dict) -> Owner:
    fields = [d.get(k) for k in ("email", "subject", "tenant")]
    if any(not isinstance(v, str) or not v.strip() or len(v) > 256 for v in fields):
        raise AuthFailure("Invalid enrolled identity")
    return Owner(*fields)

class Backend:
    """Only the fixed loopback backend is trusted; no client-supplied URLs."""
    async def get(self, path: str) -> dict:
        if path not in {"/health", "/openapi.json"}:
            raise AuthFailure("Route not allowlisted")
        async with httpx.AsyncClient(base_url=BACKEND, timeout=10, trust_env=False,
                                     follow_redirects=False) as c:
            r = await c.get(path)
            r.raise_for_status()
            if len(r.content) > 8_000_000:
                raise AuthFailure("Backend result too large")
            data = r.json()
            if not isinstance(data, dict):
                raise AuthFailure("Unexpected backend response")
            return data

    async def authenticate(self, username: str, password: str) -> Identity:
        """Use the *actual uploaded backend contract*: JSON username/password.
        The upstream access token is consumed only on loopback and never saved,
        returned to MCP clients, or accepted as an MCP bearer token.
        """
        try:
            async with httpx.AsyncClient(base_url=BACKEND, timeout=15, trust_env=False,
                                         follow_redirects=False) as c:
                r = await c.post("/api/v1/auth/login", json={
                    "username": username, "password": password,
                })
                if r.status_code != 200:
                    AUDIT.warning("backend_login_rejected HTTP=%s", r.status_code)
                    raise AuthFailure(f"Backend login rejected (HTTP {r.status_code})")
                d = r.json()
                token = d["access_token"]
                if not isinstance(token, str) or len(token) > 8192:
                    raise AuthFailure("Invalid upstream token")
                # Uploaded auth service generates payload.signature, not a JWT.
                # Trust claims ONLY from successful direct loopback login, and
                # confirm token acceptance at the actual /me endpoint.
                packed, _ = token.split(".")
                claims = json.loads(base64.urlsafe_b64decode(packed + "=" * (-len(packed) % 4)))
                me = await c.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + token})
                if me.status_code != 200:
                    raise AuthFailure(f"Backend identity check rejected (HTTP {me.status_code})")
                profile = me.json()
                if str(d.get("role", "")).lower() != "admin" or str(profile.get("role", "")).lower() != "admin" or str(claims.get("role", "")).lower() != "admin":
                    raise AuthFailure("An existing active VAM admin account is required")
                email = profile.get("username")
                if not isinstance(email, str) or not safe_eq(email.casefold(), str(d.get("username", "")).casefold()) or not safe_eq(email.casefold(), username.casefold()):
                    raise AuthFailure("Owner identity does not match")
                owner = checked_owner({"email": email.casefold(), "subject": claims.get("sub"), "tenant": claims.get("tid")})
                expires = int(claims["exp"])
                if expires <= time.time() or str(claims.get("tenant_id", owner.tenant)) != owner.tenant:
                    raise AuthFailure("Invalid upstream tenant or expiry")
                return Identity(owner, expires)
        except AuthFailure:
            raise
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            raise AuthFailure("Backend connection or authentication response failed") from None

@dataclass(frozen=True)
class Pending:
    client_id: str
    params: AuthorizationParams
    expires: float

class Code(AuthorizationCode):
    tenant: str
    grant: str
    upstream_exp: int

class Refresh(RefreshToken):
    tenant: str
    grant: str
    upstream_exp: int
    resource: str
    issuer: str

class Access(AccessToken):
    tenant: str
    grant: str
    issuer: str

class ProtectedClientStore:
    """Windows user-scoped DPAPI, only owner-approved OAuth clients persisted.
    No VAM password, upstream session token, MCP access token or refresh token.
    Fail closed on load/identity mismatch. Atomic replacement.
    """
    def __init__(self, owner):
        self.owner = owner
        import win32crypt
        self.crypto = win32crypt
    def load(self):
        if not DCR_PATH.exists():
            return {}
        _, raw = self.crypto.CryptUnprotectData(DCR_PATH.read_bytes(),None,None,None,1)
        d = json.loads(raw)
        if d.get("issuer")!=ISSUER or d.get("owner")!=self.owner.__dict__:
            raise RuntimeError("Stored OAuth client identity/issuer mismatch")
        result = {x["client_id"]:OAuthClientInformationFull.model_validate(x) for x in d["clients"]}
        if len(result)>8 or any(not c.client_secret or not c.redirect_uris or set(map(str,c.redirect_uris))!=CALLBACKS for c in result.values()):
            raise RuntimeError("Stored OAuth client policy mismatch")
        return result
    def save(self, clients):
        if len(clients)>8:
            raise RuntimeError("Approved OAuth client limit reached")
        raw=json.dumps({"issuer":ISSUER,"owner":self.owner.__dict__,"clients":[x.model_dump(mode="json") for x in clients.values()]}).encode()
        encrypted=self.crypto.CryptProtectData(raw,"VAM OAuth clients",None,None,None,1)
        tmp=DCR_PATH.with_name(DCR_PATH.name+"."+secrets.token_hex(8)+".tmp")
        tmp.write_bytes(encrypted)
        os.replace(tmp,DCR_PATH)

class Provider:
    """One process, bounded stores, hashed grant handles, atomic consume.
    SDK supplies discovery, redirect validation, PKCE and token HTTP handlers.
    """
    def __init__(self, owner: Owner, backend: Backend, client_store=None):
        self.owner, self.backend = owner, backend
        self.client_store = client_store
        self.clients: dict[str, OAuthClientInformationFull] = client_store.load() if client_store else {}
        self.approved_clients = set(self.clients)
        self.unapproved_until = {}
        self.registration_attempts = deque()
        self.pending: dict[str, Pending] = {}
        self.codes: dict[str, Code] = {}
        self.access: dict[str, Access] = {}
        self.refresh: dict[str, Refresh] = {}
        self.login_attempts = deque()

    def prune(self):
        now = time.time()
        for store, expiry in ((self.pending, lambda v:v.expires),
                              (self.codes, lambda v:v.expires_at),
                              (self.access, lambda v:v.expires_at or 0),
                              (self.refresh, lambda v:v.expires_at or 0)):
            for k in [k for k,v in store.items() if expiry(v) <= now]:
                del store[k]
        for key in [k for k,v in self.unapproved_until.items() if v <= now]:
            self.clients.pop(key,None)
            self.unapproved_until.pop(key,None)
        for key in [k for k,v in self.clients.items()
                    if v.client_secret_expires_at and v.client_secret_expires_at <= now]:
            del self.clients[key]
            self.approved_clients.discard(key)
            self.unapproved_until.pop(key,None)

    async def get_client(self, client_id):
        self.prune()
        return self.clients.get(client_id)

    async def register_client(self, client_info):
        self.prune()
        now=time.monotonic()
        while self.registration_attempts and self.registration_attempts[0]<now-60:
            self.registration_attempts.popleft()
        if (len(self.registration_attempts)>=10 or len(self.clients) >= 32 or not client_info.client_id or
            not client_info.redirect_uris or
            any(str(u) not in CALLBACKS for u in client_info.redirect_uris) or
            client_info.token_endpoint_auth_method not in {"client_secret_post", "client_secret_basic"} or
            set((client_info.scope or "").split()) != {SCOPE} or
            set(client_info.grant_types) != {"authorization_code", "refresh_token"} or
            set(client_info.response_types) != {"code"}):
            raise RegistrationError("invalid_client_metadata", "Only approved local callback and read-only OAuth client allowed")
        self.registration_attempts.append(now)
        self.clients[client_info.client_id] = client_info
        self.unapproved_until[client_info.client_id]=time.time()+600
        AUDIT.info("client_registered")

    async def authorize(self, client, params):
        self.prune()
        if (len(self.pending) >= 64 or not params.state or len(params.state)>512 or
            not re.fullmatch(r"[A-Za-z0-9_-]{43}", params.code_challenge) or
            str(params.redirect_uri) not in CALLBACKS or
            set(params.scopes or [SCOPE]) != {SCOPE} or
            params.resource != RESOURCE):
            raise AuthorizeError("invalid_request", "State, S256, approved redirect, exact resource and vam:read required")
        handle = secrets.token_urlsafe(32)
        self.pending[digest(handle)] = Pending(client.client_id, params, time.time()+300)
        return BASE + "/owner/consent?request=" + handle

    async def consent(self, request: Request):
        self.prune()
        if request.method == "GET":
            handle = request.query_params.get("request","")
            p = self.pending.get(digest(handle))
            if not p:
                return PlainTextResponse("Consent request expired", 400, headers=SEC_HEADERS)
            body = (
                "<!doctype html><meta charset=utf-8><title>VAM MCP consent</title>"
                "<h1>VAM AI Agency — local read-only access</h1>"
                "<p>Approve the four diagnostic tools. No calls, payments, messages or CRM changes.</p>"
                "<p>Use your existing VAM admin account.</p>"
                '<form method="post" action="/owner/consent">'
                f'<input type="hidden" name="request" value="{html.escape(handle, quote=True)}">'
                '<label>Email <input type="email" name="username" required autocomplete="username"></label><br>'
                '<label>Password <input type="password" name="password" required autocomplete="current-password"></label><br>'
                '<button type="submit">Sign in and approve read-only access</button></form>'
            )
            response = HTMLResponse(body, headers=SEC_HEADERS)
            response.set_cookie("vam_consent",handle,max_age=300,httponly=True,samesite="strict",secure=REMOTE,path="/owner/consent")
            return response
        if request.headers.get("origin") not in {None,BASE}:
            return PlainTextResponse("Origin rejected",403,headers=SEC_HEADERS)
        if request.headers.get("content-type","").split(";")[0] != "application/x-www-form-urlencoded":
            return PlainTextResponse("Form required",415,headers=SEC_HEADERS)
        raw = await request.body()
        if len(raw) > 8192:
            return PlainTextResponse("Request too large",413,headers=SEC_HEADERS)
        form = await request.form()
        handle = str(form.get("request",""))
        # Single-use pending request + strict same-site cookie prevents reuse/CSRF.
        if not handle or not safe_eq(handle,request.cookies.get("vam_consent","")):
            return PlainTextResponse("Consent session mismatch",403,headers=SEC_HEADERS)
        p = self.pending.pop(digest(handle),None)
        if not p or p.expires <= time.time() or p.client_id not in self.clients:
            return PlainTextResponse("Consent request expired",400,headers=SEC_HEADERS)
        now = time.monotonic()
        while self.login_attempts and self.login_attempts[0] < now-60:
            self.login_attempts.popleft()
        if len(self.login_attempts)>=5:
            return PlainTextResponse("Too many attempts",429,headers=SEC_HEADERS)
        self.login_attempts.append(now)
        username,password = str(form.get("username","")),str(form.get("password",""))
        try:
            if not safe_eq(username.casefold(),self.owner.email) or not password or len(password)>1024:
                raise AuthFailure("Owner login required")
            identity = await self.backend.authenticate(username,password)
            if identity.owner != self.owner:
                raise AuthFailure("Enrolled owner or tenant mismatch")
        except AuthFailure:
            AUDIT.warning("owner_consent_denied")
            return PlainTextResponse("Owner login failed. Restart authorization to retry.",401,headers=SEC_HEADERS)
        self.prune()
        if p.client_id not in self.clients:
            return PlainTextResponse("Client registration expired",400,headers=SEC_HEADERS)
        if p.client_id not in self.approved_clients:
            if len(self.approved_clients)>=8:
                return PlainTextResponse("Approved client capacity reached",503,headers=SEC_HEADERS)
            if self.client_store:
                try:
                    self.client_store.save({k:self.clients[k] for k in self.approved_clients|{p.client_id}})
                except Exception:
                    AUDIT.error("approved_client_persistence_failed")
                    return PlainTextResponse("Client security storage unavailable",503,headers=SEC_HEADERS)
            self.approved_clients.add(p.client_id)
            self.unapproved_until.pop(p.client_id,None)
        if len(self.codes)>=64 or identity.expires<=time.time():
            return PlainTextResponse("Authorization capacity or session expired",503,headers=SEC_HEADERS)
        code=secrets.token_urlsafe(32); params=p.params
        self.codes[digest(code)] = Code(code=digest(code),scopes=[SCOPE],expires_at=min(time.time()+60,identity.expires),
            client_id=p.client_id,code_challenge=params.code_challenge,redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,resource=RESOURCE,
            subject=self.owner.subject,tenant=self.owner.tenant,grant=secrets.token_urlsafe(24),upstream_exp=identity.expires)
        uri=urlsplit(str(params.redirect_uri))
        query=parse_qsl(uri.query,keep_blank_values=True)+[("code",code),("state",params.state),("iss",ISSUER)]
        response=RedirectResponse(urlunsplit(uri._replace(query=urlencode(query))),status_code=302,headers=SEC_HEADERS)
        response.delete_cookie("vam_consent",path="/owner/consent",secure=REMOTE,httponly=True,samesite="strict")
        AUDIT.info("owner_consent_approved")
        return response

    def issue(self, client, grant, upstream_exp):
        self.prune()
        now=int(time.time()); expiry=min(now+600,upstream_exp)
        if expiry<=now or len(self.access)>=128 or len(self.refresh)>=128:
            raise TokenError("invalid_grant","Expired grant or capacity reached")
        at,rt=secrets.token_urlsafe(32),secrets.token_urlsafe(32)
        self.access[digest(at)]=Access(token=digest(at),client_id=client,scopes=[SCOPE],expires_at=expiry,
            resource=RESOURCE,subject=self.owner.subject,tenant=self.owner.tenant,grant=grant,issuer=ISSUER,
            claims={"iss":ISSUER,"aud":RESOURCE,"tenant":self.owner.tenant})
        self.refresh[digest(rt)]=Refresh(token=digest(rt),client_id=client,scopes=[SCOPE],expires_at=min(now+3600,upstream_exp),
            resource=RESOURCE,subject=self.owner.subject,tenant=self.owner.tenant,grant=grant,issuer=ISSUER,upstream_exp=upstream_exp)
        AUDIT.info("oauth_tokens_issued")
        return OAuthToken(access_token=at,refresh_token=rt,expires_in=expiry-now,scope=SCOPE)

    async def load_authorization_code(self,client,authorization_code):
        self.prune()
        item=self.codes.get(digest(authorization_code))
        return item if item and item.client_id==client.client_id else None

    async def exchange_authorization_code(self,client,authorization_code):
        # No await between verify and consume: atomic within the single event loop.
        item=self.codes.pop(authorization_code.code,None)
        if item!=authorization_code or item.expires_at<=time.time() or item.client_id!=client.client_id or item.resource!=RESOURCE or item.tenant!=self.owner.tenant or item.subject!=self.owner.subject:
            raise TokenError("invalid_grant","Authorization code expired, invalid or consumed")
        return self.issue(item.client_id,item.grant,item.upstream_exp)

    async def load_refresh_token(self,client,refresh_token):
        self.prune()
        item=self.refresh.get(digest(refresh_token))
        return item if item and item.client_id==client.client_id else None

    async def exchange_refresh_token(self,client,refresh_token,scopes):
        item=self.refresh.pop(refresh_token.token,None)
        if item!=refresh_token or item.expires_at<=time.time() or item.client_id!=client.client_id or item.issuer!=ISSUER or item.resource!=RESOURCE or item.tenant!=self.owner.tenant or item.subject!=self.owner.subject or set(scopes)!={SCOPE}:
            raise TokenError("invalid_grant","Refresh grant invalid or consumed")
        self.revoke_grant(item.grant)
        return self.issue(item.client_id,item.grant,item.upstream_exp)

    async def load_access_token(self,token):
        self.prune()
        item=self.access.get(digest(token))
        if (not item or item.client_id not in self.clients or item.expires_at<=time.time() or
            item.issuer!=ISSUER or item.resource!=RESOURCE or item.tenant!=self.owner.tenant or
            item.subject!=self.owner.subject or item.claims!={"iss":ISSUER,"aud":RESOURCE,"tenant":self.owner.tenant}):
            return None
        return item.model_copy(update={"token":token})

    def revoke_grant(self,grant):
        for store in (self.access,self.refresh):
            for key in [k for k,v in store.items() if v.grant==grant]:
                del store[key]

    async def revoke_token(self,token):
        self.revoke_grant(token.grant)
        AUDIT.info("oauth_grant_revoked")

def route_evidence(schema):
    paths=schema.get("paths",{})
    if not isinstance(paths,dict):
        raise AuthFailure("OpenAPI paths missing")
    return [{"method":method.upper(),"path":path,"operation":str(op.get("operationId",""))}
            for path,methods in sorted(paths.items()) if isinstance(methods,dict)
            for method,op in methods.items() if method in {"get","post","put","patch","delete"} and isinstance(op,dict)]

def create_server(owner: Owner, backend: Backend | None = None, client_store=None):
    backend=backend or Backend()
    provider=Provider(owner,backend,client_store)
    auth_extra={"validate_token_resource": True} if "validate_token_resource" in AuthSettings.model_fields else {}
    mcp=FastMCP("VAM AI Agency",instructions="Owner-only local diagnostic integration. Read-only. No active calls, payments or messages.",
        host="127.0.0.1",port=8002,streamable_http_path="/mcp",json_response=True,stateless_http=True,
        auth_server_provider=provider,
        auth=AuthSettings(issuer_url=ISSUER,resource_server_url=RESOURCE,required_scopes=[SCOPE],**auth_extra,
            client_registration_options=ClientRegistrationOptions(enabled=True,valid_scopes=[SCOPE],default_scopes=[SCOPE],client_secret_expiry_seconds=None),
            revocation_options=RevocationOptions(enabled=True)),
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=True,
            allowed_hosts=[HOST],allowed_origins=[BASE,"https://chatgpt.com"] if REMOTE else [BASE]))
    def authorized():
        a=get_access_token()
        if not isinstance(a,Access) or a.subject!=owner.subject or a.tenant!=owner.tenant or a.issuer!=ISSUER or a.resource!=RESOURCE or SCOPE not in a.scopes:
            raise AuthFailure("Read-only owner authorization required")
    async def safe_get(path):
        try:
            return await backend.get(path)
        except (httpx.HTTPError,ValueError,AuthFailure):
            raise AuthFailure("VAM backend diagnostic request failed") from None
    annotation=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False,idempotentHint=True)
    @mcp.tool(annotations=annotation,meta={"securitySchemes":[{"type":"oauth2","scopes":[SCOPE]}]})
    async def vam_health_check() -> dict:
        """Read the actual local VAM backend health endpoint. Not agent readiness."""
        authorized()
        d=await safe_get("/health")
        AUDIT.info("tool=health")
        return {k:d[k] for k in ("status","service","stage") if k in d}
    @mcp.tool(annotations=annotation,meta={"securitySchemes":[{"type":"oauth2","scopes":[SCOPE]}]})
    async def vam_status() -> dict:
        """Get live backend health, version and registered API operations."""
        authorized()
        d=await safe_get("/health"); schema=await safe_get("/openapi.json")
        AUDIT.info("tool=status")
        return {"health":{k:d[k] for k in ("status","service","stage") if k in d},
                "version":schema.get("info",{}).get("version"),
                "registered_operations":len(route_evidence(schema)),
                "scope":"localhost diagnostics; not commercial readiness"}
    @mcp.tool(annotations=annotation,meta={"securitySchemes":[{"type":"oauth2","scopes":[SCOPE]}]})
    async def vam_capabilities() -> dict:
        """List actual registered API routes. Registration is not proof of functional acceptance."""
        authorized()
        routes=route_evidence(await safe_get("/openapi.json"))
        AUDIT.info("tool=capabilities")
        return {"registered_operations":len(routes),"routes":routes,"evidence":"live OpenAPI schema"}
    @mcp.tool(annotations=annotation,meta={"securitySchemes":[{"type":"oauth2","scopes":[SCOPE]}]})
    async def vam_agent_status() -> dict:
        """Discover registered Lead Hunter and Sales Expert API surfaces; never invent running state."""
        authorized()
        routes=route_evidence(await safe_get("/openapi.json"))
        result={}
        for label,needles in (("Lead Hunter",("lead-hunter","lead_hunter","leadhunter","research")),("Sales Expert",("sales-expert","sales_expert","salesexpert"))):
            matches=[r for r in routes if any(n in (r["path"]+" "+r["operation"]).lower() for n in needles)]
            result[label]={"registered_route_evidence":matches,"runtime_status":"NOT_VERIFIED"}
        AUDIT.info("tool=agent_status")
        return {"agents":result,"limitation":"Actual agent runtime and tenant-scoped status endpoints were not supplied for audit. Route discovery only."}
    @mcp.custom_route("/owner/consent",methods=["GET","POST"])
    async def consent(request:Request):
        return await provider.consent(request)
    return mcp,provider

class LocalOnly:
    """Fixed issuer, loopback-only listener, strict proxy headers, bounded body.
    No authentication or tenant identity derived from proxy headers.
    """
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            return await self.app(scope,receive,send)
        headers=dict(scope.get("headers",[]))
        client=(scope.get("client") or ("",0))[0]
        if client not in {"127.0.0.1","::1"}:
            return await PlainTextResponse("Loopback transport only",403)(scope,receive,send)
        if REMOTE:
            # Host must identify the configured public endpoint. Permit proxy
            # implementations which rewrite Host to loopback but supply exact
            # X-Forwarded-Host. No identity/auth claims are accepted from headers.
            expected=HOST.encode()
            forwarded_host=headers.get(b"x-forwarded-host")
            forwarded_proto=headers.get(b"x-forwarded-proto")
            raw_host=headers.get(b"host")
            if (forwarded_proto!=b"https" or forwarded_host not in {None,expected} or
                not (raw_host==expected or (raw_host==b"127.0.0.1:8002" and forwarded_host==expected)) or b"forwarded" in headers):
                return await PlainTextResponse("Invalid HTTPS proxy boundary",403)(scope,receive,send)
            scope=dict(scope)
            scope["scheme"]="https"
            scope["headers"]=[(k,v) for k,v in scope.get("headers",[]) if k!=b"host"]+[(b"host",expected)]
        elif headers.get(b"host")!=HOST.encode() or any(k in headers for k in (b"forwarded",b"x-forwarded-for",b"x-forwarded-host",b"x-forwarded-proto")):
            return await PlainTextResponse("Local access only",403)(scope,receive,send)
        # Add exact RFC 9207 issuer to redirects back to the approved client.
        # The internal owner-consent redirect stays unchanged.
        original_send=send
        async def oauth_send(message):
            if message["type"]=="http.response.start" and scope.get("path") in {"/authorize","/owner/consent"}:
                replacement=[]
                for k,v in message.get("headers",[]):
                    if k==b"location":
                        u=urlsplit(v.decode())
                        clean=urlunsplit(u._replace(query="",fragment=""))
                        if clean in CALLBACKS:
                            params=[(a,b) for a,b in parse_qsl(u.query,keep_blank_values=True) if a!="iss"]
                            params.append(("iss",ISSUER))
                            v=urlunsplit(u._replace(query=urlencode(params))).encode()
                    replacement.append((k,v))
                message=dict(message,headers=replacement)
            await original_send(message)
        send=oauth_send
        # Hard cap even for chunked bodies.
        if scope.get("method") in {"POST","PUT","PATCH"}:
            chunks=[];total=0
            while True:
                msg=await receive()
                if msg["type"]=="http.disconnect": return
                total+=len(msg.get("body",b""))
                if total>1_000_000:
                    return await PlainTextResponse("Request too large",413)(scope,receive,send)
                chunks.append(msg)
                if not msg.get("more_body",False): break
            if scope.get("path")=="/token":
                try:
                    fields=parse_qs(b"".join(x.get("body",b"") for x in chunks).decode("utf-8"),max_num_fields=50)
                except (ValueError,UnicodeError):
                    return await JSONResponse({"error":"invalid_request"},400)(scope,receive,send)
                if fields.get("resource") != [RESOURCE]:
                    return await JSONResponse({"error":"invalid_target"},400)(scope,receive,send)
                if fields.get("grant_type")==["authorization_code"] and not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}", fields.get("code_verifier",[""])[0]):
                    return await JSONResponse({"error":"invalid_request"},400)(scope,receive,send)
            async def replay():
                return chunks.pop(0) if chunks else await receive()
            return await self.app(scope,replay,send)
        return await self.app(scope,receive,send)

def create_http_app(mcp):
    from mcp.server.auth.routes import build_metadata
    from starlette.routing import Route
    app=mcp.streamable_http_app()
    settings=mcp.settings.auth
    metadata=build_metadata(settings.issuer_url,settings.service_documentation_url,
                            settings.client_registration_options,settings.revocation_options).model_dump(mode="json",exclude_none=True)
    metadata["issuer"]=ISSUER
    metadata["authorization_response_iss_parameter_supported"]=True
    async def auth_metadata(request):
        return JSONResponse(metadata,headers={"Cache-Control":"no-store"})
    for i,route in enumerate(app.routes):
        if getattr(route,"path",None)=="/.well-known/oauth-authorization-server":
            app.router.routes[i]=Route(route.path,auth_metadata,methods=["GET"])
            break
    else:
        raise RuntimeError("SDK authorization metadata route missing")
    return LocalOnly(app)

async def enroll():
    if OWNER_PATH.exists():
        raise SystemExit("Owner already enrolled. Existing identity preserved; no automatic replacement.")
    username=input("Existing VAM admin email: ").strip()
    password=getpass.getpass("Existing VAM admin password (not displayed): ")
    identity=await Backend().authenticate(username,password)
    OWNER_PATH.parent.mkdir(parents=True,exist_ok=True)
    with OWNER_PATH.open("x",encoding="utf-8") as f:
        json.dump({"email":identity.owner.email,"subject":identity.owner.subject,"tenant":identity.owner.tenant},f)
    print("OWNER_ENROLLMENT: PASS (identity only; password and tokens not saved)")

def main():
    p=argparse.ArgumentParser();p.add_argument("--enroll",action="store_true");args=p.parse_args()
    logging.basicConfig(level=logging.INFO,format="%(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if args.enroll:
        try: asyncio.run(enroll())
        except AuthFailure as e: raise SystemExit(str(e))
        return
    if not OWNER_PATH.is_file(): raise SystemExit("Enroll existing VAM admin first: server.py --enroll")
    owner=checked_owner(json.loads(OWNER_PATH.read_text(encoding="utf-8")))
    mcp,_=create_server(owner,client_store=ProtectedClientStore(owner) if REMOTE else None)
    import uvicorn
    print("VAM MCP:", BASE, "owner read-only OAuth; tokens expire/restart revokes sessions",flush=True)
    uvicorn.run(create_http_app(mcp),host="127.0.0.1",port=8002,
                proxy_headers=False,access_log=False,log_level="info")

if __name__=="__main__":
    main()
