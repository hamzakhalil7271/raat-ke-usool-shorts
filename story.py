"""story.py N ep.json : story number N (no AI writer, no internet) | story.py check"""
import json,random,re,sys
from bank import *
from tales import T
import glob
T=T+[json.load(open(f,encoding='utf-8')) for f in sorted(glob.glob('tales_ai/*.json'))]   # written by writer.py
def tale(n):
    # the oldest story that no finished video used; a finished number keeps its own story
    R=[json.load(open(f,encoding='utf-8')) for f in glob.glob('ready/*.json')]; me=[r['sig'] for r in R if r['id'].startswith(f'{n:04d}-')]
    if me: return next((d for d in T if 't-'+d['id']==me[0]),None)
    used={r['sig'] for r in R}; free=[d for d in T if 't-'+d['id'] not in used]
    return free[0] if free and (n%2 or len(free)>8) else None
STY='Dark graphic novel horror illustration, hand painted 2D animation film still, clean ink outlines, detailed painted background, muted dark grey-blue colors with small warm yellow lamp light, natural skin tones, set in Pakistan, long shadows, thin fog, eerie mood. '
NUM=[('پہلا اصول۔','*pehla *usool.'),('دوسرا اصول۔','*doosra *usool.'),('تیسرا اصول۔','*teesra *usool.'),('آخری اصول۔','*aakhri *usool.')]
FACES=['short black hair and a short beard','wavy dark hair and a thin moustache','messy black hair and light stubble','neat side-parted black hair and a trimmed beard']
def pack(n,id,t,cap,sig,he,ins,out,L,tag):
    S=[]
    for l in L:
        u,ro,sh=l.split('|'); fx=re.findall(r'\[(.*?)\]',sh); fx=fx[0].split(',') if fx else []; q=re.sub(r'\[.*?\]','',sh[2:]).replace('{in}',ins).replace('{out}',out)
        S.append(dict(ur=u,ro=ro,mode=sh[0],prompt=q,fx=fx))
    return dict(id=f'{n:04d}-{id}',title=t,caption=f'{cap} 💀 (Farzi kahani, sirf entertainment)',hashtags=['#horrorstory','#urdustories',tag,'#raatkeusool','#shorts'],sig=sig,style=STY,hero=he,place=ins,scenes=S,seed=n*101+7)
def story(n):
    # every second video is a complete story of its own (every video while many wait); when all are used, the usool videos go on alone
    d=tale(n)
    if d: return pack(n,d['id'],d['title'],d['cap'],'t-'+d['id'],f"a South Asian man, 28 years old, {FACES[n//2%4]}, wearing {d['look']}",d['ins'],d['out'],d['L']+[d['ask']+'|N he stares straight at the viewer from the darkness, half of his face in shadow'],'#khaufnaak')
    # places and rules are dealt like cards: nothing returns until the whole deck was used
    deal=lambda k,i,s:random.Random(f'{s}{i//len(k)}').sample(k,len(k))[i%len(k)]
    r=random.Random(n*7919+1); p=deal(sorted(P),n,'p'); ks=[]; i=n*4
    while len(ks)<4:
        k=deal(sorted(R),i,'r'); i+=1
        if k not in ks: ks.append(k)
    e=deal(list(range(len(END))),n,'e'); pu,pr,pt,look,out,ins=P[p]
    he=f'a South Asian man, 28 years old, {r.choice(FACES)}, wearing {look}'
    L=[r.choice(HOOK).format(pu,pr)+'|S wide shot, {out}, at night, one weak light, moonlight and fog',r.choice(HOOK2)+'|N he stands behind his desk in {in}, looking at an old stained yellow paper nailed to the wall, its handwriting too faded to read']
    for (u,ro),k in zip(NUM,ks): L+=[f'{u} {l}' if 0 else '|'.join((u+' '+x[0],ro+' '+x[1],x[2])) if j==0 else l for j,l in enumerate(R[k]) for x in [l.split('|')]]
    L+=END[e][:2]; u,ro,sh=END[e][2].split('|'); L+=['|'.join((u,ro,sh))]; a=r.choice(ASK).split('|'); L+=[a[0]+'|'+a[1]+'|N he stares straight at the viewer from the darkness in {in}, half of his face in shadow']
    t=random.Random(n).choice([f'{pt} Ki Night Shift Ke 4 Usool',f'{pt} Mein Raat Ki Naukri',f'Kya Tum {pt} Mein Yeh Job Karo Ge?',f'{pt} Ke 4 Khaufnaak Usool'])
    return pack(n,p,t,t,'-'.join([p]+sorted(ks)+[str(e)]),he,ins,out,L,'#nightshift')
if __name__=='__main__':
    if sys.argv[1]=='check':
        for w in [HOOK,HOOK2,ASK]+list(R.values())+END+[d['L']+[d['ask']] for d in T]:
            for l in w:
                x=l.split('|'); a,b=x[0].split(),x[1].split()
                if len(a)!=len(b): print(len(a),len(b),l[:150])
        print(len({story(n)['sig'] for n in range(3000)}),'different of 3000')
    else: json.dump(story(int(sys.argv[1])),open(sys.argv[2],'w',encoding='utf-8'),ensure_ascii=False,indent=1)
