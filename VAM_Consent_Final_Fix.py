"""Secure VAM consent fix: one-time server-side form nonce, exact Origin.
No OAuth credentials, owner identity, tenant, tunnel or backend changes.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT=Path(r"D:\vam ai agency")
BASE="https://desktop-mcrdme9.tail1de630.ts.net:8443"

def patch_server(s):
    if "self.consent_forms: dict[str, tuple[str, float]]" in s:
        return s
    old='        self.pending: dict[str, Pending] = {}'
    if s.count(old)!=1:
        raise RuntimeError("Unexpected pending-store source")
    s=s.replace(old,old+'\n        self.consent_forms: dict[str, tuple[str, float]] = {}',1)
    old='        for key in [k for k,v in self.unapproved_until.items() if v <= now]:'
    if s.count(old)!=1:
        raise RuntimeError("Unexpected pruning source")
    s=s.replace(old,'        for key, value in list(self.consent_forms.items()):\n            if key not in self.pending or value[1] <= now:\n                del self.consent_forms[key]\n'+old,1)
    start=s.index('            body = (',s.index('    async def consent(self, request: Request):'))
    end=s.index('        p = self.pending.pop(digest(handle),None)',start)
    existing=s[start:end]
    if 'Consent session mismatch' not in existing or 'response.set_cookie(' not in existing or 'Origin rejected' not in existing:
        raise RuntimeError("Unexpected consent source; not changed")
    s=s[:start]+'''            nonce = secrets.token_urlsafe(32)
            self.consent_forms[digest(handle)] = (digest(nonce), min(time.time()+300,p.expires))
            body = (
                "<!doctype html><meta charset=utf-8><title>VAM MCP consent</title>"
                "<h1>VAM AI Agency — owner read-only access</h1>"
                "<p>Approve the four diagnostic tools. No calls, payments, messages or CRM changes.</p>"
                "<p>Use your existing VAM admin account.</p>"
                '<form method="post" action="/owner/consent">'
                f'<input type="hidden" name="request" value="{html.escape(handle, quote=True)}">'
                f'<input type="hidden" name="csrf" value="{html.escape(nonce, quote=True)}">'
                '<label>Email <input type="email" name="username" required autocomplete="username"></label><br>'
                '<label>Password <input type="password" name="password" required autocomplete="current-password"></label><br>'
                '<button type="submit">Sign in and approve read-only access</button></form>'
            )
            return HTMLResponse(body,headers={**SEC_HEADERS,"Referrer-Policy":"strict-origin"})
        if request.headers.get("origin") != BASE or request.headers.get("sec-fetch-site") not in {None,"same-origin"}:
            AUDIT.warning("consent_origin_rejected")
            return PlainTextResponse("Origin rejected. Start a fresh VAM sign-in.",403,headers=SEC_HEADERS)
        if request.headers.get("content-type","").split(";")[0] != "application/x-www-form-urlencoded":
            return PlainTextResponse("Form required",415,headers=SEC_HEADERS)
        raw = await request.body()
        if len(raw) > 8192:
            return PlainTextResponse("Request too large",413,headers=SEC_HEADERS)
        form = await request.form()
        handle = str(form.get("request",""))
        nonce = str(form.get("csrf",""))
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}",handle) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",nonce):
            AUDIT.warning("consent_form_fields_missing")
            return PlainTextResponse("Fresh consent form required. Restart ChatGPT sign-in.",403,headers=SEC_HEADERS)
        key = digest(handle)
        stored = self.consent_forms.get(key)
        if not stored or stored[1]<=time.time() or not safe_eq(stored[0],digest(nonce)):
            AUDIT.warning("consent_nonce_invalid")
            return PlainTextResponse("Consent form expired or invalid. Restart ChatGPT sign-in.",403,headers=SEC_HEADERS)
        # No await: atomically consume the nonce and the existing authorization request.
        self.consent_forms.pop(key,None)
''' + s[end:]
    s,n=re.subn(r'^        response\.delete_cookie\((?:"vam_consent"|cookie_name),path="/owner/consent",secure=REMOTE,httponly=True,samesite="(?:strict|lax)"\)\n','',s,count=1,flags=re.M)
    if n!=1:
        raise RuntimeError("Unexpected old cookie deletion")
    compile(s,"server.py","exec")
    return s

def patch_verifier(s):
    if 'cookie-independent consent form' in s:return s
    start=s.index('        r=await c.post("/owner/consent",data={"request":handle,"username":username,"password":"invalid"})')
    end=s.index('        q=parse_qs(urlsplit(r.headers["location"]).query)',start)
    return s[:start]+'''        data={"request":handle,"username":username,"password":password}
        r=await c.post("/owner/consent",data=data,headers={"Origin":BASE})
        check("missing consent nonce rejected",r.status_code==403)
        r=await c.get(consent_url)
        nonce_match=re.search(r'name="csrf" value="([A-Za-z0-9_-]{43})"',r.text)
        check("cookie-independent consent form",r.status_code==200 and nonce_match is not None and "set-cookie" not in r.headers)
        check("browser origin policy",r.headers.get("referrer-policy")=="strict-origin")
        data["csrf"]=nonce_match.group(1)
        for origin in (None,"null","https://untrusted.invalid"):
            h={} if origin is None else {"Origin":origin}
            bad=await c.post("/owner/consent",data=data,headers=h)
            check("invalid browser origin rejected",bad.status_code==403)
        bad=await c.post("/owner/consent",data={**data,"csrf":secrets.token_urlsafe(32)},headers={"Origin":BASE})
        check("wrong nonce rejected",bad.status_code==403)
        r2=await c.get("/authorize",params={**params,"state":secrets.token_urlsafe(24)})
        second=await c.get(r2.headers["location"])
        check("parallel forms independent",second.status_code==200 and nonce_match.group(1) not in second.text)
        r=await c.post("/owner/consent",data=data,headers={"Origin":BASE,"Sec-Fetch-Site":"same-origin"})
        check("owner backend login / consent",r.status_code==302,f"HTTP {r.status_code}")
        replay=await c.post("/owner/consent",data=data,headers={"Origin":BASE})
        check("consent replay rejected",replay.status_code==403)
''' + s[end:]

def main():
    if os.name!="nt":
        raise RuntimeError("Run on the VAM Windows PC.")
    p=ROOT/"backend/app/mcp/server.py"
    v=ROOT/"verify_vam_mcp_007.py"
    old=p.read_text(encoding="utf-8")
    candidate=patch_server(old)
    stamp=str(time.time_ns())
    backup=ROOT/".mcp-venv"/("server.pre_nonce_"+stamp+".bak")
    shutil.copy2(p,backup)
    oldv=v.read_text(encoding="utf-8")
    newv=patch_verifier(oldv)
    compile(newv,str(v),"exec")
    shutil.copy2(v,ROOT/".mcp-venv"/("verify.pre_nonce_"+stamp+".bak"))
    p.write_text(candidate,encoding="utf-8")
    v.write_text(newv,encoding="utf-8")
    os.environ["VAM_MCP_PUBLIC_BASE"]=BASE
    try:
        print("Running isolated OAuth security regression before restart...",flush=True)
        subprocess.run([sys.executable,str(v),"--preflight"],cwd=ROOT,check=True,timeout=90)
    except BaseException:
        shutil.copy2(backup,p)
        v.write_text(oldv,encoding="utf-8")
        raise
    rows=subprocess.check_output(["netstat","-ano","-p","TCP"],text=True,errors="replace")
    pids=set()
    for row in rows.splitlines():
        parts=row.split()
        if len(parts)>=5 and parts[0]=="TCP" and parts[1].rsplit(":",1)[-1]=="8002" and parts[3]=="LISTENING":
            pids.add(int(parts[-1]))
    if pids:
        if len(pids)!=1:raise RuntimeError("Multiple listeners, no process stopped")
        pid=pids.pop()
        ps=(f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}'; "
            r"if (!$p -or $p.Name -notmatch '^python(w)?\.exe$' -or $p.CommandLine -notmatch 'backend[\\/]app[\\/]mcp[\\/]server\.py') "
            "{ throw 'Unverified listener; not stopped' }; "
            f"Stop-Process -Id {pid}")
        subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",ps],check=True,timeout=15)
        time.sleep(2)
    print("CONSENT NONCE FIX: PASS. Starting VAM MCP. Keep this window open.",flush=True)
    subprocess.run([sys.executable,str(p)],cwd=ROOT,check=True)

if __name__=="__main__":
    try: main()
    except Exception as e:sys.exit("FIX STOPPED: "+str(e))
