import json,time,threading,os,re,io,contextlib,requests
R='https://raw.githubusercontent.com/mike24kb/factos/entrega/'; G='/tmp/ctx/'; os.makedirs(G,exist_ok=True)
C=requests.get(R+'in3.json',timeout=90).json(); IDS=list(C)
MOD=['gemini-4-hydrogen','gemini-4-helium','gemini-3.8-flash','gemini-3-flash-preview','gemini-3.5-flash-lite','gemini-3.1-flash-lite']; DEAD={}; LOG=[]; BUSY=set(); LK=threading.Lock()
RULE="""You rewrite the cards of a quiz app about little-known facts. The reader is an adult who is tired, knows NOTHING about the subject and hates reading a lot. English must be very simple (a beginner understands it); Spanish is neutral Latin American with correct accents.
For EACH card write, using ONLY the facts given in that card (old texts and source):
"id".
"o":[en,es] WHO or WHAT it is: ONE short sentence, 40 to 105 characters, starting with the name of the thing. With place and time if they help.
"x":[en,es] THE THING TO REMEMBER: ONE short sentence, 35 to 120 characters, a complete statement that contains the answer of the question and makes clear WHY it is the answer. It must be understood alone, and it must not repeat "o".
"c":[en,es] A CLUE: a short description, 25 to 85 characters, WITHOUT the name of the thing or any word of its name, built ONLY from what "o" and "x" say, so that a person who read them can recognize the thing. It starts with a noun or with "A/The/Una/El" (never with "Its", "It", "They", "Su"), and it must fit only this thing.
"q":[en,es] ONLY if the present question mentions a person, place or term that a beginner does not know, or is not clear when read alone: the same question made clear, max 80 characters, with the SAME answer, which it must not reveal. Otherwise leave "q" out.
VERY IMPORTANT: never assume that the reader knows a name. Every person, god, place, people, work or technical word gets a few words that explain it ("Zeus, king of the Greek gods", "the hero Odysseus", "Samos, a Greek island", "the Celestial Master, leader of a Taoist school"). If there is no room, leave that name out. Countries, continents and world-famous cities need no explanation.
Beliefs: say whose belief it is ("Hindus believe", "In Greek myths"), never as a fact and never as a judgement. Keep "possibly", "legend" and "according to". Never invent anything. Return a JSON array with one object for each card."""
def ask(p,skip=(),order=None):
    for rn in range(6):
        for m in order or MOD:
            if m in skip or DEAD.get(m,0)>time.time(): continue
            with LK:
                fr=[i for i in range(4) if (m,i) not in BUSY]
                if not fr: continue
                s=(m,fr[0]); BUSY.add(s)
            t=time.time()
            try:
                b={'contents':[{'parts':[{'text':p}]}],'generationConfig':{'maxOutputTokens':60000,'temperature':.3,'responseMimeType':'application/json','thinkingConfig':{'thinkingLevel':'high'}}}
                try: r,e=proxy_execute('POST','https://generativelanguage.googleapis.com/v1beta/models/'+m+':generateContent','gemini',body=b)
                except BaseException as x: r,e=None,str(x)
            finally: BUSY.discard(s)
            c=(r or {}).get('candidates') or ((r or {}).get('data') or {}).get('candidates'); z=str(r)+str(e)
            LOG.append((m,round(time.time()-t),'ok' if c else z[:90]))
            if not c: DEAD[m]=time.time()+(9000 if 'PerDay' in z else 65 if '429' in z else 25)
            if c:
                try: return m,json.loads(''.join(q.get('text','') for q in c[0]['content']['parts'] if not q.get('thought')))
                except Exception as x: LOG.append((m,'json',str(x)[:60]))
        time.sleep(8)
    return None,None
N=18; JOBS=[IDS[i:i+N] for i in range(0,len(IDS),N)]
try: HAVE=set(requests.get(R+'have_w.json',timeout=30).json())
except Exception: HAVE=set()
MOD=['gemini-3.5-flash-lite','gemini-3.1-flash-lite','gemini-3-flash-preview','gemini-4-hydrogen']
def body(k): c=C[k]; return '\n\n=== CARD %s ===\nname: %s / %s\nquestion: %s / %s\nanswer: %s / %s\nold opening: %s\nold explanation: %s\nold facts: %s %s\nold clue: %s\nSOURCE: %s'%(k,*c['n'],*c['q'],*c['a'],c['o'],c['d'],c['e'],c['m'],c['c'],c['t'][:1000] or '(none: use only the old texts)')
def job(n):
    m,j=ask(RULE+''.join(body(k) for k in JOBS[n]))
    if j: json.dump([m,j],open(G+'w_%d.json'%n,'w'),ensure_ascii=False)
def rnd(sec=150,k=7,jobf=None,nn=None,pre='w_',skip=()):
    jobf=jobf or job; nn=nn or len(JOBS); BUSY.clear(); t0=time.time(); todo=[n for n in range(nn) if n not in skip and not os.path.exists(G+pre+'%d.json'%n)]; lk=threading.Lock()
    def wk():
        while time.time()-t0<sec-35:
            with lk:
                if not todo: return
                n=todo.pop(0)
            try: jobf(n)
            except BaseException as x: LOG.append(('job',n,str(x)[:80]))
    th=[threading.Thread(target=wk,daemon=True) for _ in range(k)]
    with contextlib.redirect_stdout(io.StringIO()):
        for x in th: x.start(); time.sleep(.4)
        while time.time()-t0<sec and any(x.is_alive() for x in th): time.sleep(1)
    F={f:json.load(open(G+f)) for f in os.listdir(G) if f.startswith(pre)}; json.dump(F,open('/tmp/out_%s.json'%pre.strip('_'),'w'),ensure_ascii=False)
    with contextlib.redirect_stdout(io.StringIO()): u,e=upload_local_file('/tmp/out_%s.json'%pre.strip('_'))
    print(len(F),'of',nn,round(time.time()-t0),{m:round(v-time.time()) for m,v in DEAD.items() if v>time.time()},[l for l in LOG[-5:]]); print((u or {}).get('s3_url') or (u,e))
