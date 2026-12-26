"""RT60 Tuner 2.2. Selection edits are local until a reviewed Apply."""
import json
import os
import sys
import queue
import threading
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import live
from rt60 import KEYS, ROWS, SLOT, decode, encode, preset, exclusive, Blocked, require

BG, CARD, KEY, INK = '#101620', '#1b2636', '#304158', '#eff5fc'
SOFT, MINT, AMBER, RED = '#aec1d6', '#69e4bf', '#ffca78', '#ff9a99'


def panel(parent, color=BG, **kw):
    f=tk.Frame(parent,bg=color)
    f.pack(**kw)
    return f


def label(parent,text,color=INK,size=10,bold=False,**kw):
    w=tk.Label(parent,text=text,anchor='w',justify='left',fg=color,bg=parent['bg'],
               font=('Segoe UI',size,'bold' if bold else 'normal'))
    w.pack(**kw)
    return w


def button(parent,text,command,primary=False,**kw):
    w=tk.Button(parent,text=text,command=command,bg=MINT if primary else KEY,
                fg=BG if primary else INK,activebackground='#9beed5',activeforeground=BG,
                disabledforeground='#8094aa',font=('Segoe UI',10,'bold'),
                relief='flat',bd=0,padx=12,pady=6,cursor='hand2')
    w.pack(**kw)
    return w


def describe(v):
    a,p,r=v
    return f'{a/100:.2f} mm   Â·   '+(f'RT {p/100:.2f} down / {r/100:.2f} up' if p else 'Rapid Trigger off')


class App:
    def __init__(self,root,folder):
        self.root,self.folder=root,folder
        self.review=None
        self.draft={}
        self.busy=False
        self.updating=True
        self.selected=set(KEYS)
        self.queue=queue.SimpleQueue()
        self.keys={}
        self.editors=[]
        self.scales=[]
        self.captions=[]
        self.vars=[]
        root.title('RT60 Tuner 2.2   /   GK10 RT60')
        root.configure(bg=BG)
        root.option_add('*Font','{Segoe UI} 10')
        root.resizable(False,False)
        root.protocol('WM_DELETE_WINDOW',self.close)
        body=panel(root,fill='x',padx=20,pady=16)
        head=panel(body,fill='x')
        label(head,'RT60 Tuner',INK,19,True,side='left')
        label(head,'GK10 RT60    /    2.2',SOFT,side='left',padx=12)
        self.refresh_btn=button(head,'Read keyboard',self.refresh,side='right')
        self.badge=label(head,'Offline',SOFT,10,True,side='right',padx=12)
        top=panel(body,fill='x',pady=(15,7))
        self.selection=label(top,'',INK,11,True,side='left')
        for title,group in [('Clear',[]),('WASD','WASD'),('All 61',KEYS)]:
            self.editors.append(button(top,title,lambda g=group:self.select(g),side='right',padx=(6,0)))
        board=panel(body,fill='x')
        widths={'Space':32,'Shift':8,'RShift':10,'Enter':8,'Caps':6,'Tab':5,'Back':7,'BS':5}
        for line in ROWS:
            row=panel(board,fill='x',pady=2)
            for k in line.split():
                w=button(row,{'BS':chr(92),'Quote':"'",'RWin':'Menu'}.get(k,k),
                         lambda key=k:self.pick(key),side='left',fill='x',expand=True,padx=2)
                w.configure(width=widths.get(k,3),padx=4,pady=7)
                self.keys[k]=w
        row=panel(body,fill='x',pady=(12,6))
        self.rt=tk.IntVar(value=1)
        self.toggle=tk.Checkbutton(row,text='Rapid Trigger',variable=self.rt,command=self.mode,
                   fg=INK,bg=BG,selectcolor=CARD,activebackground=BG,activeforeground=MINT,
                   highlightthickness=0,tristatevalue=-1)
        self.toggle.pack(side='left')
        self.mixed=label(row,'',SOFT,side='left',padx=8)
        self.load_btn=button(row,'Load preset',self.load_preset,side='right')
        self.save_btn=button(row,'Save preset',self.save_preset,side='right',padx=(0,6))
        controls=panel(body,fill='x')
        for i,title in enumerate(('Actuation','RT press','RT release')):
            col=panel(controls,CARD,side='left',fill='both',expand=True,padx=2)
            h=panel(col,CARD,fill='x',padx=10,pady=(8,0))
            label(h,title,INK,10,True,side='left')
            self.captions.append(label(h,'',MINT,12,True,side='right'))
            var=tk.IntVar(value=live.VALUES[i])
            scale=tk.Scale(col,from_=10 if i==0 else 1,to=340,resolution=1,variable=var,
                         orient='horizontal',length=220,showvalue=False,sliderlength=16,
                         highlightthickness=0,bg=CARD,fg=INK,troughcolor=KEY,activebackground=MINT,bd=0)
            scale.pack(fill='x',padx=10,pady=(6,12))
            self.vars.append(var)
            self.scales.append(scale)
            var.trace_add('write',lambda *args,j=i:self.slide(j))
        self.status=label(body,'Read the keyboard to begin.',SOFT,fill='x',pady=(9,4))
        self.status.configure(height=2,wraplength=745,width=1)
        foot=panel(body,fill='x',pady=(5,0))
        button(foot,'Backups',self.backups,side='left')
        self.revert=button(foot,'Discard changes',self.discard,side='left',padx=7)
        self.apply_btn=button(foot,'Apply',self.apply,True,side='right')
        self.apply_btn.configure(width=12)
        self.preview=button(foot,'Preview',lambda:self.summary(False),side='right',padx=7)
        self.counter=label(foot,'',SOFT,10,True,side='right',padx=8)
        self.updating=False
        self.render()

    def close(self):
        if self.busy:return
        if self.editable and self.changes() and not messagebox.askyesno(
                'Close Tuner','Discard unapplied changes?',default='no',parent=self.root):return
        self.root.destroy()

    def backups(self):
        try:
            self.folder.mkdir(parents=True,exist_ok=True)
            os.startfile(str(self.folder))
        except OSError as e:messagebox.showerror('Backups',str(e),parent=self.root)

    @property
    def editable(self):
        return self.review is not None and self.review.complete and not self.busy

    def changes(self):
        if self.review is None:return []
        if not self.review.complete:
            slots={i for a,n in self.review.groups[self.review.done:] for i in range(a,a+n)}
            return [k for k in KEYS if SLOT[k] in slots]
        old=decode(self.review.target)
        return [k for k in KEYS if old[k]!=self.draft[k]]

    def select(self,keys):
        if not self.editable:return
        self.selected=set(keys)
        self.render()

    def pick(self,k):
        self.select({k} if len(self.selected)==61 else self.selected^{k})

    def mode(self):
        if not self.editable:return
        for k in self.selected:
            a,p,r=self.draft[k]
            self.draft[k]=(a,p or 25,r or 25) if self.rt.get()==1 else (a,0,0)
        self.render()

    def slide(self,i):
        if self.updating or not self.editable or not self.selected:return
        if i and self.rt.get()!=1:return
        for k in self.selected:
            v=list(self.draft[k])
            v[i]=self.vars[i].get()
            self.draft[k]=tuple(v)
        self.render()

    def render(self):
        self.updating=True
        try:self._paint()
        finally:self.updating=False

    def _paint(self):
        def enable(w,ok):w.configure(state='normal' if ok else 'disabled')
        changed=self.changes()
        edit=self.editable
        values=[self.draft[k] for k in KEYS if k in self.selected and k in self.draft]
        modes={bool(v[1]) for v in values}
        self.rt.set(-1 if len(modes)>1 else int(True in modes))
        for i,var in enumerate(self.vars):
            field={v[i] for v in values}
            shown='â€”' if not field else 'Mixed' if len(field)>1 else (
                f'{values[0][i]/100:.2f} mm' if values[0][i] else 'Off')
            if values and var.get()!=(values[0][i] or 25):var.set(values[0][i] or 25)
            self.captions[i].configure(text=shown)
            enable(self.scales[i],edit and values and (not i or self.rt.get()==1))
        self.mixed.configure(text='Mixed settings' if len(set(values))>1 else '')
        self.selection.configure(text=f'{len(self.selected)} of 61 keys selected')
        for w in self.editors:enable(w,edit)
        enable(self.load_btn,edit)
        enable(self.save_btn,edit and len(set(values))==1)
        enable(self.toggle,edit and values)
        enable(self.refresh_btn,not self.busy)
        for k,w in self.keys.items():
            color=MINT if k in self.selected else KEY
            text=BG if color==MINT else INK
            w.configure(bg=color,fg=text,disabledforeground=text,
                        highlightthickness=0,relief='sunken' if k in changed else 'flat')
            enable(w,edit)
        can_apply=bool(changed) and not self.busy and self.review is not None
        enable(self.apply_btn,can_apply)
        enable(self.preview,can_apply)
        enable(self.revert,edit and changed)
        self.counter.configure(text=f'{len(changed)} changed' if changed else '',fg=AMBER)
        if self.busy:return
        if self.review is None:
            self.badge.configure(text='Read needed',fg=SOFT)
        elif self.review.complete:
            self.badge.configure(text='Connected  Â·  1.02',fg=MINT)
            self.status.configure(text=('Apply saves all pending changes to onboard memory. Preview shows the exact keys.'
                if changed else 'No pending changes. Select keys and adjust the sliders to edit their settings.'),fg=SOFT)
        elif self.review.record:
            self.badge.configure(text='Recovery',fg=AMBER)
            self.status.configure(text=f'Interrupted save. {self.review.done} of {len(self.review.groups)} groups verified. '
                                  'Apply resumes the checked backup.',fg=AMBER)
        else:
            self.badge.configure(text='Factory settings',fg=AMBER)
            self.status.configure(text='Apply initializes all 61 keys at 2.00 mm with Rapid Trigger on at 0.25 mm both ways. '
                                  'Individual editing becomes available after verification.',fg=AMBER)

    def discard(self):
        if self.editable:
            self.draft=decode(self.review.target)
            self.render()

    def save_preset(self):
        if not self.editable or not self.selected:return
        keys=[k for k in KEYS if k in self.selected]
        values={self.draft[k] for k in keys}
        if len(values)!=1:return
        path=filedialog.asksaveasfilename(parent=self.root,defaultextension='.json',
                                            filetypes=[('RT60 preset','*.json')])
        if not path:return
        try:
            p=Path(path).resolve()
            require(not p.is_relative_to(self.folder.resolve()),'Choose a folder outside the keyboard backups.')
            p.write_text(json.dumps(dict(model='GK10RT60',keys=keys,travel=values.pop()),indent=2),encoding='utf8')
        except (OSError,ValueError) as e:messagebox.showerror('Save preset',str(e),parent=self.root)

    def load_preset(self):
        if not self.editable:return
        path=filedialog.askopenfilename(parent=self.root,filetypes=[('RT60 preset','*.json')])
        if not path:return
        try:
            require(Path(path).stat().st_size<64000,'Preset is too large.')
            keys,values=preset(json.loads(Path(path).read_bytes()))
            self.draft.update(dict.fromkeys(keys,values))
            self.select(keys)
        except (OSError,ValueError,RecursionError) as e:messagebox.showerror('Load preset',str(e),parent=self.root)

    def refresh(self):
        if self.busy:return
        if self.editable and self.changes() and not messagebox.askyesno(
                'Read keyboard','Discard pending edits and read the keyboard again?',default='no',parent=self.root):return
        self.start()

    def summary(self,confirm):
        if self.busy or not self.review or not self.changes():return False
        target=encode(self.draft)
        if self.review.complete:
            groups,images=live.plan(self.review.target,target)
        else:
            groups,images=live.plan(self.review.before,self.review.target)
            groups=groups[self.review.done:]
        keys=self.changes()
        require(images[-1]==target and len(keys)==sum(n for _,n in groups),'Invalid preview.')
        lines=[f'{len(keys)} changed   Â·   {61-len(keys)} unchanged   Â·   {len(groups)} transfers']
        kinds={}
        for k in keys:kinds.setdefault(self.draft[k],[]).append(k)
        for value,group in kinds.items():
            lines.append(describe(value)+'\n'+('All 61 keys' if len(group)==61 else '  '.join(group)))
        if not confirm:
            win=tk.Toplevel(self.root)
            win.title('Preview   /   No keyboard writes')
            win.transient(self.root)
            win.configure(bg=BG)
            win.grab_set()
            label(win,'Pending changes',INK,15,True,anchor='w',padx=16,pady=12)
            box=tk.Text(win,bg=CARD,fg=INK,width=57,height=min(18,5+len(lines)*2),relief='flat',
                        padx=12,pady=12,wrap='word',font=('Segoe UI',10))
            scroll=ttk.Scrollbar(win,orient='vertical',command=box.yview)
            box.configure(yscrollcommand=scroll.set)
            button(win,'Close',win.destroy,side='bottom',pady=12)
            scroll.pack(side='right',fill='y',padx=(0,12))
            box.pack(side='left',padx=(12,0))
            box.insert('end','\n\n'.join(lines))
            box.configure(state='disabled')
            return False
        if len(kinds)>4:
            lines=lines[:1]+[f'{len(kinds)} different settings. Use Preview for the complete list.']
        title='Resume interrupted save?' if self.review.record and not self.review.complete else 'Apply to onboard memory?'
        return messagebox.askyesno(title,'\n\n'.join(lines)+
            '\n\nThis changes the physical keyboard. Keep it connected. If keys stop working a factory reset may be needed. '
            'The backup covers sensitivity and Rapid Trigger only.',default='no',icon='warning',parent=self.root)

    def apply(self):
        if self.summary(True):self.start(encode(self.draft))

    def start(self,target=None):
        if self.busy:return
        reviewed=self.review
        self.busy=True
        if target is not None:
            self.total=len(live.plan(reviewed.target,target)[0]) if reviewed.complete else len(reviewed.groups)
        self.render()
        self.badge.configure(text='Checkingâ€¦' if target is None else 'Applyingâ€¦',fg=AMBER)
        self.status.configure(text='Reading the full table twiceâ€¦' if target is None else
                              'Verifying memory and backup. Keep the keyboard connected.',fg=AMBER)
        def worker():
            try:
                if target is None:result=live.check(self.folder)
                else:
                    result=live.save(self.folder,reviewed,lambda n:self.queue.put(('step',n)),target)
                    require(result.complete and result.target==target,'Final profile did not match.')
                self.queue.put(('read' if target is None else 'applied',result))
            except Exception as exc:self.queue.put(('error',str(exc) or type(exc).__name__))
        threading.Thread(target=worker,daemon=False).start()
        self.root.after(40,self.poll)

    def poll(self):
        while True:
            try:kind,result=self.queue.get_nowait()
            except queue.Empty:
                self.root.after(40,self.poll)
                return
            if kind=='step':
                self.status.configure(text=f'{result} / {self.total} groups verified. Keep the keyboard connected.')
                continue
            self.busy=False
            if kind=='error':
                self.review=None
                self.draft={}
                self.render()
                self.status.configure(text=result+' Use Read keyboard to check recovery.',fg=RED)
                return
            self.review=result
            self.draft=decode(result.target)
            if not result.complete:self.selected=set(self.changes())
            self.render()
            if kind=='applied':
                self.status.configure(text='Saved to keyboard. All 61 records verified. All 67 unused slots preserved.',fg=MINT)
            return


def main():
    root=tk.Tk()
    root.withdraw()
    if sys.platform=='win32':
        root.tk.call('tk','scaling',min(float(root.tk.call('tk','scaling')),
                     root.winfo_screenwidth()/740,root.winfo_screenheight()/480))
    if '--self-test' in sys.argv:
        from smoke import smoke
        with tempfile.TemporaryDirectory() as tmp:smoke(root,Path(tmp),App)
        root.destroy()
        return
    folder=Path(os.environ['LOCALAPPDATA'])/'RT60 Tuner'
    try:
        with exclusive(folder/'Simulator-v2'):
            app=App(root,folder/'Keyboard-v1')
            root.deiconify()
            root.after(100,app.refresh)
            root.mainloop()
    except (Blocked,OSError) as e:
        messagebox.showerror('RT60 Tuner','Close earlier Tuner windows before opening 2.2.\n'+str(e),parent=root)
        root.destroy()


if __name__=='__main__':main()
