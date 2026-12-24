import settings_v4 as prefs
from livefx import Live, packed
from palette import ColorOrder
import ctypes as c, ctypes.wintypes as w, http.client, json, time, logging
from pathlib import Path
from palette import IndependentKeys, sample, PALETTES, PERIODS, key_offsets, CYCLE_ORDER
CYCLE_ORDER=prefs.order
from logging.handlers import RotatingFileHandler
folder=Path(__file__).parent
logging.basicConfig(handlers=[RotatingFileHandler(folder/'status.log',maxBytes=100000,backupCount=1)],level=logging.INFO,format='%(asctime)s %(message)s')
user=c.windll.user32
state=folder/'style.txt'
def request(conn,verb,path,data):
    conn.request(verb,'/chromasdk'+path,json.dumps(data),{'Content-Type':'application/json'})
    r=conn.getresponse()
    content=r.read()
    if r.status!=200: raise RuntimeError(r.status)
    result=json.loads(content)
    if result.get('result',0)!=0: raise RuntimeError(result)
    return result

def connect():
    root=http.client.HTTPConnection('localhost',54235,timeout=2)
    root.request('POST','/razer/chromasdk',json.dumps(dict(title='V4 Lighting',description='Keyboard and mousepad lighting',author=dict(name='Local',contact='local'),device_supported=['keyboard','chromalink'],category='application')),{'Content-Type':'application/json'})
    port=json.load(root.getresponse())['sessionid']
    root.close()
    return http.client.HTTPConnection('localhost',int(port),timeout=2)

def close(conn):
    if conn:
        try: request(conn,'DELETE','',{})
        except Exception: pass
        conn.close()

def rgb(style,phase):
    r,g,b=sample(PALETTES[style],phase)
    return r+256*g+65536*b

def main():
    # Keep one SDK session per Windows logon. Only Chroma writes to USB.
    kernel=c.WinDLL("kernel32",use_last_error=True)
    kernel.CreateMutexW.restype=w.HANDLE
    mutex=kernel.CreateMutexW(None,False,"Local\\V4LightingController")
    if not mutex or c.get_last_error()==183:
        return
    logging.info("Chroma SDK only, no direct device writes")
    for i,mod,key in [(i,7,48+i) for i in (0,*prefs.numbers)]+[(8,2,0x5d)]:
        if not user.RegisterHotKey(None,100+i,mod|0x4000,key):
            logging.error('Hotkey unavailable %s',i)
        else: logging.info('Registered %s',i)
    style=state.read_text().strip() if state.exists() else 'sync'
    if style not in (*CYCLE_ORDER,'off'): style='sync'
    offsets=key_offsets(6,22)
    independent=IndependentKeys()
    live=Live()
    order=ColorOrder()
    data=prefs.load()
    random_keys=True
    pad_cfg=prefs.pad_settings(dict(colors=PALETTES['aurora']))
    pad_start=time.monotonic()
    msg=w.MSG()
    conn=None
    start=time.monotonic()
    retry=heartbeat=report=0
    count=0
    check=0
    stamp=None
    while True:
        while user.PeekMessageW(c.byref(msg),None,0,0,1):
            if msg.message!=0x312: continue
            idx=msg.wParam-100
            if idx==8:
                style=CYCLE_ORDER[(CYCLE_ORDER.index(style)+1)%len(CYCLE_ORDER) if style in CYCLE_ORDER else 0]
            else:
                style=prefs.numbers.get(idx,'off')
            prefs.save(state,style)
            logging.info('Shortcut selected %s',style)
            start=time.monotonic()
            report=retry=count=0
        now=time.monotonic()
        if now>=check:
            check=now+.10
            try:
                wanted=state.read_text().strip()
                if wanted in (*CYCLE_ORDER,'off') and wanted!=style:
                    style=wanted
                    start=now
                    report=retry=count=0
                    logging.info('Editor selected %s',style)
                current=prefs.config.stat().st_mtime_ns
                if stamp!=current:
                    data=prefs.load()
                    pad_phase=(now-pad_start)/pad_cfg['seconds']
                    pad_cfg=data['aurora']['pad']
                    pad_start=now-pad_phase*pad_cfg['seconds']
                    random_keys=data['aurora'].get('independent',True)
                    phase=(now-start)/PERIODS.get(style,1)
                    for name,profile in data.items():
                        PERIODS[name]=profile['seconds']
                        PALETTES[name]=tuple(profile['colors'])
                    start=now-phase*PERIODS.get(style,1)
                    stamp=current
                    logging.info('Loaded settings, Aurora %.2fs',PERIODS['aurora'])
            except (OSError,ValueError,TypeError,KeyError) as e:
                logging.warning('Settings read failed %s',e)
                check=now+1
        live.select(style)
        if style=='off':
            if conn:
                close(conn)
                conn=None
                logging.info('Released SDK session to Synapse and Chroma')
            time.sleep(.025)
            continue
        if now<retry:
            time.sleep(.04)
            continue
        try:
            if not conn:
                conn=connect()
                logging.info('SDK opened')
                heartbeat=now+1
                report=0
            if now>=heartbeat:
                request(conn,'PUT','/heartbeat',{})
                heartbeat=now+1
            phase=(now-start)/PERIODS[style]
            color=rgb(style,phase)
            if style in prefs.extras:
                keys,live_pad=live.render(data[style],phase,now)
            elif style=='aurora':
                def pixel(key):
                    return packed(order.pixel(key,PALETTES[style],phase,offsets[key],data[style],independent))
                keys=[[pixel((r,k)) for k in range(22)] for r in range(6)]
            else:
                keys=[[color]*22]*6
            request(conn,'PUT','/keyboard',dict(effect='CHROMA_CUSTOM',param=keys))
            pad_color=rgb(style,phase+0.137/PERIODS[style])
            if style=='aurora':
                mode=pad_cfg['mode']
                if mode=='shared' and (data['aurora'].get('hold') or data['aurora'].get('random_next',True)):
                    pad_color=keys[3][7]
                elif mode=='key':
                    row,col=pad_cfg['key']
                    pad_color=keys[row][col]
                elif mode in ('cycle','solid'):
                    if mode=='cycle':
                        r,g,b=sample(pad_cfg['colors'],(now-pad_start+0.137)/pad_cfg['seconds'])
                    else:
                        x=pad_cfg['solid']
                        r,g,b=x>>16,(x>>8)&255,x&255
                    pad_color=r+256*g+65536*b
            if style in prefs.extras:pad_color=live_pad
            elif style=='aurora' and mode=='cycle' and pad_cfg.get('shuffle',False):
                pad_color=packed(order.step('pad',pad_cfg['colors'],(now-pad_start+0.137)/pad_cfg['seconds'],True))
            request(conn,'PUT','/chromalink',dict(effect='CHROMA_CUSTOM',param=[pad_color]*5))
            live.publish(keys,pad_color)
            count+=1
            if now>=report:
                logging.info('%s keyboard + Chroma Link accepted, frames %d',style,count)
                report=now+15
                count=0
        except Exception as e:
            logging.warning('SDK retry %r',e)
            close(conn)
            conn=None
            retry=time.monotonic()+3
        time.sleep(max(.001,1/(60 if style in ("music","drop","aurora") else 30)-(time.monotonic()-now)))
if __name__=='__main__': main()





