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

BASE = "http://127.0.0.1:8002"
RESOURCE = BASE + "/mcp"
BACKEND = "http://127.0.0.1:8001"
SCOPE = "vam:read"
LOCAL_CALLBACK = "http://127.0.0.1:9999/callback"
# This local acceptance build does not accept public redirect targets.
# Configure exact ChatGPT callback only after local certification and HTTPS setup.
CALLBACKS = {LOCAL_CALLBACK}
AUDIT = logging.getLogger("vam.mcp.audit")
OWNER_PATH = Path(__file__).resolve().parents[3] / ".mcp-venv" / "vam_owner_identity.json"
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

class Provider:
    """One process, bounded stores, hashed grant handles, atomic consume.
    SDK supplies discovery, redirect validation, PKCE and token HTTP handlers.
    """
    def __init__(self, owner: Owner, backend: Backend):
        self.owner, self.backend = owner, backend
        self.clients: dict[str, OAuthClientInformationFull] = {}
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
        for key in [k for k,v in self.clients.items()
                    if v.client_secret_expires_at and v.client_secret_expires_at <= now]:
            del self.clients[key]

    async def get_client(self, client_id):
        self.prune()
        return self.clients.get(client_id)

    async def register_client(self, client_info):
        self.prune()
        if (len(self.clients) >= 32 or not client_info.client_id or
            not client_info.redirect_uris or
            any(str(u) not in CALLBACKS for u in client_info.redirect_uris) or
            client_info.token_endpoint_auth_method not in {"client_secret_post", "client_secret_basic"} or
            set((client_info.scope or "").split()) != {SCOPE} or
            set(client_info.grant_types) != {"authorization_code", "refresh_token"} or
            set(client_info.response_types) != {"code"}):
            raise RegistrationError("invalid_client_metadata", "Only approved local callback and read-only OAuth client allowed")
        self.clients[client_info.client_id] = client_info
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
            response.set_cookie("vam_consent",handle,max_age=300,httponly=True,samesite="strict",secure=False,path="/owner/consent")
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
        if len(self.codes)>=64 or identity.expires<=time.time():
            return PlainTextResponse("Authorization capacity or session expired",503,headers=SEC_HEADERS)
        code=secrets.token_urlsafe(32); params=p.params
        self.codes[digest(code)] = Code(code=digest(code),scopes=[SCOPE],expires_at=min(time.time()+60,identity.expires),
            client_id=p.client_id,code_challenge=params.code_challenge,redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,resource=RESOURCE,
            subject=self.owner.subject,tenant=self.owner.tenant,grant=secrets.token_urlsafe(24),upstream_exp=identity.expires)
        uri=urlsplit(str(params.redirect_uri))
        query=parse_qsl(uri.query,keep_blank_values=True)+[("code",code),("state",params.state)]
        response=RedirectResponse(urlunsplit(uri._replace(query=urlencode(query))),status_code=302,headers=SEC_HEADERS)
        response.delete_cookie("vam_consent",path="/owner/consent")
        AUDIT.info("owner_consent_approved")
        return response

    def issue(self, client, grant, upstream_exp):
        self.prune()
        now=int(time.time()); expiry=min(now+600,upstream_exp)
        if expiry<=now or len(self.access)>=128 or len(self.refresh)>=128:
            raise TokenError("invalid_grant","Expired grant or capacity reached")
        at,rt=secrets.token_urlsafe(32),secrets.token_urlsafe(32)
        self.access[digest(at)]=Access(token=digest(at),client_id=client,scopes=[SCOPE],expires_at=expiry,
            resource=RESOURCE,subject=self.owner.subject,tenant=self.owner.tenant,grant=grant,issuer=BASE,
            claims={"iss":BASE,"aud":RESOURCE,"tenant":self.owner.tenant})
        self.refresh[digest(rt)]=Refresh(token=digest(rt),client_id=client,scopes=[SCOPE],expires_at=min(now+3600,upstream_exp),
            resource=RESOURCE,subject=self.owner.subject,tenant=self.owner.tenant,grant=grant,issuer=BASE,upstream_exp=upstream_exp)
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
        if item!=refresh_token or item.expires_at<=time.time() or item.client_id!=client.client_id or item.issuer!=BASE or item.resource!=RESOURCE or item.tenant!=self.owner.tenant or item.subject!=self.owner.subject or set(scopes)!={SCOPE}:
            raise TokenError("invalid_grant","Refresh grant invalid or consumed")
        self.revoke_grant(item.grant)
        return self.issue(item.client_id,item.grant,item.upstream_exp)

    async def load_access_token(self,token):
        self.prune()
        item=self.access.get(digest(token))
        if (not item or item.client_id not in self.clients or item.expires_at<=time.time() or
            item.issuer!=BASE or item.resource!=RESOURCE or item.tenant!=self.owner.tenant or
            item.subject!=self.owner.subject or item.claims!={"iss":BASE,"aud":RESOURCE,"tenant":self.owner.tenant}):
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

def create_server(owner: Owner, backend: Backend | None = None):
    backend=backend or Backend()
    provider=Provider(owner,backend)
    mcp=FastMCP("VAM AI Agency",instructions="Owner-only local diagnostic integration. Read-only. No active calls, payments or messages.",
        host="127.0.0.1",port=8002,streamable_http_path="/mcp",json_response=True,stateless_http=True,
        auth_server_provider=provider,
        auth=AuthSettings(issuer_url=BASE,resource_server_url=RESOURCE,required_scopes=[SCOPE],
            client_registration_options=ClientRegistrationOptions(enabled=True,valid_scopes=[SCOPE],default_scopes=[SCOPE],client_secret_expiry_seconds=86400),
            revocation_options=RevocationOptions(enabled=True)),
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=True,
            allowed_hosts=["127.0.0.1:8002"],allowed_origins=[BASE]))
    def authorized():
        a=get_access_token()
        if not isinstance(a,Access) or a.subject!=owner.subject or a.tenant!=owner.tenant or a.issuer!=BASE or a.resource!=RESOURCE or SCOPE not in a.scopes:
            raise AuthFailure("Read-only owner authorization required")
    async def safe_get(path):
        try:
            return await backend.get(path)
        except (httpx.HTTPError,ValueError,AuthFailure):
            raise AuthFailure("VAM backend diagnostic request failed") from None
    annotation=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False,idempotentHint=True)
    @mcp.tool(annotations=annotation)
    async def vam_health_check() -> dict:
        """Read the actual local VAM backend health endpoint. Not agent readiness."""
        authorized()
        d=await safe_get("/health")
        AUDIT.info("tool=health")
        return {k:d[k] for k in ("status","service","stage") if k in d}
    @mcp.tool(annotations=annotation)
    async def vam_status() -> dict:
        """Get live backend health, version and registered API operations."""
        authorized()
        d=await safe_get("/health"); schema=await safe_get("/openapi.json")
        AUDIT.info("tool=status")
        return {"health":{k:d[k] for k in ("status","service","stage") if k in d},
                "version":schema.get("info",{}).get("version"),
                "registered_operations":len(route_evidence(schema)),
                "scope":"localhost diagnostics; not commercial readiness"}
    @mcp.tool(annotations=annotation)
    async def vam_capabilities() -> dict:
        """List actual registered API routes. Registration is not proof of functional acceptance."""
        authorized()
        routes=route_evidence(await safe_get("/openapi.json"))
        AUDIT.info("tool=capabilities")
        return {"registered_operations":len(routes),"routes":routes,"evidence":"live OpenAPI schema"}
    @mcp.tool(annotations=annotation)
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
    """Reject unexpected Host, non-loopback callers and bounded request bodies.
    No reverse proxy trust; external tunnel setup needs a separate security review.
    """
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            return await self.app(scope,receive,send)
        headers=dict(scope.get("headers",[]))
        client=(scope.get("client") or ("",0))[0]
        if client not in {"127.0.0.1","::1"} or headers.get(b"host")!=b"127.0.0.1:8002" or any(k in headers for k in (b"forwarded",b"x-forwarded-for",b"x-forwarded-host",b"x-forwarded-proto")):
            return await PlainTextResponse("Local access only",403)(scope,receive,send)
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
    mcp,_=create_server(owner)
    import uvicorn
    print("VAM MCP LOCAL ONLY; owner OAuth; no tunnel; restart invalidates sessions",flush=True)
    uvicorn.run(LocalOnly(mcp.streamable_http_app()),host="127.0.0.1",port=8002,
                proxy_headers=False,access_log=False,log_level="info")

if __name__=="__main__":
    main()
