"""writer.py [want] : writes new complete horror stories into tales_ai/ (Google Gemini free tier, key in GEMINI_API_KEY). A story is saved only when the format check and a second, strict reading pass."""
import glob,json,os,re,sys,time,urllib.request
from tales import T
KEY=os.environ.get('GEMINI_API_KEY','').strip(); API='https://generativelanguage.googleapis.com/v1beta/'
FX={'zoom','sting','flick','bell','knock','ring','static','tick','creak','scratch','rain'}
BAN=re.compile(r'suicide|khudkushi|rape|allah|quran|namaz|masjid|jinnat|bomb|terror(ist|ism)|politic|naked|gore|severed|خودکشی|قرآن|نماز|مسجد|اللہ',re.I)
def http(u,body=None):
    r=urllib.request.Request(u,json.dumps(body).encode() if body else None,{'Content-Type':'application/json','x-goog-api-key':KEY})
    with urllib.request.urlopen(r,timeout=180) as f: return json.load(f)
def models():
    M=[m['name'] for m in http(API+'models?pageSize=200')['models'] if 'generateContent' in m.get('supportedGenerationMethods',[])]
    f=[m for m in M if re.fullmatch(r'models/gemini-[\d.]+-flash',m)]; f.sort(key=lambda n:-float(re.search(r'gemini-(\d+(?:\.\d+)?)',n)[1])); return f[:5]   # no lite models: their Urdu is too weak
MODELS=[]; CALLS=0; MAXCALLS=10   # other channels share the free quota
def ask(prompt,temp):
    global MODELS,CALLS
    if CALLS>=MAXCALLS: raise SystemExit(f'{CALLS} Gemini calls used, stopping for today')
    MODELS=MODELS or models(); last=None
    for k in range(3):
        for m in list(MODELS):
            if CALLS>=MAXCALLS: raise SystemExit(f'{CALLS} Gemini calls used, stopping for today')
            try:
                j=http(API+m+':generateContent',dict(contents=[dict(role='user',parts=[dict(text=prompt)])],generationConfig=dict(temperature=temp,responseMimeType='application/json'))); CALLS+=1; print('answered by',m,f'({CALLS}/{MAXCALLS})')
                t=''.join(p.get('text','') for p in j['candidates'][0]['content']['parts'] if not p.get('thought')); return json.loads(re.sub(r'^```(json)?|```$','',t.strip()))
            except Exception as e:
                c=getattr(e,'code',None); b=e.read().decode('utf-8','replace') if c else ''; last=f'{m} {type(e).__name__} {c or ""}'; print('model retry',last)
                MODELS.remove(m)
                if c!=404 and 'PerDay' not in b: MODELS.append(m)   # busy: last in line; day quota used up or gone: dropped
                time.sleep(6)
        if not MODELS: break
        time.sleep(45)
    raise SystemExit('Gemini not answering: '+str(last))
def fix(d):
    # small slips of the model are repaired here instead of costing another try
    if not isinstance(d,dict): return d
    def pic(p):
        p=re.sub(r'\{+\s*(in|ins|inside)\s*\}+','{in}',p,flags=re.I); p=re.sub(r'\{+\s*(out|outside)\s*\}+','{out}',p,flags=re.I); p=re.sub(r'\{+(?!(?:in|out)\})([^{}]*)\}+(?<!\{in\})(?<!\{out\})',r'\1',p)
        fx=[w for g in re.findall(r'\[([^\]]*)\]',p) for w in re.findall('[a-z]+',g.lower()) if w in FX]; p=re.sub(r'\s*\[[^\]]*\]','',p).strip(); p=re.sub(r'^([NSE])\s*[:=.-]\s*',r'\1 ',p)
        return p+(f'[{",".join(dict.fromkeys(fx))}]' if fx else '')
    def line(l):
        if isinstance(l,dict): l='|'.join(str(v) for v in l.values())
        if isinstance(l,list): l='|'.join(map(str,l))
        x=[' '.join(p.split()) for p in str(l).split('|')]; x[0]=re.sub(r'\s+([۔،؟!])',r'\1',x[0].replace('*',''))
        if len(x)>1: x[1]=re.sub(r'\s+([.,?!])',r'\1',x[1])
        if len(x)>1 and 'سی سی ٹی وی' in x[0]: x[1]=re.sub(r'\bcctv\b','C C T V',x[1],flags=re.I)
        if len(x)>2: x[2]=pic(x[2])
        return '|'.join(x)
    if isinstance(d.get('L'),list): d['L']=[line(l) for l in d['L']]
    if d.get('ask'): d['ask']=line(d['ask'])
    for k in('out','ins'):
        if isinstance(d.get(k),str): d[k]=re.sub('[{}]','',d[k])
    return d
def check(d,used=()):
    e=[]
    for k in('id','title','cap','look','out','ins','L','ask'):
        if not d.get(k): return [f'{k} missing']
    if not all(isinstance(d[k],str) for k in('id','title','cap','look','out','ins','ask')) or not isinstance(d['L'],list): return ['wrong field types']
    if not re.fullmatch(r'[a-z0-9-]{4,30}',d['id']) or d['id'] in used: e.append('id must be new, a-z 0-9 and -')
    if not 15<=len(d['title'])<=75 or re.search('[\u0600-\u06ff]',d['title']+d['cap']): e.append('title 15-75 characters, title and cap in Roman Urdu')
    if not 11<=len(d['L'])<=15: e.append('L needs 11-15 lines')
    tot=0
    for i,l in enumerate(d['L']+[d['ask']]):
        x=str(l).split('|'); last=i==len(d['L'])
        if len(x)!=(2 if last else 3): e.append(f'line {i+1}: wrong number of | parts'); continue
        a,b=x[0].split(),x[1].split(); tot+=len(a)
        if abs(len(a)-len(b))>1: e.append(f'line {i+1}: urdu has {len(a)} words, roman has {len(b)}: {x[0]} | {x[1]}')   # voice.py copes with one word more or less
        if not 4<=len(a)<=15: e.append(f'line {i+1}: use 4-15 words')
        if re.search(r'[A-Za-z0-9*]',x[0]) or any(c.isalpha() and not '\u0600'<=c<='\u06ff' for c in x[0]) or re.search('[\u0600-\u06ff]',x[1]): e.append(f'line {i+1}: first part only Urdu script without digits, second only latin letters: {l[:120]}')
        if last: continue
        m=re.fullmatch(r'([NSE]) ([^\[\]]{25,330})(?:\[([a-z,]+)\])?',x[2].strip())
        if not m: e.append(f'line {i+1}: bad picture part (needs N, S or E, a space, 25-330 characters): {x[2][:120]}'); continue
        if m[3] and set(m[3].split(','))-FX: e.append(f'line {i+1}: unknown effect')
        if m[1]=='E' and (i==0 or str(d['L'][i-1]).split('|')[-1][:1]=='E'): e.append(f'line {i+1}: E must follow an N or S line')
        if '{' in re.sub(r'\{(in|out)\}','',m[2]): e.append(f'line {i+1}: only {{in}} and {{out}} are allowed: {x[2][:120]}')
    if not 85<=tot<=175: e.append(f'{tot} words in total, need 85-175')
    if sum('|N ' in str(l) for l in d['L'])<4: e.append('at least 4 N lines')
    if BAN.search(json.dumps(d,ensure_ascii=False)): e.append('no religion, politics, self-harm, terror or gore')
    return e
def main(want):
    if not KEY: print('no GEMINI_API_KEY, writer skipped'); return
    old=T+[json.load(open(f,encoding='utf-8')) for f in sorted(glob.glob('tales_ai/*.json'))]; ex=json.dumps(T[4],ensure_ascii=False); made=0
    plots=[d['id']+': '+d['title']+' / '+d['cap']+' / ends: '+d['L'][-1].split('|')[1] for d in old]
    ideas=ask(f'''You invent viral Urdu horror short stories for Pakistan, told in second person ("tum"). Already told, never repeat their place, idea, structure or twist: {json.dumps(plots,ensure_ascii=False)}
Give 6 very different ideas, each with another kind of story (examples: time loop, a friend who is not real, an object with a price, a wrong turn, a warning from the future, a rule broken long ago, a kind ghost, the narrator is the danger). Everyday Pakistani places and objects. Creepy, clever, never bloody; no religion, no jinn, no politics, no self-harm. JSON list of {{"idea":"3 sentences with the twist","why":"why the last line shocks"}}.''',1.1)
    for it in ideas:
        if made>=want: break
        print('IDEA',it.get('idea') if isinstance(it,dict) else it); errs=''
        for tr in range(4):
            d=ask(f'''Write this horror story as a 55-75 second Urdu short: {json.dumps(it,ensure_ascii=False)}
Simple spoken Pakistani Urdu, "tum", short tense sentences, each line pushes the story on, the first line hooks in 3 seconds, the last line is the twist. It must make sense and be understood by hearing it once.
Format: one JSON object with id, title (Roman Urdu), cap (one Roman Urdu teaser sentence), look (his clothes, English), out and ins (the outside and inside place, English, without the man), L (11-15 lines), ask ("urdu|roman" question to viewers; ask must also be "Urdu script|Roman Urdu" with a | between).
Each line of L is "urdu|roman|picture". Roman Urdu is the same sentence word for word: exactly the same number of space-separated words. Put * before the 1-3 most important roman words. Numbers in words.
picture = one letter, a space, an English description of ONE still drawing of exactly what is said, then effects. N = the hero is in it (write "he ..."). S = the hero is not in it. E = the previous picture with one new thing in it; describe only the new thing, name who or what changes; use E at most twice, only after an N or S line. {{in}} and {{out}} stand for the place. Never ask for readable text in a picture. Every S line must describe place and light by itself.
Effects in square brackets at the end, only from: {', '.join(sorted(FX))} (sting = shock sound, flick = light flicker for something that appears, zoom = slow push in).
Perfect example: {ex}
{errs}''',.8)
            if isinstance(d,list) and d: d=d[0]
            d=fix(d); r=check(d,{o['id'] for o in old}) if isinstance(d,dict) else ['one JSON object please']
            if not r:
                v=ask(f'''You are a strict Pakistani editor. Read this story from a horror channel (first part of each line is what is spoken, second the same in Roman Urdu, third the picture): {json.dumps(d,ensure_ascii=False)}
Older stories: {json.dumps(plots[-25:],ensure_ascii=False)}
Return JSON {{"score":1-10,"natural_urdu":true/false,"makes_sense":true/false,"roman_matches":true/false,"pictures_match":true/false,"copy_of":"id of the ONE older story that has the same place AND the same main idea AND the same twist, else empty string","ending":"one sentence: who or what is the danger and what the last line reveals","ending_clear":true/false (would a listener understand the twist after hearing it once?),"spelling_ok":true/false (every Urdu word correctly spelled),"problems":["..."]}}. 8 means people would watch to the end. copy_of: same mood, pace, length, format or horror style is normal for this channel and is NOT a copy.''',.2)
                if isinstance(v,dict) and float(v.get('score') or 0)>=8 and all(v.get(k) is True for k in('natural_urdu','makes_sense','roman_matches','pictures_match','ending_clear','spelling_ok')) and 'copy_of' in v and v['copy_of'] in ('',None,'none','None'):
                    os.makedirs('tales_ai',exist_ok=True); f=f'tales_ai/{int(time.time())}-{d["id"]}.json'; json.dump({k:d[k] for k in('id','title','cap','look','out','ins','L','ask')},open(f,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
                    print('SAVED',f,v['score']); old.append(d); plots.append(d['id']+': '+d['title']+' / '+d['cap']); made+=1; break
                r=[str(v)[:900]]
            print(' try',tr+1,[x[:260] for x in r[:6]]); errs='Your last version had these problems, fix them all: '+'; '.join(r)[:1500]+'\nLast version: '+json.dumps(d,ensure_ascii=False)
    print('new stories:',made)
    if not made: sys.exit(1)
if __name__=='__main__': main(int(sys.argv[1]) if len(sys.argv)>1 else 1)
