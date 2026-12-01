"""Run with the existing VAM .mcp-venv Python from the local Windows PC.
Registers a confidential OAuth client for ONE exact ChatGPT callback.
No payments, tunnel configuration, backend writes, or unrelated project changes.
"""
import asyncio
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sys
import time
import getpass
import shutil
import subprocess

ROOT = Path(r"D:\vam ai agency")
SERVER = ROOT / "backend" / "app" / "mcp" / "server.py"
BASE = "https://desktop-mcrdme9.tail1de630.ts.net:8443"
OLD_HASH = "e83cd7311f6c8008055936c31d26cf1ff31128de57b6d689f3d4d34d84acdb24"
STABLE = "https://chatgpt.com/connector_platform_oauth_redirect"

def patch_source(original, callback):
    import ast
    if not valid_callback(callback):
        raise RuntimeError("Invalid exact ChatGPT callback")
    old = "CALLBACKS = {CHATGPT_CALLBACK} if REMOTE else {LOCAL_CALLBACK}"
    old_check = "set(map(str,c.redirect_uris))!=CALLBACKS"
    new_check = "not set(map(str,c.redirect_uris)).issubset(CALLBACKS)"
    pinned = set()
    normalized = original
    if hashlib.sha256(original.encode("utf-8")).hexdigest() != OLD_HASH:
        match = re.search(r"^CALLBACKS = (\{CHATGPT_CALLBACK[^\n]*\}) if REMOTE else \{LOCAL_CALLBACK\}$",original,re.M)
        if not match:
            raise RuntimeError("Unexpected VAM source. No changes made.")
        node = ast.parse(match.group(1),mode="eval").body
        if not isinstance(node,ast.Set):
            raise RuntimeError("Unexpected callback policy")
        for item in node.elts:
            if isinstance(item,ast.Name) and item.id=="CHATGPT_CALLBACK":
                continue
            if not isinstance(item,ast.Constant) or not isinstance(item.value,str) or not valid_callback(item.value):
                raise RuntimeError("Unexpected existing callback policy")
            pinned.add(item.value)
        normalized=original.replace(match.group(0),old).replace(new_check,old_check)
        if hashlib.sha256(normalized.encode("utf-8")).hexdigest()!=OLD_HASH:
            raise RuntimeError("Unexpected VAM source changes. No changes made.")
    if original.count(old_check)+original.count(new_check)!=1:
        raise RuntimeError("Expected client store validation marker missing")
    pinned.add(callback)
    pinned.discard(STABLE)
    if len(pinned)>8:
        raise RuntimeError("Pinned callback limit reached")
    extras="".join(", "+repr(c) for c in sorted(pinned))
    new="CALLBACKS = {CHATGPT_CALLBACK"+extras+"} if REMOTE else {LOCAL_CALLBACK}"
    result=normalized.replace(old,new).replace(old_check,new_check)
    compile(result,str(SERVER),"exec")
    return result

def valid_callback(callback):
    return callback==STABLE or bool(re.fullmatch(r"https://chatgpt\.com/connector/oauth/[A-Za-z0-9_-]{8,128}",callback))

def import_candidate(path):
    spec = importlib.util.spec_from_file_location("vam_manual_oauth_candidate", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

def main():
    if os.name!="nt" or not SERVER.is_file():
        raise RuntimeError("Run on your Windows VAM computer using its existing MCP Python.")
    old=SERVER.read_text(encoding="utf-8")
    callback=input("Paste EXACT Callback URL copied from ChatGPT form: ").strip()
    if not valid_callback(callback):
        raise RuntimeError("Unexpected ChatGPT callback. No registration.")
    patched=patch_source(old,callback)
    print("CHECK 1: MCP port")
    rows=subprocess.check_output(["netstat","-ano","-p","TCP"],text=True,errors="replace",timeout=20)
    pids=set()
    for row in rows.splitlines():
        parts=row.split()
        if len(parts)>=5 and parts[0]=="TCP" and parts[1].rsplit(":",1)[-1]=="8002" and parts[3]=="LISTENING":
            pids.add(int(parts[-1]))
    if pids:
        if len(pids)!=1:
            raise RuntimeError("Multiple listeners; no process stopped")
        pid=pids.pop()
        ps=("$p=Get-CimInstance Win32_Process -Filter 'ProcessId = "+str(pid)+"'; "
            "if (!$p -or $p.Name -notmatch '^python(w)?\\.exe$' -or "
            "$p.CommandLine -notlike '*D:\\vam ai agency\\backend\\app\\mcp\\server.py*') "
            "{ throw 'Unverified port 8002 listener; not stopped' }; Stop-Process -Id "+str(pid))
        # Build the process check with literal Windows path and regex.
        subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",ps],check=True,timeout=15)
        time.sleep(2)
        print("Previous VAM MCP stopped. Backend and tunnel unchanged.")
    print("CHECK 2: Backend health")
    import httpx
    r=httpx.get("http://127.0.0.1:8001/health",timeout=30,trust_env=False)
    r.raise_for_status()
    if r.json().get("service")!="ai-sales-agency-backend" or r.json().get("status")!="ok":
        raise RuntimeError("VAM backend not healthy")
    os.environ["VAM_MCP_PUBLIC_BASE"]=BASE
    private=ROOT/".mcp-venv"
    # Candidate must be beside existing server so its owner-path calculation remains correct.
    tmp=SERVER.with_name("_manual_candidate_"+secrets.token_hex(6)+".py")
    tmp.write_text(patched, encoding="utf-8")
    try:
        m=import_candidate(tmp)
        owner=m.checked_owner(json.loads(m.OWNER_PATH.read_text(encoding="utf-8")))
        email=input("Existing VAM admin email: ").strip()
        password=getpass.getpass("Existing VAM admin password (hidden): ")
        identity=asyncio.run(m.Backend().authenticate(email,password))
        del password
        if identity.owner!=owner:
            raise RuntimeError("Enrolled owner/tenant mismatch")
        store=m.ProtectedClientStore(owner)
        clients=store.load()
        existing = [c for c in clients.values()
                    if c.client_name=="VAM AI Agency Live (manual owner registration)" and
                    set(map(str,c.redirect_uris))=={callback} and
                    c.token_endpoint_auth_method=="client_secret_post" and c.client_secret and
                    (not c.client_secret_expires_at or c.client_secret_expires_at>time.time())]
        if existing:
            client=existing[0]
            print("Existing client reused for identical callback.")
        else:
            if len(clients)>=8:
                raise RuntimeError("Approved client capacity reached")
            client=m.OAuthClientInformationFull(
                client_id="vam_chatgpt_"+secrets.token_hex(16),
                client_secret=secrets.token_urlsafe(48),
                client_id_issued_at=int(time.time()),
                client_secret_expires_at=0,
                redirect_uris=[callback],
                token_endpoint_auth_method="client_secret_post",
                grant_types=["authorization_code","refresh_token"],
                response_types=["code"], scope=m.SCOPE,
                client_name="VAM AI Agency Live (manual owner registration)",
            )
            provider=m.Provider(owner,m.Backend(),store)
            asyncio.run(provider.register_client(client))
            assert asyncio.run(provider.get_client(client.client_id))==client
            clients[client.client_id]=client
        backup=private/("server.pre_manual."+str(time.time_ns())+".py.bak")
        shutil.copy2(SERVER, backup)
        # Validate/store exact pinned client credentials under existing Windows DPAPI.
        replacement=SERVER.with_name("_manual_replace_"+secrets.token_hex(6)+".tmp")
        replacement.write_text(patched,encoding="utf-8")
        old_store=m.DCR_PATH.read_bytes() if m.DCR_PATH.exists() else None
        try:
            os.replace(replacement,SERVER)
            store.save(clients)
            assert store.load()[client.client_id]==client
        except BaseException:
            shutil.copy2(backup,SERVER)
            if old_store is not None:
                m.DCR_PATH.write_bytes(old_store)
            else:
                m.DCR_PATH.unlink(missing_ok=True)
            raise
        print("\nOWNER AUTHENTICATION AND MANUAL CLIENT REGISTRATION: PASS")
        print("CALLBACK:",callback)
        print("OAuth client ID:",client.client_id)
        print("OAuth client secret:",client.client_secret)
        print("Token endpoint auth method: client_secret_post")
        print("Scope: vam:read")
        print("\nPaste ID and secret only in the ChatGPT connector form. Do NOT share this output or screenshot.")
        print("Starting VAM MCP on port 8002. Keep this window open.",flush=True)
    finally:
        tmp.unlink(missing_ok=True)
    subprocess.run([sys.executable,str(SERVER)],cwd=ROOT,check=True)

if __name__=="__main__":
    try:
        main()
    except Exception as e:
        sys.exit("SETUP STOPPED: "+str(e))
