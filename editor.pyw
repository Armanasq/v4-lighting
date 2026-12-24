import tkinter as tk
from tkinter import colorchooser
import ctypes,sys,subprocess,time,copy,json,math
import settings_v4 as prefs
from palette import IndependentKeys,SHORTCUTS,sample,key_offsets
from livefx import preview_map,gradient
memory=preview_map()
ctypes.windll.user32.SetProcessDPIAware()
root=tk.Tk()
root.title('V4 Lighting')
root.resizable(False,False)
bg='#11151c'; panel='#1e2531'; fg='#f3f6fc'; muted='#abb8cd'; green='#68edac'
scale=root.winfo_fpixels('1i')/96
def px(n): return round(scale*n)
root.configure(bg=bg,padx=px(26),pady=px(22))
def label(parent,text,size=10,color=fg,bold=False):
    return tk.Label(parent,text=text,font=('Segoe UI',size,'bold' if bold else 'normal'),fg=color,bg=bg,anchor='w',bd=0)
def row(top=12):
    f=tk.Frame(root,bg=bg)
    f.pack(fill='x',pady=(px(top),0))
    return f
def button(parent,text,cmd):
    return tk.Button(parent,text=text,command=cmd,bg=panel,fg=fg,activebackground=green,activeforeground=bg,relief='flat',bd=0,padx=px(11),pady=px(8),font=('Segoe UI',10,'bold'),cursor='hand2')
profiles=prefs.load()
selected=None
phase=0
last=time.monotonic()
head=row(0)
label(head,'V4 Lighting',19,fg,True).pack(side='left')
status=label(head,'Saved on this PC',10,green)
status.pack(side='right')
tabs=row(18)
extra_tabs=row(5)
buttons={}
preview=tk.Canvas(root,width=px(584),height=px(108),bg=panel,highlightthickness=0)
preview.pack(pady=(px(16),0),fill='x')
offset=key_offsets(6,22)
independent=IndependentKeys()
tiles={}
for r in range(6):
    for c in range(22):
        x=14+c*20; y=12+r*14
        tiles[r,c]=preview.create_rectangle(px(x),px(y),px(x+16),px(y+10),width=0)
pad=preview.create_rectangle(px(468),px(14),px(568),px(92),width=px(4))
motion=row(12)
def set_motion(mode):
    profiles['aurora'].setdefault('per_key',True)
    profiles['aurora']['hold']=mode=='hold'
    profiles['aurora']['independent']=bool(mode)
    save()
    show('aurora')
random_button=button(motion,'Smooth per key',lambda:set_motion(True))
legacy_button=button(motion,'Original cycle',lambda:set_motion(False))
hold_button=button(motion,'Steps',lambda:set_motion('hold'))
order_row=tk.Frame(root,bg=bg)
label(order_row,'Next color',11,fg,True).pack(side='left',padx=(0,px(14)))
def set_order(mode):
    p=profiles['aurora']
    p['constant']=mode=='constant'
    p['random_next']=mode!='ordered'
    if mode=='random' and p.get('randomness')==0:p['randomness']=100
    save()
    show('aurora')
ordered=button(order_row,'In order',lambda:set_order('ordered'))
shuffle=button(order_row,'Random',lambda:set_order('random'))
constant=button(order_row,'Random constant',lambda:set_order('constant'))
for choice in (ordered,shuffle,constant):choice.pack(side='left',padx=(0,px(6)))
order_options=tk.Frame(root,bg=bg)
chance=tk.IntVar()
def change_chance(*_):
    if selected!='aurora':return
    p=profiles['aurora']
    if p.get('constant') or not p.get('random_next',True):return
    n=chance.get()
    percent.config(text=f'{n}%')
    if p.get('randomness',100)!=n:
        p['randomness']=n
        save()
def reshuffle():
    p=profiles['aurora']
    p['constant_seed']=p.get('constant_seed',0)+1
    save()
random_label=label(order_options,'Random chance',10,muted)
percent=label(order_options,'',10,green,True)
random_bar=tk.Scale(order_options,from_=0,to=100,variable=chance,resolution=1,showvalue=False,command=change_chance,orient='horizontal',bg=green,troughcolor='#344458',activebackground=green,sliderrelief='flat',sliderlength=px(20),width=px(15),highlightthickness=0,bd=0)
reroll=button(order_options,'Reshuffle',reshuffle)
fixed_help=label(order_options,'Holds the selected colors until you reshuffle.',10,muted)
def show_order(p):
    for w in order_options.winfo_children():w.pack_forget()
    choice=constant if p.get('constant') else shuffle if p.get('random_next',True) else ordered
    for b in (ordered,shuffle,constant):
        b.config(bg=green if choice==b else panel,fg=bg if choice==b else fg)
    if choice==ordered:return
    order_options.pack(before=section,fill='x',pady=(px(7),0))
    if choice==constant:
        reroll.pack(side='left')
        fixed_help.pack(side='left',padx=px(10))
    else:
        chance.set(p.get('randomness',100))
        percent.config(text=f'{chance.get()}%')
        random_label.pack(side='left')
        percent.pack(side='right')
        random_bar.pack(side='left',fill='x',expand=True,padx=px(12))
graph=tk.Canvas(root,width=px(584),height=px(130),bg=panel,highlightthickness=0)
bars=[]
for i in range(110):
    x=px(12+i*5.1)
    bars.append(graph.create_rectangle(x,px(103),x+px(4),px(103),width=0,fill=green))
for hz,text in [(30,'30 Hz'),(100,'100'),(300,'300'),(1000,'1k'),(3000,'3k'),(10000,'10k'),(20000,'20k')]:
    x=12+560*math.log(hz/30)/math.log(20000/30)
    graph.create_text(px(x),px(118),text=text,fill=muted,font=('Segoe UI',8),anchor='w' if hz==30 else 'e' if hz==20000 else 'center')
info=label(root,'',10,muted)
def toggle(setting):
    p=profiles[selected]
    p[setting]=not p.get(setting,setting=='per_key')
    save()
    show(selected)
def option(title,setting):
    return button(motion,title,lambda:toggle(setting))
per_key=option('Per key','per_key')
fades=option('Fade','fade')
echo=option('Second ring','echo')
def response(v):
    profiles['music']['release']=v
    save()
    show('music')
responses=[(button(motion,name,lambda t=t:response(t)),t) for name,t in [('Fast',.055),('Balanced',.14),('Smooth',.32)]]
section=row(12)
title=label(section,'Speed',12,fg,True)
title.pack(side='left')
rate=label(section,'',11,green,True)
rate.pack(side='right')
value=tk.DoubleVar()
def save():
    prefs.save(prefs.config,json.dumps(profiles,indent=2))
    status.config(text='Saved on this PC')
# Logarithmic travel keeps the fast end easy to adjust.
def slider_position(seconds,limit):
    return round(10000*math.log(limit/seconds)/math.log(limit*10))
def seconds_at(position,limit):
    return max(.1,round(limit/(limit*10)**(position/10000),1))
def speed(*_):
    if selected in ('off','ice',None): return
    if selected=='music':
        gain=round(value.get()*48/10000)-18
        rate.config(text=f'{gain:+d} dB')
        if profiles[selected]['gain']!=gain:
            profiles[selected]['gain']=gain
            save()
        return
    seconds=seconds_at(value.get(),30)
    unit='average seconds per fade' if selected=='aurora' and profiles['aurora'].get('independent',True) else 'seconds per cycle'
    if selected=='drop':unit='seconds to cross'
    if profiles[selected].get('hold'):unit='seconds per change'
    if selected=='aurora' and profiles[selected].get('constant'):unit='seconds per fade'
    rate.config(text=f'{seconds:.1f} {unit}')
    if profiles[selected]['seconds']!=seconds:
        profiles[selected]['seconds']=seconds
        save()
bar=tk.Scale(root,from_=0,to=10000,variable=value,resolution=1,bigincrement=100,showvalue=False,command=speed,orient='horizontal',bg=bg,fg=fg,troughcolor='#344458',activebackground=green,sliderrelief='flat',sliderlength=px(24),width=px(17),highlightthickness=0,bd=0)
bar.config(bg=green)
bar.pack(fill='x',pady=(px(10),0))
ends=row(2)
slow=label(ends,'Slower',9,muted);slow.pack(side='left')
fast=label(ends,'Faster  -  0.1 s',9,muted);fast.pack(side='right')
caption=label(root,'Click a color to edit',11,fg,True)
caption.pack(anchor='w',pady=(px(14),0))
swatches=row(7)
pages={}
def palette_controls(container, name, colors, edit_color, is_pad=False):
    key=(name,is_pad)
    for child in container.winfo_children():child.destroy()
    last_page=(len(colors)-1)//6
    current=pages[key]=min(pages.get(key,0),last_page)
    def refresh():
        if is_pad:render_pad()
        else:show(selected)
    def page(delta):
        pages[key]+=delta
        refresh()
    def remove(i):
        if len(colors)>1:
            colors.pop(i)
            save()
            refresh()
    def add():
        _,chosen=colorchooser.askcolor(color='#00FFFF',parent=root,title='Add mousepad color' if is_pad else 'Add keyboard color')
        if chosen:
            colors.append(int(chosen[1:],16))
            pages[key]=(len(colors)-1)//6
            save()
            refresh()
    top=tk.Frame(container,bg=bg)
    top.pack(fill='x',pady=(0,px(4)))
    label(top,f"{len(colors)} color"+('s' if len(colors)!=1 else ''),10,muted).pack(side='left')
    def compact(parent,text,cmd):
        b=button(parent,text,cmd)
        b.config(pady=px(2),padx=px(7),font=('Segoe UI',9,'bold'))
        return b
    compact(top,'+ Add color',add).pack(side='right')
    if last_page:
        prev=compact(top,'‹',lambda:page(-1))
        prev.pack(side='left',padx=(px(12),0))
        label(top,f'  {current+1} / {last_page+1}  ',9,fg).pack(side='left')
        nxt=compact(top,'›',lambda:page(1))
        nxt.pack(side='left')
        if not current:prev.config(state='disabled')
        if current==last_page:nxt.config(state='disabled')
    strip=tk.Frame(container,bg=bg)
    strip.pack(fill='x')
    for i in range(current*6,min(len(colors),current*6+6)):
        c=colors[i]
        cell=tk.Frame(strip,bg=bg)
        cell.pack(side='left',padx=(0,px(4)))
        b=button(cell,f'#{c:06X}',lambda i=i:edit_color(i))
        b.config(bg=f'#{c:06X}',fg=bg if ((c>>16)*299+((c>>8)&255)*587+(c&255)*114)>135000 else 'white',padx=px(4),pady=px(5),font=('Segoe UI',9,'bold'))
        b.pack(side='left')
        x=compact(cell,'×',lambda i=i:remove(i))
        x.config(padx=px(3),pady=px(5),fg='#ffabb3')
        if len(colors)==1:x.config(state='disabled')
        x.pack(side='left')
def edit(i):
    name=selected
    colors=profiles[name]['colors']
    _,color=colorchooser.askcolor(color=f'#{colors[i]:06x}',parent=root,title='Choose a color')
    if color and profiles[name]['colors'] is colors:
        colors[i]=int(color[1:],16)
        save()
        show(selected)
def reset():
    if selected in profiles:
        profiles[selected]=copy.deepcopy(prefs.defaults[selected])
        save()
        show(selected)
pad_phase=0
pad_box=tk.Frame(root,bg=bg)
pad_title=tk.Frame(pad_box,bg=bg)
pad_title.pack(fill='x')
label(pad_title,'Mousepad',12,fg,True).pack(side='left')
pad_rate=label(pad_title,'',10,green,True)
pad_rate.pack(side='right')
pad_modes=tk.Frame(pad_box,bg=bg)
pad_modes.pack(fill='x',pady=(px(7),px(6)))
pad_buttons={}
def pad_profile():
    return prefs.pad_settings(profiles['aurora'])
def pad_select(mode):
    pad_profile()['mode']=mode
    save()
    render_pad()
for key,text in [('shared','Sync palette'),('key','Follow key'),('cycle','Separate cycle'),('solid','Solid color')]:
    b=button(pad_modes,text,lambda mode=key:pad_select(mode))
    b.pack(side='left',padx=(0,px(6)))
    pad_buttons[key]=b
pad_value=tk.DoubleVar()
def pad_speed(*_):
    p=pad_profile()
    if selected!='aurora' or p['mode']!='cycle':return
    seconds=seconds_at(pad_value.get(),60)
    pad_rate.config(text=f'{seconds:.1f} seconds per cycle')
    if p['seconds']!=seconds:
        p['seconds']=seconds
        save()
pad_bar=tk.Scale(pad_box,from_=0,to=10000,variable=pad_value,resolution=1,bigincrement=100,showvalue=False,command=pad_speed,orient='horizontal',bg=green,troughcolor='#344458',activebackground=green,sliderrelief='flat',sliderlength=px(24),width=px(17),highlightthickness=0,bd=0)
def pad_shuffle():
    p=pad_profile()
    p['shuffle']=not p.get('shuffle',False)
    save()
    render_pad()
pad_shuffle_btn=button(pad_box,'Random next color',pad_shuffle)
pad_colors=tk.Frame(pad_box,bg=bg)
def edit_pad(i):
    p=pad_profile()
    old=p['solid'] if i is None else p['colors'][i]
    _,color=colorchooser.askcolor(color=f'#{old:06x}',parent=root,title='Mousepad color')
    if color and p is pad_profile():
        if i is None:p['solid']=int(color[1:],16)
        else:p['colors'][i]=int(color[1:],16)
        save()
        render_pad()
def render_pad():
    pad_box.pack_forget()
    pad_colors.pack_forget()
    pad_bar.pack_forget()
    pad_shuffle_btn.pack_forget()
    for w in pad_colors.winfo_children():w.destroy()
    for item in tiles.values():preview.itemconfigure(item,width=0)
    preview.config(cursor='')
    if selected!='aurora':return
    pad_box.pack(before=foot,fill='x',pady=(px(16),0))
    p=pad_profile()
    mode=p['mode']
    for k,b in pad_buttons.items():
        b.config(bg=green if mode==k else panel,fg=bg if mode==k else fg)
    if mode=='shared':
        pad_rate.config(text='Mirrors the H key' if profiles['aurora'].get('random_next',True) or profiles['aurora'].get('hold') else 'Uses keyboard colors and speed')
    if mode=='key':
        pad_rate.config(text='Click a key in the preview to follow it')
        preview.config(cursor='hand2')
        preview.itemconfigure(tiles[tuple(p['key'])],width=px(2),outline='white')
    if mode=='cycle':
        active=p.get('shuffle',False)
        pad_shuffle_btn.config(bg=green if active else panel,fg=bg if active else fg,text='Random next color   ON' if active else 'Random next color   OFF')
        pad_shuffle_btn.pack(anchor='w')
        pad_bar.pack(fill='x',pady=px(6))
        pad_value.set(slider_position(p['seconds'],60))
        pad_speed()
    if mode=='solid':pad_rate.config(text='Click the color to change it')
    if mode in ('cycle','solid'):
        pad_colors.pack(fill='x',pady=(px(5),0))
        if mode=='cycle':
            palette_controls(pad_colors,'aurora',p['colors'],edit_pad,True)
            return
        for i,c in enumerate([p['solid']]):
            col=f'#{c:06X}'
            b=button(pad_colors,col,lambda j=i if mode=='cycle' else None:edit_pad(j))
            b.config(bg=col,fg=bg if ((c>>16)*299+((c>>8)&255)*587+(c&255)*114)>135000 else 'white',padx=px(6))
            b.pack(side='left',padx=(0,px(6)))
def follow(event):
    if selected=='aurora' and pad_profile()['mode']=='key':
        for key,item in tiles.items():
            x,y,x2,y2=preview.coords(item)
            if x<=event.x<=x2 and y<=event.y<=y2:
                pad_profile()['key']=list(key)
                save()
                render_pad()
                return
preview.bind('<Button-1>',follow)

foot=row(14)
handoff=button(foot,'Use Synapse / Chroma',lambda:choose('off'))
handoff.pack(side='left')
restore=button(foot,'Reset this profile',reset)
restore.pack(side='right')
label(root,'Changes apply live and save automatically.   Ctrl + Menu cycles profiles.',9,muted).pack(anchor='w',pady=(px(12),0))
def show(name):
    global selected,phase
    if name!=selected:phase=0
    selected=name
    render_pad()
    for b in motion.winfo_children():b.pack_forget()
    order_row.pack_forget()
    order_options.pack_forget()
    if name=='aurora':
        order_row.pack(before=section,fill='x',pady=(px(9),0))
        show_order(profiles[name])
    graph.pack_forget()
    info.pack_forget()
    active_buttons=[]
    p=profiles.get(name,{})
    if name=='aurora':
        random_mode=p.get('independent',True)
        hold=p.get('hold',False)
        active_buttons=[(random_button,random_mode and not hold),(legacy_button,not random_mode and not hold),(hold_button,hold)]
    if name=='music':
        graph.pack(before=motion,fill='x',pady=(px(8),0))
        active_buttons=[(b,p['release']==t) for b,t in responses]
        info.config(text='Listening to system playback...')
    if name=='aurora' and p.get('constant'):
        active_buttons=[(per_key,p.get('per_key',True))]
        info.config(text='Per key assigns a separate color to each key. Turn it off for one shared color.')
        info.pack(before=section,anchor='w',pady=(px(7),0))
    elif name=='aurora' and p.get('hold'):
        active_buttons.extend([(per_key,p.get('per_key',True)),(fades,p.get('fade',False))])
        info.config(text='Per key picks a color for each key. Turn it off for one color across the keyboard.')
        info.pack(before=section,anchor='w',pady=(px(7),0))
    if name=='drop':
        active_buttons=[(echo,p['echo'])]
        info.config(text='Press a key to create a ripple. The lights fade to black between drops.')
    if name in prefs.extras:info.pack(before=section,anchor='w',pady=(px(8),0))
    for b,active in active_buttons:
        b.config(bg=green if active else panel,fg=bg if active else fg)
        b.pack(side='left',padx=(0,px(6)))
    slow.config(text='Lower' if name=='music' else 'Slower')
    fast.config(text='Higher' if name=='music' else 'Faster  -  0.1 s')
    for key,b in buttons.items():
        b.config(bg=green if key==name else panel,fg=bg if key==name else fg)
    for w in swatches.winfo_children():w.destroy()
    enabled=name not in ('off','ice')
    bar.config(state='normal' if enabled else 'disabled',bg=green if enabled else panel)
    restore.config(state='disabled' if name=='off' else 'normal')
    title.config(text='Keyboard speed' if name=='aurora' else 'Speed' if enabled else 'Solid color' if name=='ice' else 'Synapse has control')
    if name=='music':title.config(text='Sensitivity')
    if name=='drop':title.config(text='Ripple speed')
    if name=='aurora' and p.get('hold'):title.config(text='Change speed')
    if name=='aurora' and p.get('constant'):title.config(text='Reshuffle fade speed')
    rate.config(text='')
    caption.config(text='Click a color to edit' if name!='off' else 'Choose a profile above to resume')
    if name=='off':return
    p=profiles[name]
    if enabled:
        value.set(round((p['gain']+18)*10000/48) if name=='music' else slider_position(p['seconds'],30))
        speed()
    if enabled:
        palette_controls(swatches,name,p['colors'],edit)
        return
    for i,c in enumerate(p['colors']):
        col=f'#{c:06X}'
        b=button(swatches,col,lambda i=i:edit(i))
        b.config(bg=col,fg=bg if ((c>>16)*299+((c>>8)&255)*587+(c&255)*114)>135000 else 'white',padx=px(6))
        b.pack(side='left',padx=(0,px(6)))
def choose(name):
    prefs.save(prefs.state,name)
    show(name)
for index,(key,name,_) in zip(prefs.numbers,(*SHORTCUTS,('drop','Water drop',''),('music','Music spectrum',''))):
    b=button(tabs if index<=4 else extra_tabs,f'{index}  {name}',lambda k=key:choose(k))
    b.config(padx=px(6))
    b.pack(side='left',expand=True,fill='x',padx=(0,px(5)))
    buttons[key]=b
def tick():
    global phase,last,pad_phase
    try:
        active=prefs.state.read_text().strip()
        if active!=selected and active in (*profiles,'off'): show(active)
    except OSError:pass
    now=time.monotonic()
    p=profiles.get(selected)
    if p: phase+=(now-last)/p['seconds']
    pad_phase=(pad_phase+(now-last)/pad_profile()["seconds"])%1
    last=now
    def css(v):
        return f'#{v&255:02x}{(v>>8)&255:02x}{(v>>16)&255:02x}'
    try:
        name,keys,mouse,levels,peak,device,stamp=json.loads(memory[:].split(bytes(1),1)[0])
        if name!=selected or now-stamp>1.5:raise ValueError()
        for (r,c),item in tiles.items():
            preview.itemconfigure(item,fill=css(keys[r][c]))
        preview.itemconfigure(pad,outline=css(mouse))
        if selected=='music':
            info.config(text=f'{device}    |    30 Hz - 20 kHz    |    '+(f'Peak {peak:,.1f} Hz' if peak else 'No signal'))
            for i,h in enumerate(levels):
                x=px(12+i*5.1)
                graph.coords(bars[i],x,px(103-h*94),x+px(4),px(103))
                graph.itemconfig(bars[i],fill='#%02x%02x%02x'%gradient(p['colors'],h))
    except (ValueError,TypeError,IndexError):
        for item in tiles.values():preview.itemconfigure(item,fill='#415066')
        preview.itemconfigure(pad,outline='#415066')
        if selected=='music':
            for item in bars:graph.coords(item,0,0,0,0)
    root.after(25 if selected in ('music','drop') else 45,tick)
show(prefs.state.read_text().strip())
tick()
if __name__=='__main__':
    subprocess.Popen([sys.executable,str(prefs.folder/'lighting.py')],cwd=prefs.folder,creationflags=subprocess.CREATE_NO_WINDOW)
    root.update_idletasks()
    root.geometry(f'+{(root.winfo_screenwidth()-root.winfo_width())//2}+{(root.winfo_screenheight()-root.winfo_height())//2}')
    root.mainloop()
