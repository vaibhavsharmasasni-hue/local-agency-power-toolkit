"""MCP acceptance client. Default: actual Windows server; --isolated: test double.
No credentials/tokens printed. All HTTP requests are loopback.
"""
import argparse
import asyncio
import base64
import getpass
import hashlib
import importlib.metadata
import importlib.util
import json
import logging
import os
import re
import secrets
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

import httpx
from mcp import ClientSession
from mcp.client import streamable_http as sh

BASE=os.environ.get("VAM_MCP_PUBLIC_BASE","http://127.0.0.1:8002").rstrip("/")
REMOTE=BASE.startswith("https://")
RESOURCE=BASE+"/mcp"
ISSUER=BASE+"/"
CALLBACK="https://chatgpt.com/connector_platform_oauth_redirect" if REMOTE else "http://127.0.0.1:9999/callback"
SCOPE="vam:read"
EXPECTED={"vam_health_check","vam_status","vam_capabilities","vam_agent_status"}
checks=[]

def check(name,condition,detail=""):
    if not condition:
        raise AssertionError(f"{name}: FAILED {detail}")
    checks.append(name)
    print(f"PASS {name}: {detail}",flush=True)

def b64(b): return base64.urlsafe_b64encode(b).decode().rstrip("=")

def rpc_init():
    return {"jsonrpc":"2.0","id":1,"method":"initialize","params":{
        "protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"VAM acceptance","version":"1"}}}

async def run_checks(username,password,isolated=False,provider=None,test_transport=None,fixture=None):
    logging.getLogger("httpx").setLevel(logging.WARNING)
    transport=getattr(sh,"streamable_http_client",None) or sh.streamablehttp_client
    proxy_headers={"X-Forwarded-Proto":"https","X-Forwarded-Host":urlsplit(BASE).netloc} if REMOTE and test_transport else {}
    async with httpx.AsyncClient(base_url=BASE,timeout=15,follow_redirects=False,trust_env=False,transport=test_transport,headers=proxy_headers) as c:
        headers={"Accept":"application/json, text/event-stream"}
        r=await c.post("/mcp",json=rpc_init(),headers=headers)
        check("unauthorized MCP",r.status_code==401,f"HTTP {r.status_code}")
        challenge=r.headers.get("www-authenticate","")
        check("protected resource challenge","resource_metadata=" in challenge)
        r=await c.get("/.well-known/oauth-protected-resource/mcp")
        check("resource metadata",r.status_code==200 and r.json()["resource"]==RESOURCE,f"HTTP {r.status_code}")
        check("protected resource issuer exact",r.json()["authorization_servers"]==[ISSUER])
        r=await c.get("/.well-known/oauth-authorization-server")
        meta=r.json()
        check("authorization metadata + PKCE S256",r.status_code==200 and "S256" in meta["code_challenge_methods_supported"],f"HTTP {r.status_code}")
        check("RFC9207 issuer metadata",meta["issuer"]==ISSUER and meta["authorization_response_iss_parameter_supported"] is True)
        check("HTTPS endpoint discovery" if REMOTE else "local endpoint discovery", all(meta[k].startswith(BASE+"/") for k in ("authorization_endpoint","token_endpoint","registration_endpoint")))
        registration={"redirect_uris":[CALLBACK],"token_endpoint_auth_method":"client_secret_post",
                      "grant_types":["authorization_code","refresh_token"],"response_types":["code"],"scope":SCOPE,
                      "client_name":"VAM local acceptance"}
        r=await c.post("/register",json={**registration,"redirect_uris":["https://example.invalid/callback"]})
        check("unapproved redirect rejected",r.status_code==400,f"HTTP {r.status_code}")
        r=await c.post("/register",json={**registration,"scope":"vam:write"})
        check("write scope rejected",r.status_code==400,f"HTTP {r.status_code}")
        r=await c.post("/register",json=registration)
        check("dynamic client registration",r.status_code==201,f"HTTP {r.status_code}")
        client=r.json()
        verifier=secrets.token_urlsafe(48); state=secrets.token_urlsafe(24)
        params={"client_id":client["client_id"],"redirect_uri":CALLBACK,"response_type":"code",
                "code_challenge":b64(hashlib.sha256(verifier.encode()).digest()),"code_challenge_method":"S256",
                "state":state,"scope":SCOPE,"resource":RESOURCE}
        r=await c.get("/authorize",params={**params,"resource":"http://127.0.0.1:9999/mcp"})
        check("wrong resource rejected",r.status_code==302 and "error=" in r.headers.get("location",""))
        check("error redirect issuer",parse_qs(urlsplit(r.headers["location"]).query).get("iss")==[ISSUER])
        r=await c.get("/authorize",params={**params,"code_challenge_method":"plain"})
        check("plain PKCE rejected",r.status_code in {302,400} and ("error=" in r.headers.get("location","") or r.status_code==400))
        r=await c.get("/authorize",params=params)
        check("authorize redirect",r.status_code==302 and r.headers["location"].startswith(BASE+"/owner/consent?"))
        consent_url=r.headers["location"]
        handle=parse_qs(urlsplit(consent_url).query)["request"][0]
        data={"request":handle,"username":username,"password":password}
        r=await c.post("/owner/consent",data=data,headers={"Origin":BASE})
        check("missing consent nonce rejected",r.status_code==403)
        r=await c.get(consent_url)
        nonce_match=re.search(r'name="csrf" value="([A-Za-z0-9_-]{43})"',r.text)
        check("cookie-independent consent form",r.status_code==200 and nonce_match is not None and "set-cookie" not in r.headers)
        check("browser origin policy",r.headers.get("referrer-policy")=="strict-origin")
        data["csrf"]=nonce_match.group(1)
        again=await c.get(consent_url)
        check("same-request repeated GET stable",again.status_code==200 and nonce_match.group(1) in again.text)

        for origin in (None,"null","https://untrusted.invalid"):
            h={} if origin is None else {"Origin":origin}
            bad=await c.post("/owner/consent",data=data,headers=h)
            check("invalid browser origin rejected",bad.status_code==403)
        bad=await c.post("/owner/consent",data={**data,"csrf":secrets.token_urlsafe(32)},headers={"Origin":BASE})
        check("wrong nonce rejected",bad.status_code==403)
        r2=await c.get("/authorize",params={**params,"state":secrets.token_urlsafe(24)})
        second=await c.get(r2.headers["location"])
        check("parallel forms independent",second.status_code==200 and nonce_match.group(1) not in second.text)
        callback_origin=urlsplit(CALLBACK).scheme+"://"+urlsplit(CALLBACK).netloc
        # Re-read the still-pending form; only the allowlisted callback origin is allowed.
        consent=await c.get(consent_url)
        csp=consent.headers.get("content-security-policy","")
        check("consent CSP permits registered callback",callback_origin in csp and "form-action 'self'" in csp and "*" not in csp)
        browser_headers={"Origin":BASE,"Sec-Fetch-Site":"same-origin"}
        r,replay=await asyncio.gather(
            c.post("/owner/consent",data=data,headers=browser_headers),
            c.post("/owner/consent",data=data,headers=browser_headers))
        check("owner backend login / consent",r.status_code==303,f"HTTP {r.status_code}")
        check("exact concurrent duplicates reuse one callback",replay.status_code==303 and replay.headers["location"]==r.headers["location"])
        if isolated:
            check("exactly one authorization code issued",len(provider.codes)==1)
        bad=await c.post("/owner/consent",data={**data,"password":"different-password"},headers=browser_headers)
        check("different credential replay rejected",bad.status_code==403)
        q=parse_qs(urlsplit(r.headers["location"]).query)
        check("OAuth state returned",q["state"][0]==state)
        check("successful callback issuer",q.get("iss")==[ISSUER])
        token_req={"grant_type":"authorization_code","client_id":client["client_id"],"client_secret":client["client_secret"],
                   "redirect_uri":CALLBACK,"code":q["code"][0],"code_verifier":verifier,"resource":RESOURCE}
        r=await c.post("/token",data={**token_req,"code_verifier":secrets.token_urlsafe(48)})
        check("wrong PKCE verifier rejected",r.status_code==400,f"HTTP {r.status_code}")
        r=await c.post("/token",data={**token_req,"resource":"http://127.0.0.1:9999/mcp"})
        check("token wrong audience rejected",r.status_code==400 and r.json().get("error")=="invalid_target",f"HTTP {r.status_code}")
        r=await c.post("/token",data=token_req)
        check("authorization code exchange",r.status_code==200 and r.json()["scope"]==SCOPE,f"HTTP {r.status_code}")
        tokens=r.json(); at=tokens["access_token"]
        r=await c.post("/token",data=token_req)
        check("code replay rejected",r.status_code==400,f"HTTP {r.status_code}")
        after_exchange=await c.post("/owner/consent",data=data,headers=browser_headers)
        check("consent replay after token exchange rejected",after_exchange.status_code==403)

        r=await c.post("/mcp",json=rpc_init(),headers={**headers,"Authorization":"Bearer invalid"})
        check("invalid bearer rejected",r.status_code==401,f"HTTP {r.status_code}")
        async with httpx.AsyncClient(headers={**proxy_headers,"Authorization":"Bearer "+at},timeout=20,trust_env=False,transport=test_transport) as mc:
            import inspect
            if "http_client" in inspect.signature(transport).parameters:
                context=transport(RESOURCE,http_client=mc)
            else:
                context=transport(RESOURCE,headers={"Authorization":"Bearer "+at})
            async with context as (read,write,_):
                async with ClientSession(read,write) as session:
                    init=await session.initialize()
                    check("MCP initialize",init.serverInfo.name=="VAM AI Agency",init.protocolVersion)
                    tools=await session.list_tools()
                    check("exact four MCP tools",set(t.name for t in tools.tools)==EXPECTED,str(len(tools.tools)))
                    check("tool OAuth metadata",all(t.meta and t.meta.get("securitySchemes")==[{"type":"oauth2","scopes":[SCOPE]}] for t in tools.tools))
                    if fixture:
                        real_health=await fixture.get("/health"); real_schema=await fixture.get("/openapi.json")
                    else:
                        async with httpx.AsyncClient(timeout=10,trust_env=False) as upstream:
                            health_response=await upstream.get("http://127.0.0.1:8001/health")
                            health_response.raise_for_status()
                            real_health=health_response.json()
                            schema_response=await upstream.get("http://127.0.0.1:8001/openapi.json")
                            schema_response.raise_for_status()
                            real_schema=schema_response.json()
                    for name in sorted(EXPECTED):
                        result=await session.call_tool(name,{})
                        check("MCP call "+name,not result.isError)
                        payload=result.structuredContent
                        if not isinstance(payload,dict):
                            payload=json.loads(result.content[0].text)
                        if name=="vam_health_check":
                            check("tool matches direct backend health",payload=={k:real_health[k] for k in ("status","service","stage") if k in real_health})
                        elif name=="vam_status":
                            check("tool matches direct backend version",payload["version"]==real_schema["info"]["version"])
                        elif name=="vam_capabilities":
                            check("tool reports actual registered operations",payload["registered_operations"]==len(payload["routes"]) and all(r["path"] in real_schema["paths"] for r in payload["routes"]))
                        if name=="vam_agent_status":
                            print("NOTE: agent route discovery only; runtime not verified",flush=True)
        if isolated:
            # Controlled in-memory corruption exercises actual HTTP middleware;
            # no test-only bypass or admin endpoint in the deployed server.
            key=hashlib.sha256(at.encode()).hexdigest()
            original=provider.access[key]
            provider.access[key]=original.model_copy(update={"scopes":[]})
            r=await c.post("/mcp",json=rpc_init(),headers={**headers,"Authorization":"Bearer "+at})
            check("wrong-scope token rejected",r.status_code==403,f"HTTP {r.status_code}")
            provider.access[key]=original.model_copy(update={"tenant":"other-tenant"})
            r=await c.post("/mcp",json=rpc_init(),headers={**headers,"Authorization":"Bearer "+at})
            check("wrong-tenant token rejected",r.status_code==401,f"HTTP {r.status_code}")
            provider.access[key]=original.model_copy(update={"issuer":"wrong"})
            r=await c.post("/mcp",json=rpc_init(),headers={**headers,"Authorization":"Bearer "+at})
            check("wrong issuer rejected",r.status_code==401,f"HTTP {r.status_code}")
            provider.access[key]=original.model_copy(update={"resource":"wrong"})
            r=await c.post("/mcp",json=rpc_init(),headers={**headers,"Authorization":"Bearer "+at})
            check("wrong audience rejected",r.status_code==401,f"HTTP {r.status_code}")
            provider.access[key]=original.model_copy(update={"expires_at":int(time.time())-1})
            r=await c.post("/mcp",json=rpc_init(),headers={**headers,"Authorization":"Bearer "+at})
            check("expired bearer rejected",r.status_code==401,f"HTTP {r.status_code}")
        refresh_req={"grant_type":"refresh_token","client_id":client["client_id"],"client_secret":client["client_secret"],
                     "refresh_token":tokens["refresh_token"],"scope":SCOPE,"resource":RESOURCE}
        r=await c.post("/token",data={**refresh_req,"scope":"vam:write"})
        check("refresh scope escalation rejected",r.status_code==400,f"HTTP {r.status_code}")
        r=await c.post("/token",data=refresh_req)
        check("refresh rotation",r.status_code==200,f"HTTP {r.status_code}")
        new=r.json()
        r=await c.post("/token",data=refresh_req)
        check("refresh replay rejected",r.status_code==400,f"HTTP {r.status_code}")
        r=await c.post("/revoke",data={"client_id":client["client_id"],"client_secret":client["client_secret"],"token":new["access_token"]})
        check("revocation",r.status_code==200,f"HTTP {r.status_code}")
        r=await c.post("/mcp",json=rpc_init(),headers={**headers,"Authorization":"Bearer "+new["access_token"]})
        check("revoked bearer rejected",r.status_code==401,f"HTTP {r.status_code}")
        r=await c.get("/.well-known/oauth-authorization-server",headers={"Host":"invalid.example"})
        check("unexpected host rejected",r.status_code==403,f"HTTP {r.status_code}")
        if REMOTE and test_transport:
            r=await c.get("/.well-known/oauth-authorization-server",headers={"X-Forwarded-Proto":"http"})
            check("insecure proxy rejected",r.status_code==403,f"HTTP {r.status_code}")
            r=await c.get("/.well-known/oauth-authorization-server",headers={"Host":"127.0.0.1:8002","X-Forwarded-Host":urlsplit(BASE).netloc})
            check("verified proxy host normalization",r.status_code==200,f"HTTP {r.status_code}")

def load_candidate():
    source=Path(__file__).resolve().parent/"backend/app/mcp/server.py"
    spec=importlib.util.spec_from_file_location("vam_mcp_candidate",source)
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
    return m

async def preflight():
    """Actual SDK and ASGI HTTP auth pipeline; synthetic upstream and TLS proxy headers.
    No sockets opened, no external network calls. Does not certify actual Funnel TLS.
    """
    import tempfile
    m=load_candidate()
    owner=m.Owner("local-test@example.invalid","synthetic-owner","synthetic-tenant")
    password=secrets.token_urlsafe(20)
    class Fixture(m.Backend):
        async def authenticate(self,username,pw):
            await asyncio.sleep(0.05)
            if username!=owner.email or pw!=password:
                raise m.AuthFailure("Wrong credentials")
            return m.Identity(owner,int(time.time())+3600)
        async def get(self,path):
            if path=="/health":return {"status":"ok","service":"synthetic-vam-test-double","stage":"test"}
            if path=="/openapi.json":return {"info":{"version":"test"},"paths":{"/health":{"get":{"operationId":"health"}},"/api/v1/lead-hunter/status":{"get":{"operationId":"lead_hunter_status"}}}}
            raise m.AuthFailure("not allowlisted")
    fixture=Fixture()
    mcp,provider=m.create_server(owner,fixture)
    app=m.create_http_app(mcp)
    async with app.app.router.lifespan_context(app.app):
        tr=httpx.ASGITransport(app=app,client=("127.0.0.1",54321))
        await run_checks(owner.email,password,True,provider,tr,fixture)
        if REMOTE and sys.platform=="win32":
            # Use a temporary, synthetic registration only, never touch owner's store.
            with tempfile.TemporaryDirectory() as td:
                m.DCR_PATH=Path(td)/"synthetic.dpapi"
                store=m.ProtectedClientStore(owner)
                clients={k:provider.clients[k] for k in provider.approved_clients}
                store.save(clients)
                check("Windows DPAPI registration roundtrip",store.load()==clients)
                secret=next(iter(clients.values())).client_secret
                check("Windows DPAPI secret not plaintext",secret.encode() not in m.DCR_PATH.read_bytes())
                other=m.ProtectedClientStore(m.Owner(owner.email,owner.subject,"different"))
                denied=False
                try:other.load()
                except RuntimeError:denied=True
                check("DPAPI owner/tenant mismatch rejected",denied)
        elif REMOTE:
            print("NOTE: Windows DPAPI test pending (not a Windows runtime)")
class LoopbackHttpsProxy(httpx.AsyncBaseTransport):
    """Test the deployed remote-mode listener *before* public exposure.
    Preserve logical HTTPS URL for cookies, rewrite socket destination to
    fixed 127.0.0.1:8002. This tests proxy semantics, not public TLS.
    """
    def __init__(self):
        self.inner=httpx.AsyncHTTPTransport(trust_env=False)
    async def handle_async_request(self,request):
        if (request.url.scheme,request.url.host,request.url.port)!=("https",urlsplit(BASE).hostname,urlsplit(BASE).port):
            raise RuntimeError("Unexpected destination in loopback proxy test")
        target=httpx.URL("http://127.0.0.1:8002").copy_with(raw_path=request.url.raw_path)
        forwarded=httpx.Request(request.method,target,headers=request.headers,content=await request.aread())
        return await self.inner.handle_async_request(forwarded)
    async def aclose(self):
        await self.inner.aclose()

def main():
    p=argparse.ArgumentParser();p.add_argument("--preflight",action="store_true");p.add_argument("--loopback-proxy",action="store_true");args=p.parse_args()
    print("MCP SDK:",importlib.metadata.version("mcp"))
    print("MODE:",("SIMULATED HTTPS PROXY + SYNTHETIC BACKEND" if REMOTE else "LOCAL ASGI + SYNTHETIC BACKEND") if args.preflight else ("LIVE VAM VIA LOOPBACK PROXY (NO PUBLIC TLS)" if args.loopback_proxy else "LIVE VAM HTTPS ACCEPTANCE"))
    if args.preflight:asyncio.run(preflight())
    else:
        username=input("Enrolled VAM admin email: ").strip()
        password=getpass.getpass("Enrolled VAM admin password (not displayed): ")
        asyncio.run(run_checks(username,password,test_transport=LoopbackHttpsProxy() if args.loopback_proxy else None))
    print(f"RESULT: {len(checks)} assertions passed")
    print("ChatGPT tool invocation has not yet been independently verified.")
if __name__=="__main__":main()
