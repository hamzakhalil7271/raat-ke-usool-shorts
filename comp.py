"""comp.py s.json artdir out.mp4 : moves the still paintings in 2.5D (depth), fog, light flicker, captions, horror sound"""
import json,os,subprocess,sys,numpy as np,cv2,onnxruntime as ort
from multiprocessing import Pool
from PIL import Image,ImageDraw,ImageFont
S=json.load(open(sys.argv[1],encoding='utf-8')); A=sys.argv[2]; O=os.path.dirname(sys.argv[1]); W,H,FPS,SR=1080,1920,30,44100; M=os.environ.get('MODELS','models'); C=S['scenes']; cv2.setNumThreads(1)
F=ImageFont.truetype(os.path.join(os.path.dirname(os.path.abspath(__file__)),'Poppins.ttf'),78)
try: F.set_variation_by_axes([800])
except Exception: pass
def prep(i):
    im=cv2.imread(f'{A}/{i:02d}.png'); im=cv2.resize(im,(W,H),interpolation=cv2.INTER_LANCZOS4); b=cv2.GaussianBlur(im,(0,0),2); im=cv2.addWeighted(im,1.35,b,-.35,0)
    x=cv2.resize(im,(294,518))[:,:,::-1].astype(np.float32)/255; x=((x-[.485,.456,.406])/[.229,.224,.225]).transpose(2,0,1)[None].astype(np.float32)
    s=ort.InferenceSession(f'{M}/depth.onnx',providers=['CPUExecutionProvider']); d=np.squeeze(s.run(None,{s.get_inputs()[0].name:x})[0]); d=(d-d.min())/(np.ptp(d)+1e-6)
    d=cv2.dilate(d.astype(np.float32),np.ones((9,9))); d=cv2.GaussianBlur(cv2.resize(d,(W,H)),(0,0),12); np.savez(f'{O}/p{i}.npz',im=im,d=(d*255).astype(np.uint8))
rng=np.random.default_rng(5); n=cv2.GaussianBlur(np.tile(rng.random((60,34),np.float32),(3,3)),(0,0),3)[60:120,34:68]
FOG=cv2.resize(np.tile((n-n.min())/np.ptp(n),(1,3)),(W*3//4,H//4),interpolation=cv2.INTER_CUBIC); PX=W//4
yy,xx=np.mgrid[0:H,0:W].astype(np.float32); VIG=(1-.55*np.clip(((xx/W-.5)**2*1.7+(yy/H-.5)**2*1.5)*2,0,1)); DU=rng.random((38,4))
def cap(s,t):
    ws=s['words']; k=max([j for j,w in enumerate(ws) if w[0]<=t+.05],default=0); g=k//3*3
    if g and len(ws)-g==1 and False: g-=3
    L=[(w[2].lstrip('*'),w[2].startswith('*'),j<=k) for j,w in enumerate(ws)][g:g+3]
    im=Image.new('RGBA',(W,300)); d=ImageDraw.Draw(im); lines=[[]]
    for w in L:
        if lines[-1] and d.textlength(' '.join(x[0] for x in lines[-1]+[w]),F)>W-150: lines.append([])
        lines[-1].append(w)
    for a,l in enumerate(lines):
        x=(W-d.textlength(' '.join(w[0] for w in l),F))/2
        for w in l: d.text((x,20+a*96),w[0],font=F,fill=(255,70,60,255) if w[1] else (255,255,255,255) if w[2] else (190,200,205,235),stroke_width=9,stroke_fill=(0,0,0,255)); x+=d.textlength(w[0]+' ',F)
    return g,k,np.asarray(im)
def shot(a):
    i,f0=a; s=C[i]; N=round(s['dur']*FPS); z=lambda j:(lambda q:(q['im'],q['d'].astype(np.float32)/255))(np.load(f'{O}/p{j}.npz')); cur=z(i); prev=z(i-1) if s['mode']=='E' else None
    fx=s['fx']; dirn=(-1 if i%2 else 1); out=cv2.VideoWriter(f'{O}/c{i:02d}.avi',cv2.VideoWriter_fourcc(*'MJPG'),FPS,(W,H)); out.set(cv2.VIDEOWRITER_PROP_QUALITY,93); r=np.random.default_rng(i); old=None; cut=int(N*.34)
    for f in range(N):
        u=f/N; t=f/FPS; T=f0+f; im,d=prev if prev and f<cut else cur
        zm=1.05+(.16 if 'zoom' in fx else .075)*(u if i%3 or 'zoom' in fx else 1-u); px=dirn*26*(u-.5)+3*np.sin(t*1.3); py=9*np.sin(t*.9+i)
        if prev and f>=cut: h=max(0,1-(f-cut)/9); zm+=.09*h; px+=r.normal()*16*h; py+=r.normal()*16*h
        zm,px,py=float(zm),float(px),float(py); k=(d-.45); mx=(xx-W/2)/(zm*(1+.05*k*u))+W/2-px*k*1.6; my=(yy-H/2)/(zm*(1+.05*k*u))+H/2-py*k
        g=cv2.remap(im,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
        o=int(T*.55)%PX; o2=int(T*.9)%PX; fog=cv2.resize((FOG[:,o:o+PX]*.5+FOG[::-1,PX-o2:2*PX-o2]*.5),(W,H)); fog=np.clip((fog-.42)*1.5,0,1)*(.1+.3*(yy/H)**2)*(1.15-d)
        L=1+.025*np.sin(t*9)+.02*np.sin(t*23)
        if 'flick' in fx and (cut-9<=f<cut+5 or (not prev and .5<u<.62)): L*=(.06 if (f//2)%2==0 else 1.1)
        L=float(L)
        if f<4 and i and 'sting' in fx: L*=1.25-.06*f
        g=cv2.multiply(g,cv2.merge([VIG*L]*3),dtype=cv2.CV_32F); fg=cv2.merge([fog*c for c in (150,140,118)]); g=np.clip(g+fg*L,0,255).astype(np.uint8)
        for a_,b_,c_,e_ in DU:
            x=int(((a_+t*.012*(1+c_)+.02*np.sin(t+e_*9))%1)*W); y=int(((b_-t*.018*(.4+e_))%1)*H); cv2.circle(g,(x,y),1+int(c_*2.5),tuple(int(v) for v in np.minimum(255,g[y,x].astype(int)+55)),-1,cv2.LINE_AA)
        q=cap(s,t) if old is None or True else old; m=q[2]; al=m[:,:,3:].astype(np.float32)/255; y0=1290; g[y0:y0+300]=(g[y0:y0+300]*(1-al)+m[:,:,2::-1]*al).astype(np.uint8)
        out.write(g)
    out.release()
R=np.random.default_rng(3); T=lambda d:np.arange(int(d*SR))/SR
def nz(d,k): x=R.normal(size=int(d*SR)+k); return np.convolve(x,np.ones(k)/k,'valid')[:int(d*SR)]*np.sqrt(k)
def bell(f=1180): t=T(2.4); return sum(np.sin(2*np.pi*f*m*t)*np.exp(-t*(2+m))/m for m in (1,2.76,5.4))*.45
def knock():
    o=np.zeros(int(2*SR))
    for k in range(4 if R.random()<.5 else 3): t=T(.22); x=(np.sin(2*np.pi*95*t)+.5*nz(.22,12))*np.exp(-t*28); i=int(k*.42*SR); o[i:i+len(x)]+=x
    return o*.95
def ring(): t=T(1.6); return (np.sin(2*np.pi*440*t)+np.sin(2*np.pi*480*t))*(np.sin(2*np.pi*20*t)>0)*np.minimum(1,(1.6-t)*8)*.22
def static(): t=T(2.2); return np.diff(nz(2.2,2),prepend=0)*(.5+.5*np.sin(t*5)**2)*np.minimum(1,(2.2-t)*3)*.12+np.sin(2*np.pi*(320+50*np.sin(t*3))*t)*.03
def tick(): o=np.zeros(int(3*SR)); [o.__setitem__(slice(int(k*.5*SR),int(k*.5*SR)+900),nz(900/SR,2)[:900]*np.exp(-np.arange(900)/120)*.5) for k in range(6)]; return o
def creak(): t=T(1.5); f=180+90*np.sin(t*2.4); return np.sign(np.sin(2*np.pi*np.cumsum(f)/SR))*nz(1.5,6)*np.sin(np.pi*t/1.5)*.16
def scratch(): o=np.zeros(int(2*SR)); t=T(.3); [o.__setitem__(slice(int(k*SR),int(k*SR)+len(t)),np.diff(nz(.3,3),prepend=0)*np.sin(np.pi*t/.3)*.5) for k in (0,.38,.9,1.3)]; return o
def rain(): t=T(4.2); return nz(4.2,3)*np.minimum(1,np.minimum(t*2,(4.2-t)*2))*.07
def sting(): t=T(2.2); return (sum(np.sin(2*np.pi*f*(1+.004*np.sin(t*31))*t) for f in (622,659,933,988))*.13*np.exp(-t*2.1)+np.sin(2*np.pi*(52-8*t)*t)*np.exp(-t*2.6)*1.1)*np.minimum(1,t*60)
def flick(): t=T(.45); return np.sign(np.sin(2*np.pi*100*t))*(np.sin(2*np.pi*15*t)>0)*.16
def zoom(): t=T(2.); return nz(2.,40)*(t/2)**2*.25
def sound():
    N=int(sum(s['dur'] for s in C)*SR); v=np.zeros(N+SR*5); fx=v.copy(); mu=v.copy(); a=0
    def put(b,x,t,g=1): i=int(max(0,t)*SR); b[i:i+len(x)]+=x*g
    for i,s in enumerate(C):
        put(v,np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',f'{O}/v{i}.mp3','-f','f32le','-ac','1','-ar',str(SR),'-']),np.float32),a)
        for n in s['fx']: put(fx,globals()[n](),a+(s['dur']*.34 if s['mode']=='E' and n in('sting','flick') else .05),.75)
        a+=s['dur']
    t=np.arange(N)/SR; rise=.6+.4*t/t[-1]; mu[:N]=(np.sin(2*np.pi*55*t)+.7*np.sin(2*np.pi*55.6*t)+.5*np.sin(2*np.pi*82.4*t+2*np.sin(t*.4))+.18*np.sin(2*np.pi*233*t)*(np.sin(t*.35)**4)+.15*np.sin(2*np.pi*247*t)*(np.sin(t*.35+.2)**4))*(.7+.3*np.sin(t*.5))*rise; mu[:N]+=nz(N/SR,60)[:N]*.5*(.5+.5*np.sin(t*.23))
    b=0
    while b<N/SR-1: h=T(.2); [put(mu,np.sin(2*np.pi*48*h)*np.exp(-h*16)*g,b+o) for o,g in((0,2.2),(.24,1.5))]; b+=1.25-.4*b/(N/SR)
    vv=v[:N]; e=np.convolve(vv,np.r_[1,np.zeros(int(.09*SR)),.16,np.zeros(int(.12*SR)),.09],'full')[:N] if 0 else vv+.14*np.r_[np.zeros(int(.09*SR)),vv][:N]+.08*np.r_[np.zeros(int(.21*SR)),vv][:N]
    m=e/max(1e-6,abs(e).max())*.95+fx[:N]*.45+mu[:N]*.075; m[-SR//3:]*=np.linspace(1,0,SR//3); m.astype(np.float32).tofile(f'{O}/a.raw')
if __name__=='__main__':
    f=0; J=[]
    for i,s in enumerate(C): J.append((i,f)); f+=round(s['dur']*FPS)
    J.sort(key=lambda j:-C[j[0]]['dur'])
    with Pool(os.cpu_count()) as p: p.map(prep,range(len(C)),1); p.map(shot,J,1)
    sound(); open(f'{O}/l.txt','w').writelines(f"file 'c{i:02d}.avi'\n" for i in range(len(C)))
    subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-i',f'{O}/l.txt','-f','f32le','-ar',str(SR),'-ac','1','-i',f'{O}/a.raw','-af','loudnorm=I=-14:TP=-1.2','-ar','48000','-c:v','libx264','-preset','medium','-crf','22','-maxrate','9M','-bufsize','18M','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-shortest','-movflags','+faststart',sys.argv[3]],check=True)
