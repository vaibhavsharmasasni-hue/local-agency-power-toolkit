"""VAM OAuth consent recovery: stable signed nonce per authorization.
Runs an actual HTTPS diagnostic with synthetic invalid credentials before/after
the repair. No owner credentials, client secrets, tokens or URLs with state
are printed. Preserves existing callback registrations and tunnel mappings.
"""
from pathlib import Path
import os,re,sys,time,shutil,subprocess,secrets,base64,hashlib
from urllib.parse import urlsplit,parse_qs
ROOT=Path(r"D:\vam ai agency")
BASE="https://desktop-mcrdme9.tail1de630.ts.net:8443"
CLIENT="vam_chatgpt_7935ca78b7c044f6ba78b70b06469f0a"
CALLBACK="https://chatgpt.com/connector/oauth/mxaDxf7HQMcs"

def replace_once(s,old,new):
    if s.count(old)!=1:
        raise RuntimeError("Unexpected source marker: "+old[:60])
    return s.replace(old,new,1)

def patch_server(s):
    if "def consent_nonce(self,handle):" in s:return s
    s=replace_once(s,'        self.consent_forms: dict[str, tuple[str, float]] = {}','        self.consent_key = secrets.token_bytes(32)')
    s=replace_once(s,'        for key, value in list(self.consent_forms.items()):\n            if key not in self.pending or value[1] <= now:\n                del self.consent_forms[key]\n','')
    s=replace_once(s,'self.pending[digest(handle)] = Pending(client.client_id, params, time.time()+300)','self.pending[digest(handle)] = Pending(client.client_id, params, time.time()+600)')
    s=replace_once(s,'    async def consent(self, request: Request):','''    def consent_nonce(self,handle):
        return base64.urlsafe_b64encode(hmac.new(self.consent_key,b"vam-consent-v1:"+handle.encode("ascii"),hashlib.sha256).digest()).decode("ascii").rstrip("=")

    async def consent(self, request: Request):''')
    s=replace_once(s,'            nonce = secrets.token_urlsafe(32)\n            self.consent_forms[digest(handle)] = (digest(nonce), min(time.time()+300,p.expires))','''            nonce = self.consent_nonce(handle)
            AUDIT.info("consent_form_served id=%s",digest(handle)[:12])''')
    start=s.index('        key = digest(handle)\n        stored = self.consent_forms.get(key)')
    end=s.index('        p = self.pending.pop(digest(handle),None)',start)
    s=s[:start]+'''        key = digest(handle)
        pending = self.pending.get(key)
        if not pending or pending.expires<=time.time():
            AUDIT.warning("consent_pending_missing_or_expired id=%s",key[:12])
            return PlainTextResponse("Authorization request expired or already used. Open a new ChatGPT sign-in.",403,headers=SEC_HEADERS)
        if not safe_eq(nonce,self.consent_nonce(handle)):
            AUDIT.warning("consent_signature_invalid id=%s",key[:12])
            return PlainTextResponse("Consent signature invalid. Open a new ChatGPT sign-in.",403,headers=SEC_HEADERS)
        AUDIT.info("consent_signature_verified id=%s",key[:12])
        # Pending request is consumed atomically below; no reissued authorization.
''' + s[end:]
    compile(s,"server.py","exec")
    return s

def patch_verifier(s):
    if "same-request repeated GET stable" in s:return s
    marker='        data["csrf"]=nonce_match.group(1)'
    return replace_once(s,marker,marker+'''
        again=await c.get(consent_url)
        check("same-request repeated GET stable",again.status_code==200 and nonce_match.group(1) in again.text)
''')

def probe(label):
    """Real public HTTPS with test-only invalid user. No secret needed."""
    import httpx
    headers={"Origin":BASE,"Sec-Fetch-Site":"same-origin"}
    with httpx.Client(timeout=15,trust_env=False,follow_redirects=False) as c:
        verifier=secrets.token_urlsafe(48)
        params={"client_id":CLIENT,"redirect_uri":CALLBACK,"response_type":"code",
                "code_challenge":base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("="),
                "code_challenge_method":"S256","state":secrets.token_urlsafe(24),
                "scope":"vam:read","resource":BASE+"/mcp"}
        a=c.get(BASE+"/authorize",params=params)
        print(label,"AUTHORIZE",a.status_code,flush=True)
        if a.status_code!=302:
            return False
        dest=a.headers.get("location","")
        u=urlsplit(dest)
        if u.scheme!="https" or u.netloc!=urlsplit(BASE).netloc or u.path!="/owner/consent":
            print(label,"CONSENT REDIRECT NOT AS EXPECTED",flush=True);return False
        handle=parse_qs(u.query).get("request",[""])[0]
        p1=c.get(dest); p2=c.get(dest)
        n1=re.search(r'name="csrf" value="([A-Za-z0-9_-]{43})"',p1.text)
        n2=re.search(r'name="csrf" value="([A-Za-z0-9_-]{43})"',p2.text)
        print(label,"CONSENT GET",p1.status_code,p2.status_code,"NONCES_EQUAL",bool(n1 and n2 and n1.group(1)==n2.group(1)),flush=True)
        if not n1 or not n2:return False
        data={"request":handle,"csrf":n1.group(1),"username":"diagnostic@example.invalid","password":"not-a-real-password"}
        bad=c.post(BASE+"/owner/consent",data=data,headers={"Origin":"https://untrusted.invalid"})
        first=c.post(BASE+"/owner/consent",data=data,headers=headers)
        print(label,"CROSS_ORIGIN",bad.status_code,"FIRST_FORM",first.status_code,flush=True)
        if label=="BEFORE":return first.status_code==401
        replay=c.post(BASE+"/owner/consent",data=data,headers=headers)
        print(label,"REPLAY",replay.status_code,flush=True)
        return bad.status_code==403 and first.status_code==401 and replay.status_code==403 and n1.group(1)==n2.group(1)

def main():
    if os.name!="nt":raise RuntimeError("Run on VAM Windows PC only")
    p=ROOT/"backend/app/mcp/server.py"
    v=ROOT/"verify_vam_mcp_007.py"
    old=p.read_text(encoding="utf-8"); oldv=v.read_text(encoding="utf-8")
    new=patch_server(old); newv=patch_verifier(oldv)
    compile(newv,str(v),"exec")
    try:
        probe("BEFORE")
    except Exception as exc:
        print("BEFORE PROBE:",type(exc).__name__,flush=True)
    stamp=str(time.time_ns())
    backup=ROOT/".mcp-venv"/("server.pre_stable_nonce_"+stamp+".bak")
    shutil.copy2(p,backup);shutil.copy2(v,ROOT/".mcp-venv"/("verify.pre_stable_nonce_"+stamp+".bak"))
    p.write_text(new,encoding="utf-8");v.write_text(newv,encoding="utf-8")
    os.environ["VAM_MCP_PUBLIC_BASE"]=BASE
    try:
        subprocess.run([sys.executable,str(v),"--preflight"],cwd=ROOT,check=True,timeout=90)
    except BaseException:
        shutil.copy2(backup,p);v.write_text(oldv,encoding="utf-8");raise
    rows=subprocess.check_output(["netstat","-ano","-p","TCP"],text=True,errors="replace")
    pids=set()
    for row in rows.splitlines():
        fields=row.split()
        if len(fields)>=5 and fields[0]=="TCP" and fields[1].rsplit(":",1)[-1]=="8002" and fields[3]=="LISTENING":
            pids.add(int(fields[-1]))
    if pids:
        if len(pids)!=1:raise RuntimeError("Multiple listeners; no process stopped")
        pid=pids.pop()
        ps=(f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}'; "
            r"if (!$p -or $p.Name -notmatch '^python(w)?\.exe$' -or $p.CommandLine -notmatch 'backend[\\/]app[\\/]mcp[\\/]server\.py') "
            "{ throw 'Unverified listener; not stopped' }; "
            f"Stop-Process -Id {pid}")
        subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",ps],check=True,timeout=15)
        time.sleep(2)
    child=subprocess.Popen([sys.executable,str(p)],cwd=ROOT)
    import httpx
    ready=False
    for attempt in range(15):
        if child.poll() is not None:raise RuntimeError("MCP startup failed")
        try:
            r=httpx.get(BASE+"/.well-known/oauth-authorization-server",timeout=4,trust_env=False)
            if r.status_code==200 and r.json().get("issuer")==BASE+"/":
                ready=True;break
        except (httpx.HTTPError,ValueError):pass
        time.sleep(1)
    if ready:
        try:
            verified=probe("AFTER")
            print("LIVE HTTPS CONSENT DIAGNOSTIC:", "PASS" if verified else "FAIL",flush=True)
        except Exception as exc:
            print("LIVE HTTPS CONSENT DIAGNOSTIC: ERROR",type(exc).__name__,flush=True)
    else:
        print("LIVE HTTPS CONSENT DIAGNOSTIC: PUBLIC ENDPOINT NOT READY",flush=True)
    print("MCP server left running. Keep this window open.",flush=True)
    child.wait()

if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("FIX STOPPED: "+str(e))
