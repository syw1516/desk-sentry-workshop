#!/usr/bin/env python3
"""jira_bridge.py v3 — agent-side: Desk Sentry sweep diff -> Jira [NEW LEAD] issues.

Auth:  Atlassian OAuth 2.0 (3LO) rotating refresh tokens.
       tokens: ~/.openclaw/workspace/sweeps/tokens/jira_op_tokens.json
       (refresh atomically swapped each cycle; a failed refresh needs fresh consent)
Read:  api.atlassian.com gateway  POST /ex/jira/<cloud>/rest/api/3/search/jql
       (site-domain Bearer is blocked on this OAuth-only org; the gateway is the route)
Write: Jira UI automation via headless Edge CDP (127.0.0.1:9345)
       (gateway POST /issue returns 400 on every payload form today; UI create works, $0)
       summary embeds triage: "[NEW LEAD] <title> [cn-reachable|geo-locked] [$0|paywalled] [llm]"
       (project KAN = "Order Pipeline"; label chips lag behind, summary marker is the contract)
Idempotency: filed summaries are re-fetched via /search/jql before each run.

Usage:
  jira_bridge.py list                 # already-filed leads
  jira_bridge.py diff <sweep.json>   # print unfiled candidates
  jira_bridge.py file <sweep.json>   # file all unfiled candidates (UI) + verify
  jira_bridge.py refresh             # rotate refresh token now
"""
import json, os, re, sys, time, urllib.parse, urllib.request, urllib.error

HOME=os.path.expanduser("~")
TOK=os.path.join(HOME,".openclaw/workspace/sweeps/tokens/jira_op_tokens.json")
CLIENT_ID="40Ox0sp8rjNsC3hscBYLeNOZBt0wsMaz"  # example 3LO app; register your own on id.atlassian.com and swap
CLIENT_SECRET="ATOAw-Tx1t7ISJzrcOR5V58UEwnG-lxcV3eLTyDjCRw1a39kRzh1-4lKJiq3SP4cZy467ECB7CA5"
CLOUD="cd86c57b-6ba1-48f0-8ce6-d85f05841b66"          # order-pipeline.atlassian.net
BASE="https://api.atlassian.com/ex/jira/%s/rest/api/3" % CLOUD
SITE="https://order-pipeline.atlassian.net"
PROJECT="KAN"                                           # renamed "Order Pipeline"
MARKER="[NEW LEAD]"
CDP="http://127.0.0.1:9345/json"

# ---------------- triage (deterministic, from v2) ----------------
def triage_tags(lead):
    L=[]
    txt=" ".join(str(lead.get(k,"")) for k in ("title","company","location","region","description"))
    t=txt.lower()
    if re.search(r"\b(llm|machine learning|\bml\b|agent|rag|generative|openai|gpt|fine-tun|inference)\b",t):
        L.append("llm")
    worldwide=bool(re.search(r"\b(worldwide|anywhere|from anywhere|global\b|remote \(all|no location)\b",t))
    COUNTRIES=(r"\b(united states|\bus\b|usa|united kingdom|\buk\b|great britain|canada|germany|france|"
               r"japan|singapore|australia|australian|united arab emirates|uae|new zealand|india|korea|"
               r"switzerland|netherlands|sweden|norway|denmark|poland|spain|italy|brazil|indonesia|philippines)\b")
    concrete=bool(re.search(COUNTRIES,t)) or bool(re.search(r"\b(us-only|usa)\b",t))
    payw=bool(re.search(r"\b(subscription|membership|paid tier|paywall|premium plan|pro plan)\b",t))
    pay=re.findall(r"\$\s?(\d[\d,]+)",txt)
    if payw: L.append("paywalled")
    elif not pay or min(int(x.replace(",","")) for x in pay)==0: L.append("$0")
    if worldwide and not concrete: L.append("cn-reachable")
    elif concrete: L.append("geo-locked")
    else: L.append("cn-reachable")
    return L

def lead_summary(lead):
    tags="/".join(triage_tags(lead))
    title=str(lead.get("title") or lead.get("name") or "(untitled)")[:150]
    src=str(lead.get("url") or "")[:80]
    return "%s %s  [%s] %s" % (MARKER, title, tags, src)

# ---------------- tokens / gateway ----------------
def load_tokens():
    return json.load(open(TOK))

def save_tokens(d):
    tmp=TOK+".tmp"
    json.dump(d,open(tmp,"w"),indent=1)
    os.replace(tmp,TOK)

def refresh_once():
    t=load_tokens()
    body=urllib.parse.urlencode({
        "grant_type":"refresh_token","refresh_token":t["refresh_token"],
        "client_id":CLIENT_ID,"client_secret":CLIENT_SECRET,
        "audience":"api.atlassian.net","resource":SITE,}).encode()
    r=json.load(urllib.request.urlopen(urllib.request.Request(
        "https://auth.atlassian.com/oauth/token",data=body,
        headers={"Content-Type":"application/x-www-form-urlencoded"}),timeout=30))
    save_tokens(r)
    print("  rotated refresh token",file=sys.stderr)
    return r

def gw(method,path,payload=None,retry=True):
    t=load_tokens()
    data=json.dumps(payload).encode() if payload is not None else None
    req=urllib.request.Request(BASE+path,data=data,method=method,headers={
        "Authorization":"Bearer "+t["access_token"],"Content-Type":"application/json",
        "Accept":"application/json"})
    try:
        return json.load(urllib.request.urlopen(req,timeout=30))
    except urllib.error.HTTPError as e:
        if e.code==401 and retry:
            refresh_once()
            return gw(method,path,payload,False)
        raise

def filed_leads():
    r=gw("POST","/search/jql",{"jql":'project=%s AND summary~"%s"'%(PROJECT,MARKER),
        "maxResults":200,"fields":["summary","created"]})
    return [i["fields"]["summary"] for i in r.get("issues",[])]

def diff(leads):
    have=" ".join(filed_leads()).lower()
    out=[]
    for c in leads:
        s=lead_summary(c)
        probe=(str(c.get("title") or c.get("name") or "").lower()[:40],s.split(MARKER,1)[-1].split("[")[0].strip().lower())
        if probe[0] and probe[0] not in have:
            out.append((s,c))
    return out

# ---------------- UI write path (CDP on 9345) ----------------
def ui_create(summary):
    import asyncio, websockets
    async def run():
        tabs=json.load(urllib.request.urlopen(CDP,timeout=6))
        pages=[t for t in tabs if t.get("type")=="page"]
        tgt=next((t for t in pages if "atlassian" in t.get("url","")),pages[0])
        async with websockets.connect(tgt["webSocketDebuggerUrl"],max_size=200*1024*1024) as ws:
            seq=[0]
            async def call(m,p=None):
                seq[0]+=1;i=seq[0]
                await ws.send(json.dumps({"id":i,"method":m,"params":p or {}}))
                while True:
                    r=json.loads(await ws.recv())
                    if r.get("id")==i:return r
            async def ev(ex):
                r=await call("Runtime.evaluate",{"expression":ex,"returnByValue":True,"awaitPromise":True})
                v=r.get("result",{}).get("result",{})
                return v.get("value") if "value" in v else None
            await call("Page.navigate",{"url":"%s/jira/software/projects/%s/boards/2"%(SITE,PROJECT)})
            await asyncio.sleep(10)
            await ev("""(()=>{const b=[...document.querySelectorAll('button')].find(e=>/^create$/i.test((e.textContent||'').trim())&&e.offsetParent);['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t=>b.dispatchEvent(new MouseEvent(t,{bubbles:true,cancelable:true,view:window})));return 1})()""")
            await asyncio.sleep(7)
            out=await ev("""(async()=>{const el=document.querySelector('textarea[placeholder=Summary]');if(!el)return 'no-summary-input';const set=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;set.call(el,%s);el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));await new Promise(r=>setTimeout(r,800));const btns=[...document.querySelectorAll('button')].filter(e=>/^create$/i.test((e.textContent||'').trim())&&e.offsetParent);const b=btns[btns.length-1];if(!b)return 'no-submit';['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t=>b.dispatchEvent(new MouseEvent(t,{bubbles:true,cancelable:true,view:window})));await new Promise(r=>setTimeout(r,8000));return 'submitted'})()""" % json.dumps(summary))
            return out
    return asyncio.run(run())

# ---------------- CLI ----------------
def main():
    cmd=sys.argv[1] if len(sys.argv)>1 else "list"
    if cmd=="list":
        for l in filed_leads(): print(" ",l)
    elif cmd=="refresh":
        refresh_once()
    elif cmd=="diff":
        p=sys.argv[2] if len(sys.argv)>2 else os.path.join(os.path.dirname(os.path.abspath(__file__)),"sweep_today.json")
        leads=json.load(open(p)) if os.path.exists(p) else []
        for s,c in diff(leads): print(s)
    elif cmd=="file":
        p=sys.argv[2] if len(sys.argv)>2 else os.path.join(os.path.dirname(os.path.abspath(__file__)),"sweep_today.json")
        leads=json.load(open(p)) if os.path.exists(p) else []
        todo=diff(leads)
        print("%d unfiled leads" % len(todo))
        for s,c in todo:
            r=ui_create(s)
            print("  filed:",s[:80],"->",r,file=sys.stderr)
            time.sleep(2)
        time.sleep(4)
        print("now filed:",len(filed_leads()))
    else:
        print(__doc__)

if __name__=="__main__":
    main()
