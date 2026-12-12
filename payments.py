import ctypes as c, hashlib, sqlite3, os, time, re, subprocess, threading
from urllib.parse import urlsplit,parse_qs
from pathlib import Path
DB=Path(__file__).with_name('payments.sqlite')
class Blob(c.Structure):
    _fields_=[('size',c.c_uint32),('data',c.c_void_p)]
def crypt(raw,decode=False):
    buf=c.create_string_buffer(raw)
    source=Blob(len(raw),c.addressof(buf))
    out=Blob()
    method=c.windll.crypt32.CryptUnprotectData if decode else c.windll.crypt32.CryptProtectData
    if not method(c.byref(source),None,None,None,None,1,c.byref(out)):raise c.WinError()
    try:return c.string_at(out.data,out.size)
    finally:c.windll.kernel32.LocalFree(c.c_void_p(out.data))
def connect():
    db=sqlite3.connect(DB,timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS links (hash TEXT PRIMARY KEY,owner TEXT,kind TEXT,stamp TEXT,secret BLOB)')
    db.execute('CREATE TABLE IF NOT EXISTS satim_alerts (owner TEXT PRIMARY KEY)')
    return db
def save(obj):
    raw=obj['url']
    u=urlsplit(raw)
    pair=(u.netloc,u.path)
    kind,key={
        ('payments.vfsglobal.dz','/PG-Component/Payment/PayRequest'):('PayRequest','payLoad'),
        ('cib.satim.dz','/payment/epg/merchants/merchantsatim/payment.html'):('SATIM','mdOrder')
    }[pair]
    token=parse_qs(u.query,keep_blank_values=True)[key][0]
    if u.scheme!='https' or not token.strip():raise ValueError()
    cid=obj['client']
    if not re.fullmatch('[a-f0-9-]{36}',cid):raise ValueError()
    pid=str(obj['owner'].get('pid',''))[:40]
    owner=pid or cid
    name=str(obj['owner'].get('name','')).strip()[:90] or 'Profile '+owner[:12]
    digest=hashlib.sha256((kind+'|'+token).encode()).hexdigest()
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM links WHERE hash=?',(digest,)).fetchone():return None
        db.execute('INSERT INTO links VALUES (?,?,?,?,?)',(digest,owner,kind,time.strftime('%Y-%m-%d %H:%M:%S'),crypt(raw.encode())))
        first=0 if kind!="SATIM" else db.execute('INSERT OR IGNORE INTO satim_alerts VALUES (?)',(owner,)).rowcount
    return owner,name,kind,first
def announce(name):
    def speak():
        try:
            subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',
                '$voice=New-Object -ComObject SAPI.SpVoice; [void]$voice.Speak($env:VFS_NOTICE,16)'],
                env={**os.environ,'VFS_NOTICE':name},creationflags=subprocess.CREATE_NO_WINDOW,timeout=25)
        except Exception:pass
    threading.Thread(target=speak,daemon=True).start()
