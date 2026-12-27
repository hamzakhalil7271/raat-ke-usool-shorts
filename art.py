"""art.py ep.json outdir [k n] : paints the pictures of a story with FLUX.2 klein (open model, CPU). Shots are split in chains: an E shot needs the picture before it."""
import json,os,subprocess,sys
from PIL import Image,ImageChops,ImageStat
def change(a,b): f=lambda p:Image.open(p).convert('L').resize((72,128)); return ImageStat.Stat(ImageChops.difference(f(a),f(b))).mean[0]
E=json.load(open(sys.argv[1],encoding='utf-8')); O=sys.argv[2]; os.makedirs(O,exist_ok=True); M=os.environ.get('MODELS','models'); SD=os.environ.get('SD','./sd-cli'); W,H=os.environ.get('SIZE','576x1024').split('x')
def draw(out,prompt,seed,refs=(),w=W,h=H):
    if os.path.exists(out): return
    c=[SD,'--diffusion-model',f'{M}/k.gguf','--llm',f'{M}/q.gguf','--vae',f'{M}/vae.safetensors','-p',prompt,'--cfg-scale','1','--steps','4','-W',str(w),'-H',str(h),'-s',str(seed),'-o',out+'.part.png','--attn-type','off,diffusion=flash','-t',str(os.cpu_count())]
    for r in refs: c+=['-r',r]
    for k in range(2):
        if subprocess.run(c,stdout=open(O+'/err.txt','w'),stderr=subprocess.STDOUT).returncode==0 and os.path.getsize(out+'.part.png')>50000: os.replace(out+'.part.png',out); return
        c[c.index('-s')+1]=str(seed+1)
    raise SystemExit('picture failed: '+open(O+'/err.txt').read()[-800:])
hero=f'{O}/hero.png'
S=E['scenes']; chains=[]
for i,s in enumerate(S): chains[-1].append(i) if s['mode']=='E' else chains.append([i])
if len(sys.argv)<4 or sys.argv[3]=='hero': draw(hero,E['style']+f'Character portrait from the waist up, facing the viewer, plain dark grey background: {E["hero"]}.',E['seed'],w=320,h=448)
if len(sys.argv)<4: k,n=0,1
elif sys.argv[3]=='hero': sys.exit()
else: k,n=int(sys.argv[3]),int(sys.argv[4])
load=[0]*n; mine=[]
for c in sorted(chains,key=len,reverse=True):
    j=load.index(min(load)); load[j]+=len(c)
    if j==k: mine+=c
for i in sorted(mine):
    s=S[i]; out=f'{O}/{i:02d}.png'
    if s['mode']=='N': draw(out,E['style']+f'The same man as in the reference picture ({E["hero"]}): {s["prompt"]}. Vertical composition, no text, no letters.',E['seed']+i,[hero])
    elif s['mode']=='S': draw(out,E['style']+s['prompt']+'. Vertical composition, no text, no letters.',E['seed']+i)
    else:
        keep='' if s['prompt'].split()[0].lower() in('he','his','the') and 'reflection' not in s['prompt'] and not s['prompt'].lower().startswith('the old') or S[i-1]['mode']!='N' else f'The young man ({E["hero"]}) stays exactly as he is, do not change his face, hair or age. '
        p=f'{O}/{i-1:02d}.png'; draw(out,f'Add this to the picture, big and clearly visible: {s["prompt"]}. {keep}The place, the drawing style and the camera stay the same. No text.',E['seed']+i,[p])
        if change(p,out)<5: # the model changed nothing: paint the whole scene again with the new thing in it
            os.remove(out); b=S[i-1]; draw(out,E['style']+f'{s["prompt"]}. This happens here: {b["prompt"]}. Vertical composition, no text, no letters.',E['seed']+i+50,[hero] if b['mode']=='N' else [])
    print(i,s['mode'],flush=True)
