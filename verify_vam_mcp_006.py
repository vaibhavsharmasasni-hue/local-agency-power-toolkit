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

BASE="http://127.0.0.1:8002"
RESOURCE=BASE+"/mcp"
CALLBACK="http://127.0.0.1:9999/callback"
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

async def run_checks(username,password,isolated=False,provider=None):
    logging.getLogger("httpx").setLevel(logging.WARNING)
    transport=getattr(sh,"streamable_http_client",None) or sh.streamablehttp_client
    async with httpx.AsyncClient(base_url=BASE,timeout=15,follow_redirects=False,trust_env=False) as c:
        headers={"Accept":"application/json, text/event-stream"}
        r=await c.post("/mcp",json=rpc_init(),headers=headers)
        check("unauthorized MCP",r.status_code==401,f"HTTP {r.status_code}")
        challenge=r.headers.get("www-authenticate","")
        check("protected resource challenge","resource_metadata=" in challenge)
        r=await c.get("/.well-known/oauth-protected-resource/mcp")
        check("resource metadata",r.status_code==200 and r.json()["resource"]==RESOURCE,f"HTTP {r.status_code}")
        r=await c.get("/.well-known/oauth-authorization-server")
        meta=r.json()
        check("authorization metadata + PKCE S256",r.status_code==200 and "S256" in meta["code_challenge_methods_supported"],f"HTTP {r.status_code}")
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
        r=await c.get("/authorize",params={**params,"code_challenge_method":"plain"})
        check("plain PKCE rejected",r.status_code in {302,400} and ("error=" in r.headers.get("location","") or r.status_code==400))
        r=await c.get("/authorize",params=params)
        check("authorize redirect",r.status_code==302 and r.headers["location"].startswith(BASE+"/owner/consent?"))
        consent_url=r.headers["location"]
        handle=parse_qs(urlsplit(consent_url).query)["request"][0]
        r=await c.post("/owner/consent",data={"request":handle,"username":username,"password":"invalid"})
        check("missing consent cookie rejected",r.status_code==403,f"HTTP {r.status_code}")
        r=await c.get(consent_url)
        check("owner consent page",r.status_code==200 and "vam_consent" in r.cookies,f"HTTP {r.status_code}")
        r=await c.post("/owner/consent",data={"request":handle,"username":username,"password":password},headers={"Origin":BASE})
        check("owner backend login / consent",r.status_code==302,f"HTTP {r.status_code}")
        q=parse_qs(urlsplit(r.headers["location"]).query)
        check("OAuth state returned",q["state"][0]==state)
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
        r=await c.post("/mcp",json=rpc_init(),headers={**headers,"Authorization":"Bearer invalid"})
        check("invalid bearer rejected",r.status_code==401,f"HTTP {r.status_code}")
        async with httpx.AsyncClient(headers={"Authorization":"Bearer "+at},timeout=20,trust_env=False) as mc:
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

def isolated_run():
    """Real MCP HTTP + OAuth SDK; synthetic upstream matches uploaded JSON contract.
    This does NOT validate the actual VAM DB, users or production agents.
    """
    import uvicorn
    from starlette.applications import Starlette
    from starlette.routing import Route
    from starlette.responses import JSONResponse
    source=Path(__file__).resolve().parent/"backend/app/mcp/server.py"
    spec=importlib.util.spec_from_file_location("vam_mcp_under_test",source)
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
    owner=m.Owner("local-test@example.invalid","synthetic-owner","synthetic-tenant")
    pw=secrets.token_urlsafe(20)
    # Deliberately synthetic upstream auth token; accepted only by the test double.
    token=b64(json.dumps({"sub":owner.subject,"tid":owner.tenant,"tenant_id":owner.tenant,"role":"admin","exp":int(time.time())+3600}).encode())+".synthetic"
    async def login(r):
        try:d=await r.json()
        except:return JSONResponse({"detail":"JSON required"},422)
        if d!={"username":owner.email,"password":pw}:return JSONResponse({"detail":"wrong credentials"},401)
        return JSONResponse({"access_token":token,"role":"admin","username":owner.email})
    async def me(r):
        if r.headers.get("authorization")!="Bearer "+token:return JSONResponse({},401)
        return JSONResponse({"role":"admin","username":owner.email,"access_token":token})
    async def health(r):return JSONResponse({"status":"ok","service":"synthetic-vam-test-double","stage":"test"})
    async def schema(r):return JSONResponse({"info":{"version":"test"},"paths":{"/health":{"get":{"operationId":"health"}},"/api/v1/lead-hunter/status":{"get":{"operationId":"lead_hunter_status"}}}})
    upstream=Starlette(routes=[Route("/api/v1/auth/login",login,methods=["POST"]),Route("/api/v1/auth/me",me),Route("/health",health),Route("/openapi.json",schema)])
    mcp,provider=m.create_server(owner)
    servers=[uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=port,proxy_headers=False,access_log=False,log_level="warning")) for app,port in ((upstream,8001),(m.LocalOnly(mcp.streamable_http_app()),8002))]
    threads=[threading.Thread(target=s.run,daemon=True) for s in servers]
    try:
        for t in threads:t.start()
        deadline=time.time()+10
        while not all(s.started for s in servers):
            if time.time()>deadline:raise RuntimeError("Test servers did not start")
            time.sleep(.05)
        async def baseline_and_test():
            async with httpx.AsyncClient(base_url="http://127.0.0.1:8001",trust_env=False) as c:
                r=await c.post("/api/v1/auth/login",data={"username":owner.email,"password":pw})
                check("synthetic backend form login baseline",r.status_code==422,f"HTTP {r.status_code}")
                r=await c.post("/api/v1/auth/login",json={"username":owner.email,"password":pw})
                check("synthetic backend JSON login correction",r.status_code==200,f"HTTP {r.status_code}")
            await run_checks(owner.email,pw,True,provider)
        asyncio.run(baseline_and_test())
    finally:
        for s in servers:s.should_exit=True
        for t in threads:t.join(timeout=10)
def main():
    p=argparse.ArgumentParser();p.add_argument("--isolated",action="store_true");args=p.parse_args()
    print("MCP SDK:",importlib.metadata.version("mcp"))
    print("MODE:", "ISOLATED SDK HTTP TEST WITH SYNTHETIC BACKEND" if args.isolated else "LIVE LOCAL VAM ACCEPTANCE")
    if args.isolated:isolated_run()
    else:
        username=input("Enrolled VAM admin email: ").strip()
        password=getpass.getpass("Enrolled VAM admin password (not displayed): ")
        asyncio.run(run_checks(username,password))
    print(f"RESULT: {len(checks)} assertions passed")
    print("REMOTE CONNECTION: NOT TESTED; NO TUNNEL ACTIVATED")
if __name__=="__main__":main()
