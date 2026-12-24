"""Local lighting effects. Only the rendered preview is shared with the editor."""
import ctypes,math,random,time,threading,collections,mmap,json,logging
import numpy as np

def packed(rgb):
    r,g,b=map(int,rgb)
    return r+256*g+65536*b

def unpack(x):
    return (x>>16,(x>>8)&255,x&255)

def gradient(colors,t):
    t=min(1,max(0,t))*(len(colors)-1)
    i=int(t)
    a,b=unpack(colors[i]),unpack(colors[min(i+1,len(colors)-1)])
    return tuple(round(x+(y-x)*(t-i)) for x,y in zip(a,b))

class Shuffle:
    def __init__(self):
        self.states={}
        self.rng=random.Random()
    def pick(self,key,colors,t,fade=False):
        old=self.states.get(key)
        if not old or old[1] not in colors or t<old[2]:
            a=b=self.rng.choice(colors)
            start=t
        else:
            a,b,start=old
        if t>=start+1:
            a=b
            b=self.rng.choice([x for x in colors if x!=a] or [a])
            start+=int(t-start)
        self.states[key]=(a,b,start)
        if fade:
            u=min(1,(t-start)*3)
            return packed(gradient([a,b],u*u*(3-2*u)))
        return packed(unpack(b))

# Chroma positions for the standard full-size keyboard and numeric keypad.
def layout():
    out={}
    def row(y,x,ids):
        for i,k in enumerate(ids):
            if k:out[k]=(y,x+i)
    row(0,1,[27]);row(0,3,range(112,124));row(0,15,[44,145,19])
    row(1,1,[192,*map(ord,'1234567890'),189,187,8,45,36,33,144,111,106,109])
    row(2,1,[9,*map(ord,'QWERTYUIOP'),219,221,220,46,35,34,103,104,105,107])
    row(3,1,[20,*map(ord,'ASDFGHJKL'),186,222,None,13])
    row(3,18,[100,101,102])
    row(4,1,[160,226,*map(ord,'ZXCVBNM'),188,190,191,None,161])
    row(4,16,[38,None,97,98,99])
    row(5,1,[162,91,164,None,None,None,32,None,None,None,165,92,93,163,37,40,39,None,96,110])
    return out

class Ripples:
    def __init__(self):
        self.drops=collections.deque(maxlen=32)
        self.stop=threading.Event()
        self.pending=collections.deque(maxlen=32)
    def listen(self):
        # No text conversion or key history. Only short-lived LED coordinates.
        positions=layout()
        pressed=ctypes.windll.user32.GetAsyncKeyState
        prev={k for k in positions if pressed(k)&32768}
        while not self.stop.wait(.005):
            down={k for k in positions if pressed(k)&32768}
            for key in down-prev:
                self.pending.append(positions[key])
            prev=down
    def add(self,y,x,now,colors):
        self.drops.append((now,y,x,unpack(random.choice(colors))))
    def frame(self,now,p):
        while self.pending:self.add(*self.pending.popleft(),now,p['colors'])
        grid=np.zeros((6,22,3))
        pad=np.zeros(3)
        y,x=np.ogrid[:6,:22]
        duration=p['seconds']
        while self.drops and now-self.drops[0][0]>duration:self.drops.popleft()
        for start,r,col,color in self.drops:
            t=(now-start)/duration
            radius=23*t
            delta=np.hypot((y-r)*1.10,x-col)-radius
            level=np.exp(-.5*(delta/.72)**2)
            if p.get('echo',True):
                level+=.36*np.exp(-.5*((delta+2.7)/.63)**2)
            strength=(1-t)**1.4
            grid+=level[:,:,None]*strength*color
            pad+=np.array(color)*strength*math.exp(-t*6)
        return [[packed(v) for v in row] for row in np.minimum(255,grid)],packed(np.minimum(255,pad))

class Analyzer:
    def __init__(self,rate):
        self.rate=rate
        self.size=8192*max(1,round(rate/48000))
        self.windows=[np.hanning(self.size//div) for div in (1,2,8)]
        self.edges=np.geomspace(30,min(20000,rate*.48),111)
        self.centers=np.sqrt(self.edges[:-1]*self.edges[1:])
        self.env=np.zeros(110)
        self.last=time.monotonic()
    def analyze(self,samples,gain=0,release=.14):
        # Different time windows for bass resolution and treble transients.
        # Combine channel powers so opposite phases do not cancel.
        peaks=np.zeros(110)
        top=(0.,0.)
        for w,lo,hi in zip(self.windows,(0,180,1200),(180,1200,22000)):
            n=len(w)
            size=n*(4 if lo==0 else 2)
            z=np.fft.rfft(samples[-n:]*w[:,None],n=size,axis=0)
            a=np.sqrt(np.mean(np.abs(z)**2,axis=1))*2/w.sum()
            f=np.fft.rfftfreq(size,1/self.rate)
            mask=(self.centers>=lo)&(self.centers<hi)
            peaks[mask]=np.interp(self.centers[mask],f,a)
            idx=np.searchsorted(self.edges,f)-1
            keep=(f>=max(lo,30))&(f<min(hi,self.edges[-1]))&(idx>=0)&(idx<110)
            np.maximum.at(peaks,idx[keep],a[keep])
            if keep.any():
                k=np.argmax(np.where(keep,a,0))
                if a[k]>top[0] and 0<k<len(a)-1:
                    l,m,r=np.log(a[k-1:k+2]+1e-14)
                    diff=np.clip(.5*(l-r)/(l-2*m+r+1e-14),-.5,.5)
                    top=(a[k],(k+diff)*self.rate/size)
        now=time.monotonic()
        target=np.clip((20*np.log10(peaks+1e-10)+68+gain)/68,0,1)
        self.env=np.maximum(target,self.env*math.exp(-(now-self.last)/release))
        self.last=now
        return self.env.copy(),float(top[1]) if top[0]>0.0004 else 0.

class Sound:
    def __init__(self):
        self.stop=threading.Event()
        self.bands=np.zeros(110)
        self.peak=0
        self.gain=0
        self.release=.14
        self.info='Opening playback device...'
    def run(self):
        import pyaudiowpatch as pa
        while not self.stop.is_set():
            try:
                with pa.PyAudio() as audio:
                    dev=audio.get_default_wasapi_loopback()
                    if not dev.get('isLoopbackDevice'):raise RuntimeError('No loopback device')
                    rate=int(dev['defaultSampleRate'])
                    channels=dev['maxInputChannels']
                    chunks=collections.deque(maxlen=40)
                    def callback(data,count,info,flags):
                        if data:chunks.append(data)
                        return None,pa.paContinue
                    analyzer=Analyzer(rate)
                    buf=np.zeros((analyzer.size,channels),dtype='float32')
                    stream=audio.open(format=pa.paFloat32,channels=channels,rate=rate,input=True,input_device_index=dev['index'],frames_per_buffer=256,stream_callback=callback)
                    self.info=f'{rate/1000:g} kHz  /  {channels} ch'
                    logging.info('Playback loopback %s',self.info)
                    last=time.monotonic()
                    try:
                        while not self.stop.wait(.012):
                            if not stream.is_active():raise RuntimeError('Playback device changed')
                            if chunks:
                                b=b''.join(chunks.popleft() for _ in range(len(chunks)))
                                part=np.frombuffer(b,dtype=np.float32).reshape(-1,channels)[-analyzer.size:]
                                buf=np.roll(buf,-len(part),axis=0)
                                buf[-len(part):]=part
                                last=time.monotonic()
                            elif time.monotonic()-last>.09:buf.fill(0)
                            else:continue
                            self.bands,self.peak=analyzer.analyze(buf,self.gain,self.release)
                    finally:stream.close()
            except Exception as exc:
                self.info='Playback unavailable. Retrying...'
                self.bands=np.zeros(110)
                self.peak=0
                logging.warning('WASAPI %s',exc)
                self.stop.wait(2)
    def frame(self,p):
        self.gain=p.get('gain',0)
        self.release=p.get('release',.14)
        bands=self.bands
        heights=bands.reshape(22,5).max(axis=1)*6
        keys=[]
        for row in range(6):
            color=gradient(p['colors'],(5-row)/5)
            keys.append([packed([v*min(1,max(0,float(h)-5+row)) for v in color]) for h in heights])
        bass=float(np.max(bands[:27]))
        return keys,packed([c*bass for c in gradient(p['colors'],bass)])

def preview_map():
    return mmap.mmap(-1,16384,tagname='Local\\V4LiveLights')
class Live:
    def __init__(self):
        self.memory=preview_map()
        self.style=None
        self.device=None
        self.random=Shuffle()
        self.thread=None
    def select(self,name):
        if self.style==name:return
        if self.device:
            self.device.stop.set()
            if self.thread:self.thread.join(.10)
        self.style=name
        self.device=None
        self.random=Shuffle()
        if name in ('drop','music'):
            self.device=Ripples() if name=='drop' else Sound()
            self.thread=threading.Thread(target=self.device.listen if name=='drop' else self.device.run,daemon=True)
            self.thread.start()
    def render(self,p,phase,now):
        if self.style=='drop':return self.device.frame(now,p)
        if self.style=='music':return self.device.frame(p)
        def pick(i):return self.random.pick(i,p['colors'],phase,p.get('fade',False))
        v=pick(-1)
        if p.get('per_key',True):
            grid=[[pick(r*22+c) for c in range(22)] for r in range(6)]
        else:grid=[[v]*22]*6
        return grid,v
    def publish(self,keys,pad):
        d=self.device if self.style=='music' else None
        payload=json.dumps([self.style,keys,pad,[round(float(v),3) for v in d.bands] if d else [],round(d.peak,1) if d else 0,d.info if d else '',time.monotonic()]).encode()
        self.memory[:len(payload)+1]=payload+b'\0'
