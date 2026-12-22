# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local Windows world tools. Only the process that launched the host receives its key."""
import http.client
import json
import math
import queue
import re
import threading
import tkinter as tk
from tkinter import ttk, messagebox, font as tkfont


def request(endpoint, token, op, args=None, timeout=100):
    """One authenticated call over the loopback interface, without redirects or proxies."""
    match = re.fullmatch(r"http://127\.0\.0\.1:([0-9]{1,5})/?", endpoint)
    if not match or not re.fullmatch("[0-9a-fA-F]{64}", token):
        raise ValueError("The local server manager is unavailable.")
    conn = http.client.HTTPConnection("127.0.0.1", int(match[1]), timeout=timeout)
    try:
        body = json.dumps(dict(op=op, args=args or {}), allow_nan=False).encode()
        conn.request("POST", "/manage", body, {"Content-Type": "application/json",
                     "Authorization": "Bearer " + token, "Connection": "close"})
        response = conn.getresponse()
        raw = response.read()
        try:
            data = json.loads(raw)
        except ValueError:
            raise RuntimeError(f"Local server unavailable (HTTP {response.status}).") from None
        if response.status != 200:
            raise RuntimeError(data.get("error", "Local server rejected this action."))
        return data
    finally:
        conn.close()


def open_console(parent, endpoint, token, log):
    return Console(parent, endpoint, token, log)


PAPER, SURFACE, LINE = "#ffffff", "#f4f5f5", "#ced4d1"
TEXT, MUTED, GREEN, RED = "#192520", "#52605a", "#186047", "#9b2929"
SELECTED, HOVER = "#dceae3", "#e9eeeb"
FONT = ("Segoe UI", 10)
CAPTION = ("Segoe UI Semibold", 9)
H = ("Segoe UI Semibold", 15)
WORLDS = ("Tunaria", "Rathe", "Odus", "Lavastorm", "Plane of Sky", "Secrets")
SECTIONS = {
    "online": ("Online players", "name account level race class worldName place hp power", "Select a player for immediate actions. Refresh for current positions."),
    "characters": ("Characters", "charName serverid accountid level tunar bankTunar world", "Offline changes appear on next login. Bank changes may also require a new login."),
    "accountinfo": ("Accounts", "username accountid acctstatus acctlevel acctcreation lastlogin", "Bans affect one account. They also disconnect that account's active sessions."),
    "npcs": ("NPCs & spawns", "npc_name id world npc_level hp x_coord y_coord z_coord", "Copy creates a permanent spawn. Temporary copies disappear after death or restart."),
    "npcrespawn": ("Respawn timing", "npc_row seconds max_seconds note", "Use a spawn ID from NPCs & spawns. Timing changes apply on the next respawn."),
    "quests": ("Quests", "name questid status giver steps underway finished", "Existing players keep the revision they accepted. New offers use the published revision."),
    "loottables": ("Loot tables", "tablename id patternid weight minlevel maxlevel", "New weights apply to future rolls. Use Items to look up a pattern ID."),
    "npcloot": ("Creature loot", "npc_name tablename chance rolls chances", "Bind a creature name to a loot table. Existing drops are preserved."),
    "itempattern": ("Items", "itemname patternid levelreq maxstack", "Search by name or item ID. Select an item to grant it."),
    "spellpattern": ("Spells", "spellname spellid abilitylvl", "Search by name or spell ID. Select a spell to grant it."),
    "destinations": ("Travel points", "name label world", "Select a destination to move a character there."),
    "audit": ("Activity log", "at username action tbl rowkey detail", "Double-click an entry to read its details. Times are recorded by the server."),
}
LABELS = {
    "charName":"Character", "npc_name":"NPC name", "id":"ID", "serverid":"Character ID", "name":"Name",
    "accountid":"Account ID", "acctstatus":"Status", "acctlevel":"Access", "level":"Level", "hp":"HP",
    "acctcreation":"Created", "lastlogin":"Last login", "worldName":"World", "bankTunar":"Bank tunar",
    "npc_level":"Level", "npc_type":"NPC type", "modelid":"Model ID", "world":"World", "npc_row":"NPC spawn ID",
    "tablename":"Table name", "patternid":"Item ID", "minlevel":"Min level", "maxlevel":"Max level",
    "max_seconds":"Max seconds", "itemname":"Item", "levelreq":"Level", "maxstack":"Stack",
    "spellname":"Spell", "spellid":"Spell ID", "abilitylvl":"Level", "questid":"Quest ID", "underway":"Active",
    "at":"Time", "username":"Account", "tbl":"Table", "rowkey":"Record", "tunar":"Tunar", "bank_tunar":"Bank tunar",
    "x_coord":"X", "y_coord":"Y", "z_coord":"Z", "rewarditems":"Item rewards", "rewardtunar":"Tunar reward",
    "xp":"XP reward", "npcid":"Fixed spawn ID", "also":"Other targets", "anyorder":"Any order", "exactbase":"Exact base",
    "daygroup":"Daily group", "byclass":"Class rewards", "factionreq":"Faction needs", "notyet":"Missing items",
    "offerworld":"Offer world", "offerradius":"Offer radius", "offerheight":"Offer height", "offerx":"Offer X",
    "offery":"Offer Y", "offerz":"Offer Z", "password":"New password", "chances":"Per-roll rates",
    "chance":"Chance", "heal":"Restore HP and power", "location":"Destination",
}
INTS = set("level tunar bank_tunar count minlevel maxlevel rolls npc_row npc_level modelid npc_type hp patternid seconds max_seconds world offerworld npcid xp rewardtunar".split())
FLOATS = set("weight chance x y z radius height offerx offery offerz offerradius offerheight x_coord y_coord z_coord size facing".split())
TEXTAREA = set("offer accept decline declined started says waiting notyet reminder events choices notes journal detail asks byclass".split())
BOOLEANS = {"enabled","repeatable","exactbase","anyorder","heal"}
CHOICES = {"kind":("talk","give","show","kill","loot","reach"), "location":("inventory","bank")}
COUNTS = {"level":(1,60),"count":(1,1000),"tunar":(0,2147483647),"bank_tunar":(0,2147483647),
          "rolls":(1,1000),"seconds":(0,31536000),"max_seconds":(0,31536000)}
ROW_FIELDS = {"npcs":"npc_name world x_coord y_coord z_coord facing npc_level hp size modelid npc_type",
              "npcrespawn":"npc_row seconds max_seconds note", "npcloot":"npc_name tablename chance rolls chances note",
              "loottables":"tablename patternid weight minlevel maxlevel"}
QUEST_FIELDS = "name enabled giver minlevel maxlevel repeatable offer accept decline declined started notes"
RULES = "requires excludes classes races daygroup asks factionreq events offerworld offerx offery offerz offerradius offerheight"
STEPS = ("kind journal target npcid also count items tunar chance answer says waiting notyet reminder xp rewardtunar "
         "rewarditems spells factions byclass choices world x y z radius height anyorder exactbase events")
DEFAULT_STEP = dict(kind="talk", count=1, radius=15, world=0, journal="", target="")


def label(name):
    return LABELS.get(name,name.replace("_"," ").capitalize())


def heading(p, text, font=FONT, color=TEXT, **kw):
    return tk.Label(p,text=text,fg=color,bg=p.cget("bg"),font=font,anchor="w",**kw)


def button(p, text, func, *, primary=False, warn=False):
    if not primary:
        return ttk.Button(p,text=text,command=func,width=0,style="GMRemove.TButton" if warn else "GM.TButton")
    b=tk.Button(p,text=text,command=func,bg=GREEN,fg=PAPER,activebackground="#0f422f",
                activeforeground=PAPER,padx=13,pady=5,bd=0,relief="flat",highlightthickness=1,
                highlightbackground=GREEN,highlightcolor=TEXT,font=CAPTION)
    b.bind("<Enter>",lambda e:b.configure(bg="#124f3a"))
    b.bind("<Leave>",lambda e:b.configure(bg=GREEN))
    return b


def section_button(parent,title,command):
    b=tk.Button(parent,text=title,command=command,anchor="w",bg=SURFACE,fg=TEXT,
                activebackground=SELECTED,activeforeground=GREEN,bd=0,relief="flat",
                padx=12,pady=3,highlightthickness=1,highlightbackground=SURFACE,highlightcolor=GREEN,font=FONT)
    b.bind("<Enter>",lambda e:b.configure(bg=HOVER) if b.cget("bg")==SURFACE else None)
    b.bind("<Leave>",lambda e:b.configure(bg=SURFACE) if b.cget("bg")==HOVER else None)
    return b


def select_section(buttons,key):
    for k,b in buttons.items():
        b.configure(bg=SELECTED if key==k else SURFACE,fg=GREEN if key==k else TEXT,
                    font=("Segoe UI Semibold",10) if key==k else FONT)


def footer(parent,**placement):
    bar=tk.Frame(parent,bg=SURFACE)
    bar.pack(side="bottom",fill="x",**placement)
    tk.Frame(bar,bg=LINE,height=1).pack(fill="x")
    row=tk.Frame(bar,bg=SURFACE,padx=18,pady=11)
    row.pack(fill="x")
    return row


def size_window(w,width,height,min_width,min_height):
    """Scale the working area with the Windows text size, within the desktop."""
    scale=max(1.0,round(w.winfo_fpixels("1i")/96,2))
    width=min(round(width*scale),w.winfo_screenwidth()-48)
    height=min(round(height*scale),w.winfo_screenheight()-100)
    w.geometry(f"{width}x{height}")
    w.minsize(min(width,round(min_width*scale)),min(height,round(min_height*scale)))


def entry(p, **kw):
    return tk.Entry(p,bg=PAPER,fg=TEXT,insertbackground=TEXT,relief="flat",font=FONT,highlightthickness=1,
                    highlightbackground="#aab4ae",highlightcolor=GREEN,selectbackground=GREEN,
                    selectforeground=PAPER,bd=3,**kw)


def show_value(k,v):
    if k=="world" and isinstance(v,int) and 0<=v<len(WORLDS):
        return WORLDS[v]
    if k=="acctstatus":
        return {1:"Active",-1:"Banned"}.get(v,str(v))
    if isinstance(v,float):
        return f"{v:.3f}".rstrip("0").rstrip(".")
    return "" if v is None else " ".join(str(v).split())


def parse_value(k,text,required):
    if k!="password":
        text=text.strip()
    if not text and k in required:
        raise ValueError(label(k)+" is required.")
    if not text:
        return "" if k not in INTS|FLOATS else None
    if k in INTS|FLOATS:
        try:
            value=int(text) if k in INTS else float(text)
            if not math.isfinite(value):
                raise ValueError
        except (ValueError, OverflowError):
            raise ValueError(f"Check the number entered for {label(k)}.") from None
        if k in COUNTS:
            low,high=COUNTS[k]
            if not low<=value<=high:
                raise ValueError(f"{label(k)} must be between {low} and {high}.")
        return value
    if k=="also":
        return [s.strip() for s in text.split(",") if s.strip()]
    if k in ("character","item","spell") and text.isdigit():
        return int(text)
    return text


class Form(tk.Frame):
    """Scrollable name/value editor. Keep fields outside the form unchanged."""
    def __init__(self,p,keys,values,required=""):
        super().__init__(p,bg=PAPER)
        self.rows={}
        self.required=required.split()
        scroll=ttk.Scrollbar(self)
        self.canvas=tk.Canvas(self,bg=PAPER,bd=0,highlightthickness=0,yscrollcommand=scroll.set)
        scroll.config(command=self.canvas.yview)
        scroll.pack(side="right",fill="y")
        self.canvas.pack(side="left",fill="both",expand=True)
        inner=tk.Frame(self.canvas,bg=PAPER,padx=17,pady=9)
        area=self.canvas.create_window((0,0),anchor="nw",window=inner)
        inner.columnconfigure(1,weight=1)
        inner.bind("<Configure>",lambda e:self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",lambda e:self.canvas.itemconfigure(area,width=e.width))
        wheel=lambda e:self.canvas.yview_scroll(-1 if e.delta>0 else 1,"units")
        self.canvas.bind("<MouseWheel>",wheel)
        inner.bind("<MouseWheel>",wheel)
        for i,k in enumerate(keys.split()):
            v=values.get(k,"")
            if v is None:v=""
            if isinstance(v,list):v=", ".join(str(n) for n in v)
            title=heading(inner,label(k)+(" *" if k in self.required else ""),FONT,TEXT)
            title.grid(row=i,column=0,sticky="nw",padx=(0,16),pady=8)
            title.bind("<MouseWheel>",wheel)
            if k in BOOLEANS:
                var=tk.BooleanVar(inner,value=bool(v))
                field=ttk.Checkbutton(inner,variable=var,style="GM.TCheckbutton",takefocus=True)
                self.rows[k]=lambda var=var,k=k:var.get() if k=="heal" else int(var.get())
            elif k in CHOICES or k in {"world","offerworld"}:
                options=CHOICES.get(k,WORLDS)
                var=tk.StringVar(inner,value=options[v] if isinstance(v,int) and v in range(len(options)) else v or options[0])
                field=ttk.OptionMenu(inner,var,var.get(),*options,style="GM.TMenubutton")
                field["menu"].configure(bg=PAPER,fg=TEXT,font=FONT)
                self.rows[k]=var.get if k in CHOICES else lambda var=var:WORLDS.index(var.get())
            elif k in TEXTAREA:
                field=tk.Text(inner,height=3,width=22,font=FONT,bg=PAPER,fg=TEXT,insertbackground=TEXT,
                              highlightbackground="#aab4ae",highlightcolor=GREEN,highlightthickness=1,
                              bd=0,relief="flat",padx=6,pady=4,wrap="word",undo=True)
                field.insert("1.0",str(v))
                self.rows[k]=lambda field=field:field.get("1.0","end-1c")
            else:
                field=entry(inner,show="●" if k=="password" else "")
                field.insert(0,str(v))
                self.rows[k]=field.get
            field.grid(row=i,column=1,sticky="ew",pady=4,ipady=2 if isinstance(field,tk.Entry) else 0)
            if not isinstance(field,tk.Text):
                field.bind("<MouseWheel>",wheel)
            field.bind("<FocusIn>",self.reveal)
    def reveal(self,e):
        top,bottom=self.canvas.canvasy(0),self.canvas.canvasy(self.canvas.winfo_height())
        pos=e.widget.winfo_y()
        if pos<top or pos+e.widget.winfo_height()>bottom:
            self.canvas.yview_moveto(max(0,pos-8)/max(1,self.canvas.bbox("all")[3]))
    def read(self):
        out={}
        for k,get in self.rows.items():
            v=get()
            if isinstance(v,str) and k not in CHOICES and k not in TEXTAREA:
                v=parse_value(k,v,self.required)
            if v is not None:out[k]=v
        return out


def panel(parent,title,hint,width=575,height=500):
    w=tk.Toplevel(parent,bg=PAPER)
    w.title(title+" — EQOA-X")
    w.transient(parent)
    size_window(w,width,height,430,305)
    name=heading(w,title,H,wraplength=width-48,justify="left")
    name.pack(fill="x",padx=18,pady=(14,3))
    note=heading(w,hint,FONT,MUTED,wraplength=width-48,justify="left")
    note.pack(fill="x",padx=18,pady=(0,12))
    for widget in (name,note):
        widget.bind("<Configure>",lambda e:e.widget.config(wraplength=e.width-4))
    tk.Frame(w,bg=LINE,height=1).pack(fill="x",padx=18)
    return w


class Console(tk.Toplevel):
    def __init__(self,parent,endpoint,token,log):
        super().__init__(parent,bg=PAPER)
        self.title("Game Master — EQOA-X")
        size_window(self,1140,720,825,535)
        self.endpoint,self.token,self.log=endpoint,token,log
        self.pending=False
        self.records=[]
        self.offset=0
        self.filter=tk.StringVar(self)
        self.notice=tk.StringVar(self,value="Ready")
        self.buttons={}
        self.section=None
        self.metrics=tkfont.Font(root=self,font=FONT)
        self.caption=tkfont.Font(root=self,font=CAPTION)
        line_height=self.metrics.metrics("linespace")
        style=ttk.Style(self)
        style.configure("GM.TButton",font=FONT,foreground=TEXT,padding=(9,3))
        style.configure("GMRemove.TButton",font=FONT,foreground=RED,padding=(9,3))
        style.configure("GM.TMenubutton",font=FONT,foreground=TEXT,anchor="w",padding=(5,3))
        style.configure("GM.TCheckbutton",background=PAPER)
        style.map("GM.TCheckbutton",background=[("active",PAPER)])
        style.configure("Owner.Treeview",background=PAPER,fieldbackground=PAPER,foreground=TEXT,
                        font=FONT,borderwidth=0,rowheight=line_height+10)
        style.configure("Owner.Treeview.Heading",background=SURFACE,foreground=TEXT,font=CAPTION,padding=(6,5))
        style.map("Owner.Treeview",background=[("selected",GREEN)],foreground=[("selected",PAPER)])

        mast=tk.Frame(self,bg=TEXT,height=max(56,line_height+30),padx=22)
        mast.pack(fill="x")
        mast.pack_propagate(False)
        for name,ink in (("EQOA-",PAPER),("X","#b3de76")):
            heading(mast,name,("Segoe UI",17,"bold"),ink,padx=0,bd=0).pack(side="left")
        tk.Frame(mast,bg="#587065",width=1,height=23).pack(side="left",padx=17)
        heading(mast,"Game Master",("Segoe UI",13),PAPER).pack(side="left")

        rail=tk.Frame(self,bg=SURFACE,padx=7,pady=11)
        rail.pack(side="left",fill="y")
        side=tk.Frame(rail,bg=SURFACE)
        side.pack(fill="x")
        tk.Frame(self,bg=LINE,width=1).pack(side="left",fill="y")
        for i,(key,(title,*_)) in enumerate(SECTIONS.items()):
            if key in ("npcs","itempattern","audit"):
                tk.Frame(side,bg=LINE,height=1).grid(row=i*2,column=0,sticky="ew",padx=9,pady=7)
            b=section_button(side,title,lambda k=key:self.navigate(k))
            b.configure(width=17)
            side.rowconfigure(i*2+1,weight=1)
            b.grid(row=i*2+1,column=0,sticky="nsew",pady=1)
            self.buttons[key]=b
        body=tk.Frame(self,bg=PAPER,padx=20,pady=13)
        body.pack(expand=True,fill="both")
        self.heading=heading(body,"",H)
        self.heading.pack(fill="x")
        self.hint=heading(body,"",FONT,MUTED,wraplength=760,justify="left")
        self.hint.pack(fill="x",pady=(3,12))
        self.hint.bind("<Configure>",lambda e:self.hint.config(wraplength=e.width))
        search=tk.Frame(body,bg=PAPER)
        search.pack(fill="x",pady=(0,12))
        self.query=entry(search,textvariable=self.filter)
        self.query.pack(side="left",fill="both",expand=True,padx=(0,6))
        self.query.bind("<Return>",lambda e:self.refresh(0))
        button(search,"Search",lambda:self.refresh(0),primary=True).pack(side="left")
        button(search,"Clear",lambda:(self.filter.set(""),self.refresh(0))).pack(side="left",padx=6)
        button(search,"Refresh",lambda:self.refresh(self.offset)).pack(side="right")
        self.status=heading(body,"",FONT,MUTED,textvariable=self.notice,wraplength=790,justify="left")
        self.status.pack(fill="x",side="bottom",pady=(7,0))
        self.status.bind("<Configure>",lambda e:self.status.configure(wraplength=e.width-4))
        self.actionbar=tk.Frame(body,bg=PAPER)
        self.actionbar.pack(side="bottom",fill="x")
        tk.Frame(body,bg=LINE,height=1).pack(side="bottom",fill="x",pady=(0,12))
        foot=tk.Frame(body,bg=PAPER)
        foot.pack(side="bottom",fill="x",pady=8)
        self.counter=heading(foot,"",CAPTION,MUTED)
        self.counter.pack(side="left")
        self.next=button(foot,"Next  ›",lambda:self.refresh(self.offset+60))
        self.next.pack(side="right")
        self.prev=button(foot,"‹  Previous",lambda:self.refresh(self.offset-60))
        self.prev.pack(side="right",padx=6)
        listing=tk.Frame(body,bg=PAPER)
        listing.pack(expand=True,fill="both")
        self.gridview=ttk.Treeview(listing,show="headings",selectmode="browse",style="Owner.Treeview")
        self.gridview.tag_configure("alternate",background="#f6f8f7")
        vert=ttk.Scrollbar(listing,command=self.gridview.yview)
        horiz=ttk.Scrollbar(listing,command=self.gridview.xview,orient="horizontal")
        def scroll_x(start,end):
            horiz.set(start,end)
            if float(start)<=0 and float(end)>=1:
                horiz.pack_forget()
            elif not horiz.winfo_manager():
                horiz.pack(side="bottom",fill="x",before=vert)
        self.gridview.configure(yscrollcommand=vert.set,xscrollcommand=scroll_x)
        vert.pack(side="right",fill="y")
        self.gridview.pack(fill="both",expand=True)
        self.gridview.bind("<Double-1>",self.double_click)
        self.bind("<Control-f>",lambda e:self.query.focus_set())
        self.navigate("online")

    def run(self,op,args,callback,writing=False,parent=None):
        if self.pending:
            self.bell()
            return
        self.pending=True
        owner=parent or self
        self.notice.set("Applying changes…" if writing else "Loading…")
        self.configure(cursor="watch")
        results=queue.Queue()
        def work():
            try:results.put((request(self.endpoint,self.token,op,args),None))
            except Exception as exc:results.put((None,str(exc)))
        def poll():
            if results.empty():
                self.after(60,poll);return
            self.pending=False
            self.configure(cursor="")
            payload,error=results.get()
            if error:
                self.notice.set("Action failed. Refresh to verify current state.")
                messagebox.showerror("Game master",error,parent=owner if owner.winfo_exists() else self)
                return
            self.notice.set("Ready")
            callback(payload)
        threading.Thread(target=work,daemon=True).start()
        self.after(60,poll)

    def navigate(self,key):
        if self.pending:
            self.bell();return
        select_section(self.buttons,key)
        self.section=key
        title,fields,hint=SECTIONS[key]
        self.heading.config(text=title)
        self.hint.config(text=hint)
        self.keys=fields.split()
        self.filter.set("")
        self.records=[]
        self.gridview.delete(*self.gridview.get_children())
        self.gridview.config(columns=self.keys)
        for n,k in enumerate(self.keys):
            numeric=k in {"tunar","bankTunar","level","hp","power","npc_level","seconds","max_seconds",
                          "maxstack","levelreq","minlevel","maxlevel","abilitylvl","chance","rolls","weight",
                          "x_coord","y_coord","z_coord","steps","underway","finished"}
            anchor="e" if numeric else "w"
            extent=self.caption.measure(label(k))+22
            spaces=42 if k=="detail" else 21 if n==0 or k in ("giver","tablename","label","note") else 14
            if numeric:spaces=8
            width=max(extent,self.metrics.measure("0")*spaces)
            self.gridview.heading(k,text=label(k),anchor=anchor)
            minimum=max(extent,width if k in ("class","race","place","worldName") else width-22)
            self.gridview.column(k,width=width,minwidth=minimum,anchor=anchor)
        self.actions()
        self.refresh(0)

    def refresh(self,offset=0,notice=""):
        k=self.section
        term=self.filter.get().strip()
        op,bucket={"online":("online_players","players"),"quests":("quest_list","quests"),
                   "audit":("audit_log","rows"),"destinations":("teleport_destinations","destinations")}.get(k,("query_rows","rows"))
        params=dict(offset=offset,limit=60,search=term)
        if op=="query_rows":params["table"]=k
        if k in ("online","destinations"):params={}
        def display(data):
            rows=data.get(bucket) or []
            if k in ("online","destinations"):
                rows=[r for r in rows if term.lower() in " ".join(str(v) for v in r.values()).lower()]
                total=len(rows)
                rows=rows[offset:offset+60]
            else:total=data.get("total",len(rows))
            self.offset,self.records=offset,rows
            self.gridview.delete(*self.gridview.get_children())
            for i,r in enumerate(rows):
                self.gridview.insert("","end",iid=str(i),values=[show_value(f,r.get(f)) for f in self.keys],
                                     tags=("alternate",) if i%2 else ())
            self.counter.configure(text=f"{offset+1}–{offset+len(rows)} of {total:,}" if rows else "No results")
            self.prev.configure(state="normal" if offset else "disabled")
            self.next.configure(state="normal" if offset+len(rows)<total else "disabled")
            self.notice.set(notice or ("Select an entry to manage it." if rows else "No matching entries."))
        self.run(op,params,display)

    def selected(self):
        selection=self.gridview.selection()
        if not selection:
            self.notice.set("Select an entry first.");self.bell();return None
        return self.records[int(selection[0])]

    def double_click(self,event):
        if self.gridview.identify_row(event.y) and not self.pending:
            self.primary()

    def actions(self):
        for child in self.actionbar.winfo_children():child.destroy()
        k=self.section
        if k=="online":
            actions=[("Character",self.character),("Teleport",self.teleport),("Item",self.grant_item),
                     ("Spell",self.grant_spell),("Message",self.message),("Kick",self.kick),("Broadcast",self.broadcast)]
        elif k=="characters":
            actions=[("Edit character",self.character),("Teleport",self.teleport),("Give item",self.grant_item),
                     ("Grant spell",self.grant_spell)]
        elif k=="accountinfo":
            actions=[("Ban / unban",self.ban),("Kick",self.kick),("New account",self.create_account),("Set password",self.password)]
        elif k in ROW_FIELDS:
            actions=[("Edit",self.edit_row)]
            if k=="npcs":
                actions.extend([("Copy spawn",lambda:self.edit_row("clone")),("Temporary spawn",self.spawn)])
            else:actions.append(("Add entry",lambda:self.edit_row("add")))
            actions.append(("Remove",self.remove))
        elif k=="quests":actions=[("Edit quest",self.quest),("New quest",lambda:QuestEditor(self,{}))]
        elif k=="itempattern":actions=[("Give item",self.grant_item),("Details",self.details)]
        elif k=="spellpattern":actions=[("Grant spell",self.grant_spell),("Details",self.details)]
        elif k=="destinations":actions=[("Teleport",self.teleport)]
        else:actions=[("Details",self.details)]
        self.primary=actions[0][1]
        for i,(text,fn) in enumerate(actions):
            button(self.actionbar,text,lambda fn=fn:fn() if not self.pending else self.bell(),
                   primary=i==0,warn=text=="Remove").pack(side="left",padx=(0,6))

    def details(self):
        r=self.selected()
        if r: messagebox.showinfo(SECTIONS[self.section][0],"\n\n".join(f"{label(k)}    {v}" for k,v in r.items() if not k.startswith("_")),parent=self)


    def edit(self,title,hint,keys,values,apply,required="",submit="Apply",height=None):
        w=panel(self,title,hint,height=height or min(705,max(306,180+len(keys.split())*43)))
        controls=footer(w)
        fields=Form(w,keys,values,required)
        fields.pack(fill="both",expand=True)
        def close():
            if not self.pending:w.destroy()
        def accept():
            if self.pending:return
            try:
                v=fields.read()
                if "password" in v and not re.fullmatch(r"[ -~]{4,31}",v["password"]):
                    raise ValueError("Use 4–31 printable ASCII characters for Xbox login.")
                apply(w,v)
            except ValueError as exc:
                messagebox.showwarning("Check your entry",str(exc),parent=w)
        button(controls,"Cancel",close).pack(side="right")
        button(controls,submit,accept,primary=True).pack(side="right",padx=8)
        w.protocol("WM_DELETE_WINDOW",close)
        w.bind("<Escape>",lambda e:close())
        w.grab_set()
        return w

    def commit(self,w,op,args,description,*,confirm=True):
        if self.pending:return
        if confirm:
            text=description+"?\n\nThe server will save a database snapshot before applying this change."
            if not messagebox.askokcancel("Review change",text,parent=w or self):return
        if w:w.config(cursor="watch")
        def done(data):
            if w and w.winfo_exists():w.destroy()
            message=data.get("live") or data.get("message") or data.get("change",{}).get("live") or ""
            if "sentTo" in data:message=f"Sent to {data['sentTo']} player(s)."
            if op=="quest_save":
                message=f"Quest {data['questid']}  •  {message}"
                if data.get("problems"):
                    messagebox.showinfo("Draft issues","\n".join(data["problems"][:10]),parent=self)
            if op=="set_character" and data.get("healNote"):message=data["healNote"]
            if op=="ban_account":message="Account banned." if data["banned"] else "Account unbanned."
            if op=="kick_player":message="Kick processed."
            if op=="set_account_password":message="Account password changed."
            if op=="give_item":message=f"Granted {data.get('given',0)}. {message}"
            if self.section in ("npcloot","loottables"):message="Future rolls will use the new settings."
            if not message:message="Change saved."
            if "not applied" in message.lower():
                messagebox.showwarning("Saved, pending reload",message,parent=self)
            self.log(f"GM   {description}")
            self.refresh(self.offset,message[:300])
        self.run(op,args,done,True,parent=w)

    def character(self):
        r=self.selected()
        if not r:return
        who=r.get("name",r.get("charName"))
        before={"level":r["level"],"tunar":r["tunar"]}
        if "bankTunar" in r:before["bank_tunar"]=r["bankTunar"]
        def apply(w,v):
            patch={k:n for k,n in v.items() if (k=="heal" and n) or (k!="heal" and before.get(k)!=n)}
            if not patch:raise ValueError("Change a value or choose to restore health.")
            description="Update "+who+" • "+", ".join(f"{label(k)} {n}" for k,n in patch.items())
            self.commit(w,"set_character",dict(character=r["serverid"],**patch),description)
        self.edit("Edit "+who,"Only changed values are sent. Restoring health and power requires a living online character.",
                  " ".join(before)+" heal",before,apply," ".join(before))

    def target(self,field):
        r=self.selected()
        if not r:return None
        if self.section in ("online","characters"):
            return "character",r["serverid"],r.get("name",r.get("charName"))
        identity,title={"item":("patternid","itemname"),"spell":("spellid","spellname"),"place":("name","name")}[field]
        return field,r[identity],r[title]

    def grant_item(self):
        t=self.target("item")
        if not t:return
        k,id_,name=t
        ask="item" if k=="character" else "character"
        def apply(w,v):
            v[k]=id_
            self.commit(w,"give_item",v,f"Give {v['count']} × {v['item']} to character {v['character']} ({v['location']})")
        self.edit(f"Give item  •  {name}","Use a numeric ID or an exact name. Bank grants appear at the next sign-in.",
                  ask+" count location",{"count":1},apply,ask+" count","Give item")

    def grant_spell(self):
        t=self.target("spell")
        if not t:return
        k,id_,name=t
        ask="spell" if k=="character" else "character"
        def apply(w,v):
            v[k]=id_
            self.commit(w,"grant_spell",v,f"Grant spell {v['spell']} to character {v['character']}")
        self.edit(f"Grant spell  •  {name}","Use a numeric ID or exact name for one spell.",
                  ask,{},apply,ask,"Grant spell")

    def teleport(self):
        t=self.target("place")
        if not t:return
        k,id_,name=t
        if k=="place":
            return self.edit("Travel to "+name,"Enter the character's name or numeric ID.","character",{},
                lambda w,v:self.commit(w,"teleport_character",dict(place=id_,**v),f"Move {v['character']} to {name}"),
                "character","Teleport")
        def apply(w,v):
            if v["place"]:
                dest={"place":v["place"]}
                title=v["place"]
            else:
                if not {"x","y","z"}<=v.keys():
                    raise ValueError("Enter a destination or all three coordinates.")
                title=f"{WORLDS[v['world']]} ({v['x']}, {v['y']}, {v['z']})"
                dest={k:n for k,n in v.items() if k!="place"}
            self.commit(w,"teleport_character",dict(character=id_,**dest),f"Move {name} to {title}")
        self.edit("Teleport "+name,"Enter a travel destination such as Freeport. Leave Place empty to use world coordinates.",
                  "place world x y z",{},apply,submit="Teleport")

    def create_account(self):
        def apply(w,v):
            self.commit(w,"create_account",v,"Create player account "+v["username"])
        self.edit("Create account","Use 3–16 letters, digits or underscores. Choose a password used only on this server.",
                  "username password",{},apply,"username password","Create account")

    def password(self):
        r=self.selected()
        if not r:return
        self.edit("Reset password","Only use a password unique to this server.","password",{},
            lambda w,v:self.commit(w,"set_account_password",dict(account=r["accountid"],**v),"Reset password for "+r["username"]),
            "password","Reset")

    def ban(self):
        r=self.selected()
        if not r:return
        ban=r["acctstatus"]!=-1
        title=("Ban " if ban else "Unban ")+r["username"]
        self.edit(title,"The reason is saved in the activity log. A ban disconnects this account.","reason",{},
            lambda w,v:self.commit(w,"ban_account",dict(account=r["accountid"],banned=ban,**v),title),
            "reason","Ban" if ban else "Unban")

    def kick(self):
        r=self.selected()
        if not r:return
        key=dict(account=r["accountid"]) if self.section=="accountinfo" else dict(character=r["serverid"])
        title="Disconnect "+(r.get("username") or r.get("name"))
        self.edit(title,"The player may reconnect. A reason is optional.","reason",{},
            lambda w,v:self.commit(w,"kick_player",dict(**key,**v),title,confirm=False),submit="Disconnect")

    def broadcast(self):
        self.edit("Broadcast","Send one line to everyone online.","text",{},
                  lambda w,v:self.commit(w,"broadcast",v,"Broadcast sent",confirm=False),"text","Send")

    def message(self):
        r=self.selected()
        if not r:return
        self.edit("Message "+r["name"],"Send a private message from the game master.","text",{},
                  lambda w,v:self.commit(w,"message_player",dict(character=r["serverid"],**v),"Message sent",confirm=False),"text","Send")

    def spawn(self):
        r=self.selected()
        if not r:return
        def apply(w,v):
            args={"template":r["npc_name"]}
            if v["beside"]:args["beside"]=v["beside"]
            else:args.update(world=v["world"],x=v["x"],y=v["y"],z=v["z"])
            self.commit(w,"spawn_npc",args,"Spawn "+r["npc_name"],confirm=False)
        self.edit("Temporary spawn","Enter a player name in Beside or leave it blank to use coordinates.",
                  "beside world x y z",{"world":r["world"],**{k:r[k+"_coord"] for k in "xyz"}},apply,"x y z","Spawn")

    def edit_row(self,mode="edit"):
        table=self.section
        keys=ROW_FIELDS[table].split()
        if mode=="add":
            r={"chance":100,"rolls":1,"minlevel":1,"maxlevel":60,"weight":1,"seconds":300,"max_seconds":0}
        else:
            r=self.selected()
            if not r:return
            if mode=="edit":keys=[k for k in keys if k not in r["__key"]]
        required=" ".join(k for k in keys if k not in ("note","chances"))
        title={"clone":"Copy spawn","add":"Add entry","edit":"Edit entry"}[mode]
        hint={"npcs":"A permanent NPC update refreshes the spawn. Wait until combat ends.",
              "loottables":"Choose an existing item ID and a nonnegative relative weight.",
              "npcrespawn":"Set max seconds to 0 for a fixed interval.",
              "npcloot":"Use an exact creature and table name. Enter chance as a percentage from 0 to 100."}[table]
        def apply(w,v):
            if table=="loottables" and (v["minlevel"]>v["maxlevel"] or v["weight"]<0):
                raise ValueError("Check the level range and weight.")
            if table=="npcloot" and not 0<=v["chance"]<=100:raise ValueError("Chance must be 0 to 100.")
            if table=="npcrespawn" and v["max_seconds"] and v["max_seconds"]<v["seconds"]:
                raise ValueError("Max seconds must be at least as long as seconds, or zero.")
            if table=="npcs" and (v["hp"]<0 or v["size"]<0 or not 1<=v["npc_level"]<=255):
                raise ValueError("Check HP, size and level.")
            args={"table":table}
            if mode!="add":
                args["key"]=r["__key"]
                args["expect"]={k:n for k,n in r.items() if k!="__key"}
                changes={k:n for k,n in v.items() if r[k]!=n}
                if mode=="edit" and not changes:raise ValueError("No changes to save.")
                args["changes" if mode=="clone" else "values"]=changes
            else:args["values"]=v
            op={"add":"insert_row","edit":"update_row","clone":"clone_row"}[mode]
            self.commit(w,op,args,title+" • "+SECTIONS[table][0]+" "+str(args.get("key","")))
        self.edit(title+"  •  "+SECTIONS[table][0],hint," ".join(keys),r,apply,required,"Save")

    def remove(self):
        r=self.selected()
        if not r:return
        args=dict(table=self.section,key=r["__key"],expect={k:v for k,v in r.items() if k!="__key"})
        self.commit(None,"delete_row",args,"Remove "+SECTIONS[self.section][0]+" "+str(r["__key"]))

    def quest(self):
        r=self.selected()
        if r:self.run("quest_get",{"quest":r["questid"]},lambda data:QuestEditor(self,data))



class QuestEditor(tk.Toplevel):
    """Edit the full ordered quest and publish the displayed draft as one change."""
    def __init__(self,parent,data):
        super().__init__(parent,bg=PAPER)
        self.parent=parent
        self.transient(parent)
        self.title("Quest editor — EQOA-X")
        size_window(self,960,740,720,450)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW",self.close)
        self.header=dict(data.get("quest",dict(enabled=0,minlevel=1,maxlevel=60,repeatable=0)))
        self.revision=data.get("revision","")
        self.steps=[dict(row) for row in data.get("steps",[])]
        self.current=None
        self.fields=None
        self.unlocks=data.get("unlocks",[])
        self.choice=[]
        heading(self,self.header.get("name","New quest"),H).pack(fill="x",padx=18,pady=(12,4))
        description=heading(self,"Existing characters finish their original version. New offers use your published changes.",
                            FONT,MUTED,justify="left",wraplength=660)
        description.pack(fill="x",padx=18,pady=(0,13))
        description.bind("<Configure>",lambda e:description.config(wraplength=e.width-4))
        tk.Frame(self,bg=LINE,height=1).pack(fill="x")
        shell=tk.Frame(self,bg=PAPER)
        shell.pack(fill="both",expand=True)
        nav=tk.Frame(shell,bg=SURFACE,padx=10,pady=10)
        nav.pack(side="left",fill="y")
        tk.Frame(shell,bg=LINE,width=1).pack(side="left",fill="y")
        self.sections={}
        for k,t in (("main","Quest & dialogue"),("rules","Requirements & events"),("travel","Travel unlocks")):
            self.sections[k]=section_button(nav,t,lambda k=k:self.activate(k))
            self.sections[k].pack(fill="x",pady=1)
        heading(nav,"Quest steps",CAPTION,MUTED).pack(fill="x",pady=(12,6))
        self.list=tk.Listbox(nav,bg=PAPER,fg=TEXT,bd=0,font=FONT,width=28,height=6,
                         selectbackground=GREEN,selectforeground=PAPER,highlightthickness=1,highlightbackground=LINE,
                         highlightcolor=GREEN,exportselection=False,activestyle="none")
        self.list.pack(fill="both",expand=True,pady=(0,6))
        self.list.bind("<<ListboxSelect>>",self.pick)
        move=tk.Frame(nav,bg=SURFACE)
        move.pack(fill="x")
        for title,fn in (("Add",self.add),("↑",lambda:self.move(-1)),("↓",lambda:self.move(1)),("Remove",self.remove)):
            button(move,title,fn,warn=title=="Remove").pack(side="left",padx=(0,4))
        self.right=tk.Frame(shell,bg=PAPER)
        self.right.pack(fill="both",expand=True)
        self.tag=heading(self.right,"",("Segoe UI Semibold",12))
        self.tag.pack(fill="x",padx=17,pady=(13,3))
        self.note=heading(self.right,"",FONT,MUTED,wraplength=560,justify="left")
        self.note.pack(fill="x",padx=17,pady=(0,3))
        self.note.bind("<Configure>",lambda e:self.note.config(wraplength=e.width-4))
        controls=footer(self,before=shell)
        button(controls,"Cancel",self.close).pack(side="right")
        button(controls,"Save revision",self.save,primary=True).pack(side="right",padx=7)
        problems=data.get("problems",[])
        if problems:button(controls,f"Review {len(problems)} issue(s)",lambda:messagebox.showinfo(
            "Existing quest issues","\n".join(problems[:12]),parent=self)).pack(side="left")
        self.activity=heading(controls,"",CAPTION,GREEN)
        self.activity.pack(side="left",padx=6)
        self.activate("main")

    def close(self):
        if not self.parent.pending:self.destroy()

    def capture(self):
        if self.parent.pending:return False
        if self.current is None:return True
        try:
            if self.current=="travel":
                records=[]
                for raw in self.fields.get("1.0","end-1c").splitlines():
                    if not raw.strip():continue
                    left,sep,right=raw.partition("|")
                    if not sep or not left.strip() or not right.strip():
                        raise ValueError("Use one NPC | Destination pair per line.")
                    records.append({"npc":left.strip(),"dest":right.strip()})
                self.unlocks=records
            else:
                vals=self.fields.read()
                if isinstance(self.current,int):self.steps[self.current].update(vals)
                else:self.header.update(vals)
            return True
        except ValueError as exc:
            messagebox.showwarning("Check your entry",str(exc),parent=self)
            self.highlight()
            return False

    def highlight(self):
        select_section(self.sections,self.current)
        self.list.selection_clear(0,"end")
        if isinstance(self.current,int):
            self.list.selection_set(self.current)
            self.list.see(self.current)

    def activate(self,part,read=True):
        if read and not self.capture():return
        if self.fields:self.fields.destroy()
        self.current=part
        self.list.delete(0,"end")
        for i,row in enumerate(self.steps):
            self.list.insert("end",f"{i+1}.  {row.get('kind','talk')}   {row.get('target','')}"[:30])
        self.highlight()
        if part=="main":
            title="Quest & dialogue"
            note="Enable to offer this quest. Leave it disabled to keep a draft. Enter the giver’s exact NPC name."
            self.fields=Form(self.right,QUEST_FIELDS,self.header)
        elif part=="rules":
            title="Requirements & events"
            note="Keep optional rules blank unless needed. Preserve identifiers and use the server’s JSON format for events."
            self.fields=Form(self.right,RULES,self.header)
        elif part=="travel":
            title="Travel unlocks"
            note="Enter one route per line as NPC | Destination. Unlocks are available after completion."
            self.fields=tk.Text(self.right,font=FONT,bg=PAPER,fg=TEXT,insertbackground=TEXT,padx=10,pady=10,
                                highlightbackground=LINE,highlightcolor=GREEN,highlightthickness=1,
                                relief="flat",bd=0,width=40,height=8,wrap="word",undo=True)
            self.fields.insert("1.0","\n".join(f"{u['npc']} | {u['dest']}" for u in self.unlocks))
        else:
            title=f"Step {part+1} of {len(self.steps)}"
            note=("Use exact NPC names and item IDs. Enter extra targets as a comma list. Loot chance is 0–1. "
                  "Leave optional fields blank to keep their defaults.")
            self.fields=Form(self.right,STEPS,self.steps[part])
        inset=17 if part=="travel" else 0
        self.fields.pack(fill="both",expand=True,padx=inset,pady=inset)
        self.tag.configure(text=title)
        self.note.configure(text=note)

    def pick(self,_event):
        selection=self.list.curselection()
        if selection and selection[0]!=self.current:self.activate(selection[0])

    def add(self):
        if self.capture():
            self.steps.append(dict(DEFAULT_STEP))
            self.activate(len(self.steps)-1,False)

    def remove(self):
        if self.parent.pending or not isinstance(self.current,int):return
        if messagebox.askokcancel("Remove step",f"Remove step {self.current+1} from this draft?",parent=self):
            del self.steps[self.current]
            self.activate(min(self.current,len(self.steps)-1) if self.steps else "main",False)

    def move(self,direction):
        i=self.current
        if not isinstance(i,int) or not 0<=i+direction<len(self.steps) or not self.capture():return
        self.steps.insert(i+direction,self.steps.pop(i))
        self.activate(i+direction,False)

    def save(self):
        if not self.capture():return
        if not self.header.get("name"):
            messagebox.showwarning("Quest","Enter a name in Quest & dialogue.",parent=self)
            return
        if self.header.get("enabled") and not self.steps:
            messagebox.showwarning("Quest","Add a step before enabling this quest.",parent=self)
            return
        args=dict(quest=self.header,steps=self.steps,unlocks=self.unlocks,revision=self.revision)
        verb="Publish" if self.header.get("enabled") else "Save disabled draft for"
        self.parent.commit(self,"quest_save",args,f"{verb} {self.header['name']} with {len(self.steps)} steps")

