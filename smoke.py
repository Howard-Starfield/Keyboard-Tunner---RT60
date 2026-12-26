"""Offline packaged window test. Never open a physical device."""
from tkinter import messagebox,filedialog
from pathlib import Path
import sys,time,json
import live
from rt60 import KEYS,decode,encode,FACTORY


def smoke(root,folder,app_class):
    original=live.check,live.save,messagebox.askyesno,filedialog.askopenfilename
    initial=live.Review('test',bytes(56),12,None)
    calls=[]
    def read(_):
        calls.append('read')
        return initial
    def apply(path,approved,progress,target):
        assert approved is initial and path==folder
        calls.append('apply')
        groups,states=live.plan(approved.target,target)
        assert groups==((34,1),(49,3))
        for i in range(len(groups)):progress(i+1)
        return live.Review('test',bytes(56),len(groups),'backup',False,approved.target,target)
    def wait():
        until=time.monotonic()+15
        while a.busy:
            assert time.monotonic()<until
            root.update()
            time.sleep(0.01)
        root.update_idletasks()
    try:
        live.check,live.save=read,apply
        a=app_class(root,folder)
        assert a.apply_btn['state']=='disabled' and not calls
        a.refresh_btn.invoke()
        wait()
        assert a.editable and len(a.selected)==61 and a.draft==decode(live.TARGET)
        assert a.apply_btn['state']=='disabled'
        assert a.apply_btn['text']=='Apply' and a.apply_btn.pack_info()['side']=='right'
        print('Window',root.winfo_reqwidth(),root.winfo_reqheight())
        a.keys['W'].invoke()
        assert a.selected=={'W'}
        a.scales[0].set(160)
        assert a.changes()==['W']
        a.scales[0].set(200)
        assert not a.changes() and a.apply_btn['state']=='disabled'
        a.select('WASD')
        a.toggle.invoke()
        a.scales[0].set(150)
        assert set(a.changes())==set('WASD') and a.draft['W']==(150,0,0)
        assert a.apply_btn['state']=='normal'
        a.preview.invoke()
        for w in root.winfo_children():
            if w.winfo_class()=='Toplevel':w.destroy()
        messagebox.askyesno=lambda *args,**kw:False
        a.apply_btn.invoke()
        assert calls==['read'] and not a.busy
        messagebox.askyesno=lambda *args,**kw:kw.get('default')=='no'
        a.apply_btn.invoke()
        wait()
        assert calls==['read','apply'] and a.editable and not a.changes()
        assert a.apply_btn['state']=='disabled' and a.review.complete
        assert '61 records verified' in a.status['text']
        a.select(KEYS)
        assert a.rt.get()==-1 and a.captions[0]['text']=='Mixed'
        a.scales[0].set(125)
        assert a.draft['W']==(125,0,0) and a.draft['J']==(125,25,25)
        a.revert.invoke()
        assert not a.changes()
        path=folder/'preset.json'
        path.write_text(json.dumps(dict(model='GK10RT60',keys=KEYS,travel=live.VALUES)))
        filedialog.askopenfilename=lambda **kw:str(path)
        a.load_btn.invoke()
        assert set(a.changes())==set('WASD')
        assert encode(a.draft)==live.TARGET
        a.discard()
        live.check=lambda _:live.Review('test',bytes(56),6,'pending')
        a.refresh_btn.invoke()
        wait()
        assert not a.editable and len(a.changes())==29 and a.apply_btn['state']=='normal'
        assert 'Interrupted' in a.status['text']
        live.check=lambda _:live.Review('test',bytes(56),0,None)
        a.refresh_btn.invoke()
        wait()
        assert not a.editable and len(a.changes())==61 and a.apply_btn['state']=='normal'
        assert 'hid' not in sys.modules
        print('Offline window checks passed')
    finally:
        live.check,live.save,messagebox.askyesno,filedialog.askopenfilename=original
