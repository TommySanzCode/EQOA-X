# SPDX-License-Identifier: AGPL-3.0-or-later
"""EQOA-X community server for Windows."""
from __future__ import annotations
import argparse
import ctypes
import os
from pathlib import Path
import queue
import re
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

import gm
from profiles import Profiles, load_settings, configure, bank_mode_locked, atomic, DB_FILE, terrain_summary
from runtime import World

from game_rules import OPTIONS, RULE_GROUPS, QOL_LOCKED

BG, BAR, STRIP, LINE = '#ffffff', '#192520', '#f3f5f4', '#cdd5d0'
INK, MUTED, ACCENT, LIGHT = '#192520','#52605a','#186047','#b3de76'
FACE, SEMI = 'Segoe UI','Segoe UI Semibold'
FROZEN = getattr(sys,'frozen',False)
PAYLOAD = (Path(sys._MEIPASS)/'payload' if FROZEN else
           Path(__file__).resolve().parents[1]/'dist/work-0.15.1/payload')
HOME = Path(os.environ.get('LOCALAPPDATA',Path.home()))/'EQOA-X'/'Server'
VERSION = '0.15.1'


def label(frame, text, sz=10, fg=INK, weight='normal', **kw):
    return tk.Label(frame,text=text,bg=frame['bg'],fg=fg,font=(SEMI if weight=='bold' else FACE,sz),
                    bd=0,padx=0,pady=0,anchor='w',**kw)


def block(p,bg=BG,**kw):
    return tk.Frame(p,bg=bg,**kw)


def rule(p,**kw):
    block(p,LINE,height=1).pack(fill='x',**kw)


def action(p, text, fn, kind='normal', **kw):
    if kind=='normal':
        return ttk.Button(p,text=text,command=fn,style='Host.TButton',width=-1,**kw)
    primary=kind=='primary'
    return tk.Button(p,text=text,command=fn,fg=BG if primary else ACCENT,
        bg=ACCENT if primary else p['bg'],activebackground='#104b37' if primary else '#e3eee8',
        activeforeground=BG if primary else INK,font=(SEMI if primary else FACE,10),
        cursor='hand2',disabledforeground='#89958e',borderwidth=0,highlightthickness=0,
        relief='flat',padx=15 if primary else 5,pady=6 if primary else 3,**kw)


def address_order(value):
    # Prefer home LANs to loopback, VPNs and common virtual adapter gateways.
    # Keep every address available. Nothing about the bind interface changes.
    parts=value.split('.')
    lan=(value.startswith(('192.168.','10.')) or
         (len(parts)==4 and parts[0]=='172' and parts[1].isdigit() and 16<=int(parts[1])<=31))
    return (not lan, parts[-1]=='1', not value.startswith('192.168.'), value)


class Manager:
    def __init__(self, root, store, auto=True):
        self.root, self.store=root,store
        self.tasks=queue.SimpleQueue()
        self.lines=queue.SimpleQueue()
        self.world=None
        self.console=None
        self.waiting=False
        self.closing=False
        self.thread=None
        self.status='Stopped'
        self.controls=[]
        self.views={}
        self.nav={}
        self.vars={}
        self.inputs={}
        self.groups={}
        self.categories={}
        self.dirty=False
        self.loaded=False
        self.active='Overview'
        self.group='Server & network'
        self.profile=tk.StringVar()
        self.info=tk.StringVar(value='Choose a server profile.')
        self.seed_status=tk.StringVar()
        self.endpoint=tk.StringVar()
        self.endpoints=()
        self.pending=tk.StringVar()
        self.bank_hint=None
        self.scale=max(1,root.winfo_fpixels('1i')/96)
        px=self.px
        root.title(f'EQOA-X Server Manager  {VERSION}')
        root.configure(bg=BG)
        icon=store.payload/'eqoax.ico' if FROZEN else Path(__file__).resolve().parents[1]/'branding/eqoax.ico'
        if icon.exists() and os.name=='nt':
            root.iconbitmap(default=str(icon))
        maxw,maxh=root.winfo_screenwidth()-40,root.winfo_screenheight()-90
        root.geometry(f'{min(px(952),maxw)}x{min(px(705),maxh)}')
        root.minsize(min(px(800),maxw),min(px(556),maxh))
        root.option_add('*Font', (FACE,10))
        style=ttk.Style(root)
        style.theme_use('vista' if 'vista' in style.theme_names() else 'clam')
        style.configure('Host.TButton',font=(FACE,10),padding=(px(11),px(4)))
        style.configure('Host.TEntry',font=(FACE,10),padding=px(4))
        style.configure('Host.TCombobox',padding=px(4))
        style.configure('Host.TCheckbutton',background=BG,font=(FACE,10),foreground=INK)
        style.map('Host.TCheckbutton',background=[('active',BG)],foreground=[('disabled','#78837c')])
        head=block(root,BAR,height=px(56))
        head.pack(fill='x')
        head.pack_propagate(False)
        logo=block(head,BAR)
        logo.pack(side='left',padx=px(22))
        for name,color in [('EQOA-',BG),('X',LIGHT)]:
            tk.Label(logo,text=name,bg=BAR,fg=color,bd=0,padx=0,pady=0,
                     font=(FACE,16,'bold')).pack(side='left')
        block(head,'#52635b',width=1,height=px(24)).pack(side='left')
        label(head,'Server Manager',13,BG).pack(side='left',padx=px(19))
        label(head,VERSION,10,'#c3cfc7').pack(side='right',padx=px(22))

        foot=block(root,STRIP)
        foot.pack(side='bottom',fill='x')
        rule(foot)
        for title,folder in [('Open data folder',store.home),('Guides & notices',store.payload/'notices')]:
            if folder.is_dir():
                action(foot,title,lambda d=folder:os.startfile(d),'link').pack(side='right',padx=(0,px(13)),pady=4)
        label(foot,'',9,MUTED,textvariable=self.info,width=1).pack(side='left',padx=px(22),fill='x',expand=True)
        bar=block(root,STRIP)
        bar.pack(fill='x')
        row=block(bar,STRIP)
        row.pack(fill='x',padx=px(22),pady=px(13))
        label(row,'Profile').pack(side='left',padx=(0,px(9)))
        self.combo=ttk.Combobox(row,textvariable=self.profile,style='Host.TCombobox',width=19,state='readonly')
        self.combo.pack(side='left')
        self.combo.bind('<<ComboboxSelected>>',self.switch)
        self.button(row,'Game master tools',self.gm_window,'live').pack(side='right')
        self.badge=label(row,'',10,MUTED,'bold')
        self.badge.pack(side='right',padx=px(17))
        block(row,LINE,width=1,height=px(23)).pack(side='left',padx=px(16))
        self.start_button=self.button(row,'Start server',self.start,'off','primary')
        self.start_button.pack(side='left')
        self.button(row,'Stop & save',self.stop,'live').pack(side='left',padx=(px(7),0))
        rule(bar)
        tabs=block(root)
        tabs.pack(fill='x',padx=px(12))
        rule(root)
        self.body=block(root)
        self.body.pack(fill='both',expand=True)
        for key in ('Overview','Settings','Profiles & backups','Live log'):
            self.views[key]=block(self.body)
            wrap=block(tabs)
            wrap.pack(side='left',padx=px(4))
            btn=action(wrap,key,lambda k=key:self.show(k),'link')
            btn.configure(font=(SEMI,10),padx=px(10),pady=px(9))
            btn.pack()
            line=block(wrap,height=px(3))
            line.pack(fill='x')
            self.nav[key]=(btn,line)
        self.overview()
        self.settings()
        self.profiles()
        self.make_log()
        self.show('Overview')
        if not store.names():
            store.create('Frontiers')
        last=store.home/'last.txt'
        self.refresh(last.read_text(encoding='utf8') if last.is_file() else None)
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.bind('<Control-s>',lambda e:self.save() if self.dirty and not self.waiting else None)
        root.bind('<Control-Tab>',lambda e:self.next_view())
        self.log('Loaded profile '+self.p.name+'.')
        root.after(90,self.tick)
        if auto and not self.store.ready():
            root.after(100, self.download)

    def px(self,n):
        return round(self.scale*n)

    def button(self,p,text,fn,when='idle',kind='normal'):
        b=action(p,text,fn,kind)
        self.controls.append((b,when))
        return b

    def next_view(self):
        keys=list(self.views)
        self.show(keys[(keys.index(self.active)+1)%len(keys)])
        return 'break'

    def show(self,key):
        if key=='Live log':
            self.logtext.see('end')
        for k,f in self.views.items():
            f.pack_forget()
            btn,line=self.nav[k]
            btn.configure(fg=ACCENT if k==key else MUTED)
            line.configure(bg=ACCENT if k==key else BG)
        self.active=key
        self.views[key].pack(fill='both',expand=True)

    def overview(self):
        px=self.px
        p=block(self.views['Overview'])
        p.pack(fill='both',expand=True,padx=px(22),pady=(px(18),px(16)))
        row=block(p)
        row.pack(fill='x')
        row.columnconfigure(0,weight=2,uniform='connection')
        row.columnconfigure(2,weight=3,uniform='connection')
        left=block(row)
        left.grid(row=0,column=0,sticky='nsew',padx=(0,px(21)))
        block(row,LINE,width=1).grid(row=0,column=1,sticky='ns')
        right=block(row)
        right.grid(row=0,column=2,sticky='nsew',padx=(px(22),0))
        self.name=label(left,'',15,INK,'bold',width=1)
        self.name.pack(fill='x')
        for caption,field in [('Players','players'),('World data','mode'),('LAN discovery','discovery')]:
            r=block(left)
            r.pack(fill='x',pady=(px(8),0))
            label(r,caption,10,MUTED).pack(side='left')
            out=label(r,'')
            setattr(self,field,out)
            out.pack(side='right')
        row=block(left)
        row.pack(fill='x',pady=(px(16),0))
        self.button(row,'Back up now',self.backup).pack(side='left')
        action(row,'Edit settings',lambda:self.show('Settings'),'link').pack(side='left',padx=px(8))
        label(right,'Xbox connection',12,INK,'bold').pack(anchor='w',pady=(2,px(8)))
        row=block(right)
        row.pack(fill='x')
        self.button(row,'Copy details',self.copy,'live').pack(side='right',padx=(px(9),0))
        self.connection=ttk.Combobox(row,textvariable=self.endpoint,state='disabled',width=1,style='Host.TCombobox')
        self.connection.pack(side='left',fill='x',expand=True)
        self.finger_label=label(right,'Server fingerprint',9,MUTED)
        self.finger_label.pack(anchor='w',pady=(px(9),2))
        self.finger=tk.Label(right,text='',font=('Consolas',11),bg=BG,fg=INK,justify='left',padx=0,bd=0)
        self.finger.pack(anchor='w')
        rule(p,pady=(px(17),px(9)))
        recent=block(p)
        recent.pack(fill='x',pady=(0,px(6)))
        label(recent,'Server activity',11,INK,'bold').pack(side='left')
        action(recent,'View full log',lambda:self.show('Live log'),'link').pack(side='right')
        self.tail=self.logview(p,4)

    def settings(self):
        px=self.px
        p=self.views['Settings']
        buttons=block(p)
        buttons.pack(side='bottom',fill='x')
        rule(buttons)
        row=block(buttons)
        row.pack(fill='x',padx=px(22),pady=px(12))
        self.apply_btn=self.button(row,'Save settings',self.save,'idle','primary')
        self.apply_btn.pack(side='right')
        self.undo_btn=self.button(row,'Revert edits',self.load,'idle')
        self.undo_btn.pack(side='right',padx=px(8))
        label(row,'',9,MUTED,textvariable=self.pending).pack(side='left')
        cats=block(p,STRIP)
        cats.pack(side='left',fill='y')
        block(p,LINE,width=1).pack(side='left',fill='y')
        area=block(p)
        area.pack(fill='both',expand=True)
        for i,(title,rules) in enumerate((('Server & network',()),*RULE_GROUPS)):
            tab=action(cats,title,lambda k=title:self.section(k),'link',anchor='w')
            tab.configure(padx=px(17),pady=px(9),width=18)
            tab.pack(fill='x',pady=(px(10) if not i else 0,0))
            self.categories[title]=tab
            page=block(area)
            self.groups[title]=page
            form=self.scroll_area(page,'Settings',title)
            label(form,title,14,INK,'bold').pack(anchor='w',pady=(0,px(10)))
            if not i:
                self.network(form)
            else:
                for key,caption,help_text in rules:
                    self.setting(form,key,caption,help_text,OPTIONS[key])
                    if key=='open_races':
                        action(self.inputs[key].master,'View included races…',self.race_list,'link').grid(
                            row=0,column=1,sticky='e',padx=(8,0))
                rule(form,pady=(0,px(9)))
        self.section(self.group)
        for v in self.vars.values():
            v.trace_add('write',self.change)

    def section(self,key):
        self.group=key
        for k,page in self.groups.items():
            page.pack_forget()
            self.categories[k].configure(fg=ACCENT if k==key else MUTED,
                bg='#dcebe3' if k==key else STRIP,font=(SEMI if k==key else FACE,10))
        self.groups[key].pack(fill='both',expand=True)

    def scroll_area(self,p,tab,section=None):
        px=self.px
        canvas=tk.Canvas(p,bg=BG,bd=0,highlightthickness=0,width=1,height=1,yscrollincrement=px(10))
        scroll=ttk.Scrollbar(p,orient='vertical',command=canvas.yview)
        scroll.pack(side='right',fill='y')
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side='left',fill='both',expand=True)
        wrapper=block(canvas)
        window=canvas.create_window((0,0),window=wrapper,anchor='nw')
        grid=block(wrapper)
        grid.pack(fill='x',padx=px(22),pady=(px(16),px(13)))
        def resize(e):
            canvas.configure(scrollregion=(0,0,canvas.winfo_width(),max(wrapper.winfo_height(),canvas.winfo_height())))
        wrapper.bind('<Configure>',resize)
        def setwidth(e):
            canvas.itemconfig(window,width=e.width)
            resize(e)
        canvas.bind('<Configure>',setwidth)
        def wheel(e):
            if self.active==tab and (section is None or self.group==section) and e.widget.winfo_toplevel()==self.root:
                canvas.yview_scroll(-int(e.delta/120)*4,'units')
        def reveal(e):
            if not canvas.winfo_ismapped() or not str(e.widget).startswith(str(grid)+'.'):
                return
            y=e.widget.winfo_rooty()-canvas.winfo_rooty()
            over=y+e.widget.winfo_height()+px(35)-canvas.winfo_height()
            if y<0 or over>0:
                canvas.yview_scroll((y-px(10) if y<0 else over+px(10))//px(10),'units')
        self.root.bind('<MouseWheel>',wheel,add='+')
        self.root.bind('<FocusIn>',reveal,add='+')
        return grid

    def check(self,p,key,cap):
        v=self.vars[key]=tk.BooleanVar()
        btn=ttk.Checkbutton(p,text=cap,variable=v,style='Host.TCheckbutton')
        self.inputs[key]=btn
        return btn

    def network(self,p):
        px=self.px
        form=block(p)
        form.pack(fill='x')
        form.columnconfigure(1,weight=1)
        for i,(key,cap,w) in enumerate([
                ('name','Server name',0),('welcome','Welcome message',0),('players','Player limit  (1–256)',9),
                ('bind','Bind IPv4 address',20),('port','Xbox TCP port',9),('share_address','Invite address  (optional)',0)]):
            label(form,cap).grid(row=i,column=0,sticky='w',padx=(0,px(26)),pady=px(5))
            v=self.vars[key]=tk.StringVar()
            box=self.inputs[key]=ttk.Entry(form,textvariable=v,width=w or 15,style='Host.TEntry')
            box.grid(row=i,column=1,sticky='w' if w else 'ew',pady=px(5))
        rule(p,pady=px(12))
        self.check(p,'lan_discovery','Show this server on the local network').pack(anchor='w')
        self.check(p,'allow_auto_register','Allow new accounts at sign-in').pack(anchor='w',pady=(px(8),0))

    def setting(self,form,key,caption,note,opt):
        px=self.px
        rule(form)
        row=block(form)
        row.pack(fill='x',pady=px(8))
        row.columnconfigure(0,weight=1)
        if isinstance(opt,bool):
            self.check(row,key,caption).grid(row=0,column=0,sticky='w')
        else:
            v=self.vars[key]=tk.StringVar()
            label(row,caption).grid(row=0,column=0,sticky='w')
            if isinstance(opt[0],str):
                editor=ttk.Combobox(row,values=opt,textvariable=v,width=13,state='readonly',style='Host.TCombobox')
                editor.bind('<MouseWheel>',lambda event:'break')
            else:
                editor=ttk.Entry(row,textvariable=v,width=12,justify='right',style='Host.TEntry')
            self.inputs[key]=editor
            editor.grid(row=0,column=1,sticky='e',padx=(px(9),0))
        if note:
            hint=label(row,note,9,MUTED,justify='left',wraplength=px(485))
            hint.grid(row=1,column=0,columnspan=2,sticky='ew',padx=(px(20) if isinstance(opt,bool) else 0,0),pady=(1,0))
            hint.bind('<Configure>',lambda e,w=hint:w.configure(wraplength=max(100,e.width-3)))
            if key=='account_bank':
                self.bank_hint=hint
                self.bank_note=note

    def race_list(self):
        messagebox.showinfo('Community races',
            'The standard database offers 23 additional races at character creation.\n\n'
            'Aviak, Bixie, Brownie, Dryad, Fairy, Froglok, Fungusman, Gargoyle, Gnoll, Goblin, Hill Giant, '
            'Jal’Raeth, Kappa, Kerran, Kobold, Lizardman, Merfolk, Minotaur, Orc, Ratman, Satyr, Skeleton and Wisp.'
            '\n\nCustom worlds may have different choices. Class restrictions still apply unless you open all 15 classes.',
            parent=self.root)

    def profiles(self):
        px=self.px
        p=self.scroll_area(self.views['Profiles & backups'],'Profiles & backups')
        for title,desc,actions in [
          ('Server profiles','Switch profiles when stopped. A duplicate gets a new identity and accepts connections only from this PC.',
           [('Create…',lambda:self.create('new'),'off'),('Duplicate…',lambda:self.create('copy'),'off'),
            ('Import host folder…',lambda:self.create('import'),'off'),('Open profile folder',lambda:os.startfile(self.p),'idle')]),
          ('Private backups','Restore to a new profile. Backups include player data and the server key. Keep them private.',
           [('Back up now',self.backup,'idle'),('Restore ZIP…',lambda:self.create('restore'),'off'),
            ('From GM snapshot…',lambda:self.create('snapshot'),'off'),('Open backups',self.open_backups,'idle')]),
          ('World data','Without terrain, moving NPCs can float or sink on hills. Stop the server to import your North American Frontiers ISO. This adds terrain, weather and combat data for six original worlds and builds twelve community worlds.',
           [('Import ISO…',self.import_iso,'off')]),
          ('Starter database','',[('Download',self.download,'off'),('Select local file…',self.manual,'off')])]:
            label(p,title,12,INK,'bold').pack(anchor='w')
            label(p,desc,10,MUTED,justify='left',wraplength=px(716),**(
                {'textvariable':self.seed_status} if not desc else {})).pack(anchor='w',pady=(px(2),px(8)))
            row=block(p)
            row.pack(fill='x')
            for cap,fn,when in actions:
                self.button(row,cap,fn,when).pack(side='left',padx=(0,px(7)))
            rule(p,pady=px(13))

    def logview(self,p,height):
        box=block(p,LINE)
        box.pack(fill='both',expand=True)
        t=tk.Text(box,bg='#fafbfa',fg='#24342c',font=('Consolas',10),bd=0,highlightthickness=0,
                  wrap='word',height=height,width=1,padx=11,pady=8,state='disabled',spacing1=2)
        sb=ttk.Scrollbar(box,command=t.yview)
        sb.pack(side='right',fill='y',pady=1,padx=(0,1))
        t.configure(yscrollcommand=sb.set)
        t.pack(fill='both',expand=True,padx=1,pady=1)
        return t

    def make_log(self):
        p=block(self.views['Live log'])
        p.pack(fill='both',expand=True,padx=self.px(22),pady=self.px(16))
        label(p,'Last 2,000 lines from this session',10,MUTED).pack(anchor='w',pady=(0,9))
        self.logtext=self.logview(p,10)

    def change(self,*args):
        if self.loaded:
            self.dirty=any(str(v.get())!=str(self.current[k]) for k,v in self.vars.items())
            self.rule_states()

    def rule_states(self):
        restricted=self.vars['vanilla_ui'].get()
        online=bool(self.world and self.world.alive())
        if self.bank_hint is not None:
            self.bank_hint.configure(text=(
                'This world already has characters or bank data. A different bank type needs a migration.'
                if self.bank_locked else 'Stop the server before changing the bank type.' if online else self.bank_note))
        for key in QOL_LOCKED | {'account_bank','account_bank_slots','custom_classes'}:
            if key not in self.inputs:
                continue
            lock=(restricted and key in QOL_LOCKED or key=='account_bank' and (self.bank_locked or online)
                  or key=='custom_classes' and not self.vars['open_races'].get()
                  or key=='quest_marks_below' and not self.vars['map_quest_markers'].get()
                  or key=='account_bank_slots' and not self.vars['account_bank'].get())
            control=self.inputs[key]
            control.configure(state='disabled' if lock else 'readonly' if isinstance(control,ttk.Combobox) else 'normal')
        for b in (self.apply_btn,self.undo_btn):
            b.configure(state='normal' if self.dirty and not self.waiting else 'disabled')
        self.apply_btn.configure(bg=ACCENT if self.dirty and not self.waiting else '#e3e8e5')
        self.pending.set('Unsaved changes. Save to apply on next start.' if self.dirty else
                         'Saved changes take effect on the next server start.')
        self.nav['Settings'][0].configure(text='Settings *' if self.dirty else 'Settings')

    def log(self,s):
        if 'Entity LoadNPCs:' in s or 'Entity LoadSpawns:' in s:
            return
        self.lines.put(str(s).strip()[:800])

    def update(self):
        online=bool(self.world and self.world.alive())
        self.combo.configure(state='disabled' if self.waiting or online else 'readonly')
        for btn,mode in self.controls:
            ok=not self.waiting and (mode=='idle' or (mode=='live' and online) or (mode=='off' and not online))
            btn.configure(state='normal' if ok else 'disabled')
        self.start_button.configure(bg=ACCENT if not (online or self.waiting) else '#e3e8e5')
        self.badge.configure(text='●  '+self.status,fg='#885208' if self.waiting else ACCENT if online else MUTED)
        running=online and self.world.ready.is_set()
        c=self.world.settings if running else self.current
        self.name.configure(text=c['name'])
        self.players.configure(text=f'{self.world.online if online else 0} of {c["players"]} online')
        self.mode.configure(text=self.data_mode,fg='#885208' if self.terrain_note else INK)
        self.discovery.configure(text='Enabled' if c['lan_discovery'] else 'Off')
        if running:
            ips=self.world.addresses if c['bind']=='0.0.0.0' else [c['bind']]
            addresses=tuple(f"{ip}:{c['port']}" for ip in sorted(dict.fromkeys(ips),key=address_order))
            if addresses!=self.endpoints:
                self.connection.configure(values=addresses)
                if self.endpoint.get() not in addresses:
                    self.endpoint.set(addresses[0] if addresses else '')
                self.endpoints=addresses
            if not addresses:
                self.endpoint.set('No network address detected')
            self.connection.configure(state='readonly' if addresses else 'disabled')
            self.finger.configure(text='\n'.join(self.world.fingerprint))
            self.finger_label.configure(text='Server fingerprint   ·   Match both lines on the Xbox')
        else:
            self.endpoints=()
            self.connection.configure(state='disabled',values=())
            self.endpoint.set(f"TCP port {c['port']}")
            self.finger_label.configure(text='Start the server to see its addresses and fingerprint.')
            self.finger.configure(text='')
        self.rule_states()

    def tick(self):
        for _ in range(20):
            try:
                fn=self.tasks.get_nowait()
            except queue.Empty:
                break
            fn()
            if not self.root.winfo_exists():
                return
        entries=[]
        for _ in range(1000):
            try:
                entries.append(self.lines.get_nowait())
            except queue.Empty:
                break
        if entries:
            for view,n in [(self.tail,18),(self.logtext,2000)]:
                batch=(entries if view==self.logtext else [line for line in entries if not re.search(r'(?:^| )(?:(?:Combat|Regen):|Entity Load)',line)])
                if not batch:
                    continue
                follow=view.yview()[1]>=.995
                view.configure(state='normal')
                view.insert('end','\n'.join(batch[-n:])+'\n')
                extra=int(view.index('end-1c').split('.')[0])-n-1
                if extra>0:
                    view.delete('1.0',f'{extra+1}.0')
                if follow or view==self.tail:
                    view.see('end')
                view.configure(state='disabled')
            self.update()
        if self.world and self.world.ended.is_set() and not self.waiting:
            if self.console and self.console.winfo_exists():
                self.console.destroy()
                self.console=None
            self.world=None
            self.bank_locked=bank_mode_locked(self.p)
            self.status='Stopped'
            self.info.set('Server ended. Check Live log.')
            self.update()
        self.root.after(110,self.tick)

    def task(self,msg,fn,done=None,fail=None):
        if self.waiting:
            return
        self.waiting=True
        self.info.set(msg)
        self.log(msg)
        self.update()
        def finish(value=None,error=None):
            self.waiting=False
            self.update()
            if error:
                self.closing=False
                self.info.set('Action failed. Check Live log.')
                self.log(error)
                if fail:
                    fail(str(error))
                else:
                    messagebox.showerror('EQOA-X',str(error),parent=self.root)
            else:
                self.info.set('Ready')
                if done:
                    done(value)
                self.update()
        def work():
            try:
                value=fn()
            except Exception as exc:
                self.tasks.put(lambda err=exc:finish(error=err))
            else:
                self.tasks.put(lambda:finish(value))
        self.thread=threading.Thread(target=work,daemon=False)
        self.thread.start()

    def refresh(self,name=None):
        names=self.store.names()
        self.combo.configure(values=names)
        self.profile.set(name if name in names else names[0])
        self.p=self.store.get(self.profile.get())
        self.seed_status.set('Verified database available for new profiles.' if self.store.ready() else
            'New profiles need the community database. Download it once or select a verified file.')
        self.load()

    def load(self):
        self.data_mode,self.terrain_note=terrain_summary(self.p)
        self.current=load_settings(self.p)
        self.bank_locked=bank_mode_locked(self.p)
        self.loaded=False
        for key,var in self.vars.items():
            var.set(self.current[key])
        self.loaded=True
        self.dirty=False
        self.info.set(self.terrain_note or 'Ready')
        self.update()

    def allow_change(self):
        if not self.dirty:
            return True
        decision=messagebox.askyesnocancel('Unsaved changes','Save your edits before continuing?',parent=self.root)
        if decision is None:
            return False
        if decision:
            return self.save()
        self.load()
        return True

    def switch(self,event):
        if not self.allow_change():
            self.profile.set(self.p.name)
            return
        self.refresh(self.profile.get())
        atomic(self.store.home/'last.txt',self.p.name.encode())

    def save(self):
        try:
            settings={k:v.get() for k,v in self.vars.items()}
            configure(self.p,settings,self.store.isolated)
            self.load()
            self.info.set('Settings saved. Changes apply on the next start.')
            return True
        except Exception as exc:
            messagebox.showerror('Check settings',str(exc),parent=self.root)
            return False

    def download(self,source=None):
        def done(value):
            self.seed_status.set('Verified database available for new profiles.')
            self.info.set('Starter database ready for offline use.')
            self.log(self.info.get())
        def failed(error):
            self.info.set('Starter unavailable. Select a file or retry in Profiles & backups.')
            self.seed_status.set(f'Download failed. Retry or select {DB_FILE}. Existing worlds are unaffected.')
            self.show('Profiles & backups')
        self.task('Verifying the starter file…' if source else 'Getting the community starter database…',
                  lambda:self.store.fetch(source),done,failed)

    def manual(self):
        file=filedialog.askopenfilename(title='Select '+DB_FILE+' or the matching .db file')
        if file:
            self.download(file)

    def create(self,mode):
        if not self.allow_change():
            return
        src=snapshot=None
        if mode=='copy':
            src=self.p
        elif mode=='snapshot':
            src=self.p
            snapshot=filedialog.askopenfilename(title='Choose a snapshot to restore as a private test copy',
                initialdir=self.p/'backups',filetypes=[('GM snapshot','*.db')])
            if not snapshot:
                return
        elif mode=='restore':
            src=filedialog.askopenfilename(title='Select a private backup',filetypes=[('Backup ZIP','*.zip')])
        elif mode=='import':
            src=filedialog.askdirectory(title='Choose a stopped host containing a save folder')
        if mode!='new' and not src:
            return
        name=simpledialog.askstring('New server profile','Name for this profile',parent=self.root)
        if not name:
            return
        def done(p):
            self.refresh(p.name)
            atomic(self.store.home/'last.txt',p.name.encode())
            self.info.set(f'{p.name} is ready. Review settings before starting.')
            self.show('Overview')
        self.task('Checking new profile…',lambda:self.store.create(name.strip(),src,mode in ('copy','snapshot'),snapshot),done)

    def open_backups(self):
        folder=self.store.home/'backups'
        folder.mkdir(exist_ok=True)
        os.startfile(folder)

    def backup(self):
        def done(path):
            self.log(f'Backup verified: {path}')
            self.info.set('Backup verified. Find it in Profiles & backups.')
        self.task('Creating private backup…',self.world.backup if self.world else lambda:self.store.backup(self.p),done)

    def import_iso(self):
        image=filedialog.askopenfilename(title='North American Frontiers PS2 disc image',filetypes=[('ISO image','*.iso')])
        if image:
            def finish(_):
                self.data_mode,self.terrain_note=terrain_summary(self.p)
                self.info.set(self.terrain_note or 'Disc import complete.')
            self.task('Importing local world data. This may take several minutes…',
                      lambda:self.store.import_disc(self.p,image,self.log),finish)

    def copy(self):
        if not self.world or self.endpoint.get() not in self.endpoints:
            self.info.set('No server address available yet.')
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.world.settings['name']+'\n'+self.endpoint.get()+'\n'+self.finger.cget('text'))
        self.info.set('Copied the selected address and server fingerprint.')

    def gm_window(self):
        if self.console and self.console.winfo_exists():
            self.console.lift()
            return
        self.console=gm.open_console(self.root,self.world.endpoint,self.world.token,self.log)

    def start(self):
        if self.waiting or self.world or not self.allow_change():
            return
        self.data_mode,self.terrain_note=terrain_summary(self.p)
        self.status='Starting'
        self.world=World(self.store,self.p,self.log)
        def ready(w):
            self.status='Running'
            if self.terrain_note:
                self.log(self.terrain_note)
            self.info.set('Ready. Select the address on your Xbox network.')
            self.log(self.info.get())
        def failed(error):
            if not self.world.alive():
                self.world=None
            self.status='Stopped' if not self.world else 'Check log'
            self.update()
            messagebox.showerror('Server startup',error,parent=self.root)
        self.task('Starting '+self.p.name+'…',self.world.start,ready,failed)

    def stop(self,closing=False):
        if self.waiting or not self.world:
            return
        if self.world.online and not messagebox.askyesno('Players online',
             f'Warn {self.world.online} player(s) and stop after 30 seconds?',parent=self.root):
            return
        if self.console and self.console.winfo_exists():
            self.console.destroy()
            self.console=None
        self.status='Saving'
        self.closing=closing
        def done(_):
            self.status='Stopped'
            self.world=None
            self.bank_locked=bank_mode_locked(self.p)
            self.info.set('Server stopped and world saved.')
            self.log(self.info.get())
            if self.closing:
                self.root.after_idle(self.root.destroy)
        self.task('Saving world and stopping the Xbox service…',lambda:self.world.stop(grace=30),done)

    def close(self):
        if self.waiting:
            self.info.set('Wait for the current operation to finish before closing.')
        elif not self.allow_change():
            return
        elif self.world and self.world.alive():
            if self.world.online or messagebox.askyesno('Quit EQOA-X','Save and stop the server before closing?',parent=self.root):
                self.stop(True)
        else:
            self.root.destroy()


def run():
    parser=argparse.ArgumentParser()
    parser.add_argument('--data-dir',type=Path,default=HOME)
    parser.add_argument('--payload',type=Path,default=PAYLOAD)
    parser.add_argument('--verify',type=Path,help='run isolated package checks and write the specified new JSON report')
    parser.add_argument('--offline-seed',type=Path,help='verified seed for standalone package checks')
    args=parser.parse_args()
    if FROZEN:
        args.payload=PAYLOAD
    if args.verify:
        from check_manager import verify
        verify(args.payload,args.verify,args.offline_seed)
        return
    if os.name=='nt':
        ctypes.windll.user32.SetProcessDPIAware()
    root=tk.Tk()
    root.withdraw()
    try:
        store=Profiles(args.data_dir.resolve(),args.payload.resolve())
        lock=(store.home/'server-manager.lock').open('a+b')
        lock.seek(0)
        if os.name=='nt':
            import msvcrt
            try:
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:
                messagebox.showinfo('EQOA-X','The server manager is already open for this folder.')
                return
        manager=Manager(root,store)
        root.deiconify()
        root.mainloop()
    except Exception as e:
        messagebox.showerror('EQOA-X',str(e),parent=root)
        raise


if __name__=='__main__':
    run()
