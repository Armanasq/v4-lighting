from pathlib import Path
import json,os,time
from palette import PERIODS, PALETTES, CYCLE_ORDER
folder=Path(__file__).parent
config=folder/'profiles.json'
state=folder/'style.txt'
defaults={k:dict(seconds=PERIODS[k],colors=list(PALETTES[k])) for k in CYCLE_ORDER}

import copy
extras={
    'drop':dict(seconds=1.6,colors=[0x00dfff,0x367aff,0x865bff,0xa0ffed],echo=True),
    'music':dict(seconds=1.0,colors=[0x00c5ff,0x36ff99,0xffdc42,0xff4267],gain=0,release=.14)
}
defaults.update(copy.deepcopy(extras))
order=CYCLE_ORDER+tuple(extras)
numbers=dict(zip((1,2,3,4,6,7),order))

def pad_settings(aurora):
    return aurora.setdefault('pad',dict(mode='shared',seconds=10.0,colors=list(aurora['colors']),solid=0x006cb3,key=[3,7]))

def save(path,text):
    temp=path.with_suffix('.'+str(os.getpid())+'.tmp')
    temp.write_text(text,encoding='utf-8')
    for _ in range(10):
        try:
            temp.replace(path)
            return
        except PermissionError:
            time.sleep(.005)
    temp.replace(path)

def load():
    data=json.loads(config.read_text(encoding='utf-8'))
    old=data.pop('random',{})
    data['aurora'].setdefault('per_key',old.get('per_key',True))
    data['aurora'].setdefault('fade',old.get('fade',False))
    for k,v in extras.items():
        data.setdefault(k,copy.deepcopy(v))
    for k in defaults:
        p=data[k]
        if not (0.1<=p['seconds']<=60 and len(p['colors'])>=1 and (k!='ice' or len(p['colors'])==1) and
                all(type(c)==int and 0<=c<=0xffffff for c in p['colors'])):
            raise ValueError('Invalid profile '+k)
    pad=pad_settings(data['aurora'])
    r,c=pad['key']
    if not (pad['mode'] in ('shared','key','cycle','solid') and
            0.1<=pad['seconds']<=60 and len(pad['colors'])>=1 and
            all(type(x)==int and 0<=x<=0xffffff for x in pad['colors']+[pad['solid']]) and
            type(r)==type(c)==int and 0<=r<6 and 0<=c<22):
        raise ValueError('Invalid mousepad settings')
    return data

if not config.exists():
    save(config,json.dumps(defaults,indent=2))
