import sys, payments
from PyQt5.QtWidgets import QScrollArea,QFrame,QTabWidget
import os
import json
import time
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QCheckBox, QTextEdit, QGroupBox, QSpinBox, QComboBox
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject

APP_DIR = Path(__file__).resolve().parent
CONFIG_FILE = APP_DIR / "trigger_hunter_config.json"
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QGridLayout, QMessageBox
from urllib.parse import urlsplit,parse_qs
import re
CONFIG_FILE=APP_DIR/'schedules.json'
groups=['SEARCH','BOOKING']
defaults={g:dict(hunter=True,trigger=True,go=[18,48],login=[20,50],times=[0,25,30,55]) for g in groups}
settings=json.loads(CONFIG_FILE.read_text()) if CONFIG_FILE.exists() else defaults
for cfg in settings.values():cfg.setdefault('helper',True)
version=str(time.time_ns())
condition=threading.Condition()
clients={}
retry_on=threading.Event()
retry_on.set()
class Signals(QObject):
    log=pyqtSignal(str)
    payment=pyqtSignal(object)
    profile=pyqtSignal(str,dict)
signals=Signals()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        url=urlsplit(self.path)
        if url.path=='/retry-enabled':
            self.send_response(200)
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            self.wfile.write(b'1' if retry_on.is_set() else b'0')
            return
        if url.path!='/settings':return self.send_error(404)
        q=parse_qs(url.query)
        with condition:
            clients[q.get('cid',[''])[0][:40]]=time.monotonic()
            condition.wait_for(lambda:q.get('v',[''])[0]!=version,20)
            data=json.dumps(dict(v=version,groups=settings)).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        try:self.wfile.write(data)
        except OSError:pass
    def do_POST(self):
        if self.path=='/payment':
            try:
                n=int(self.headers['Content-Length'])
                if not 0<n<=131072 or self.headers.get_content_type()!='application/json':raise ValueError()
                entry=payments.save(json.loads(self.rfile.read(n)))
                if entry:signals.payment.emit(entry)
            except Exception:
                signals.log.emit('Payment link not saved. Check Windows protection and folder permissions.')
                return self.send_error(400)
            self.send_response(204)
            return self.end_headers()
        if self.path!='/event' or self.headers.get_content_type()!='application/json':return self.send_error(400)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<=1048576:raise ValueError
            obj=json.loads(self.rfile.read(n))
            if 'profile' in obj:signals.profile.emit(obj['client'],obj['profile'])
            else:signals.log.emit(str(obj['msg'])[:300])
        except Exception:return self.send_error(400)
        self.send_response(204)
        self.end_headers()
class Server(ThreadingHTTPServer):
    request_queue_size=64
class Panel(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Hunter & Trigger 3.2.2   /   ITA')
        self.resize(1300,790)
        self.setStyleSheet('QWidget{background:#101928;color:#e5edf7;font:14px Segoe UI} QLineEdit,QTextEdit{background:#19283c;padding:7px;border:1px solid #364966} QPushButton{background:#1263ae;padding:10px;border-radius:5px} QLabel{color:#71dfce}')
        box=QVBoxLayout(self)
        self.status=QLabel()
        top=QHBoxLayout();box.addLayout(top)
        top.addWidget(self.status,1)
        self.retry=QCheckBox('PayRequest   •   Retry OOPS (15 s)')
        self.retry.setChecked(True)
        self.retry.toggled.connect(lambda on:retry_on.set() if on else retry_on.clear())
        top.addWidget(self.retry)
        grid=QGridLayout()
        schedule=QWidget();sl=QVBoxLayout(schedule);sl.addLayout(grid)
        for i,h in enumerate(['Profile','Hunter','Fixed Go / min','Login / min','Trigger','Trigger / min','Next']):
            grid.addWidget(QLabel(h),0,i)
        grid.addWidget(QLabel('Helper < 05:00'),0,7)
        self.rows={}
        for i,g in enumerate(groups,1):
            grid.addWidget(QLabel(g),i,0)
            row=self.rows[g]={}
            for j,k in enumerate(['hunter','go','login','trigger','times'],1):
                val=settings[g][k]
                if isinstance(val,bool):
                    w=QCheckBox()
                    w.setChecked(val)
                else:w=QLineEdit(','.join(f'{x:02}' for x in val))
                row[k]=w
                grid.addWidget(w,i,j)
            row['next']=QLabel()
            grid.addWidget(row['next'],i,6)
            row['helper']=QCheckBox()
            row['helper'].setChecked(settings[g]['helper'])
            row['go'].setDisabled(row['helper'].isChecked())
            row['helper'].toggled.connect(row['go'].setDisabled)
            grid.addWidget(row['helper'],i,7)
        sl.addWidget(QLabel('Helper uses the remaining session time. Disable it to use fixed Go minutes. Login times stay unchanged.'))
        bar=QHBoxLayout()
        sl.addLayout(bar);sl.addStretch()
        for title,fn in [('Apply schedules',self.apply),('Pause both groups',self.pause)]:
            b=QPushButton(title)
            b.clicked.connect(fn)
            bar.addWidget(b)
        self.profiles={}
        self.path=APP_DIR/'profile_labels.json'
        self.labels=json.loads(self.path.read_text(encoding='utf8')) if self.path.exists() else {}
        self.table=t=QTableWidget(0,10)
        t.setHorizontalHeaderLabels(['Profile ID','Name','Visa / Appointment','Appt ID','Group','Next','Connection','Killer stage','Killer error','Log time'])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for col,width in [(0,82),(3,65),(4,92),(5,58),(6,98),(7,165),(8,160),(9,88)]:
            t.horizontalHeader().setSectionResizeMode(col,QHeaderView.Fixed)
            t.setColumnWidth(col,width)
        t.setStyleSheet('QHeaderView::section{background:#1c3752;color:#c5edff;padding:7px} QTableWidget{gridline-color:#263d54}')
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.itemChanged.connect(self.edit_label)
        t.cellDoubleClicked.connect(self.killer_detail)
        signals.profile.connect(self.profile)
        self.notice=QLabel()
        self.notice.setTextFormat(Qt.PlainText)
        self.notice.setStyleSheet('background:#14594f;color:white;padding:9px;font-weight:bold')
        self.notice.hide()
        box.addWidget(self.notice)
        self.views=QTabWidget()
        self.views.setStyleSheet('QTabBar::tab{background:#1b2b46;color:#c7d5ed;padding:10px 23px}QTabBar::tab:selected{background:#295edf;color:white}QTabWidget::pane{border:none}')
        box.addWidget(self.views,5)
        dash=QWidget();self.views.addTab(dash,'Profiles')
        db=QVBoxLayout(dash)
        tools=QHBoxLayout();db.addLayout(tools)
        self.filters=[]
        for title in ['All','Online','Search','Booking','Issues']:
            b=QPushButton(title);b.title=title;b.setCheckable(True);b.setAutoExclusive(True)
            b.setStyleSheet('QPushButton{background:#1d304d;color:#ccdafa;padding:8px 15px} QPushButton:checked{background:#295edf;color:white}')
            self.filters.append(b);tools.addWidget(b);b.clicked.connect(self.refresh)
        self.filters[0].setChecked(True)
        self.search=QLineEdit();self.search.setPlaceholderText('Find a profile or visa');tools.addWidget(self.search)
        self.search.textChanged.connect(self.refresh)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet('QScrollArea{border:none}')
        body=QWidget();self.cards=QGridLayout(body);self.cards.setAlignment(Qt.AlignTop);self.cards.setSpacing(12)
        self.lastCards=None;self.scroll.setWidget(body);db.addWidget(self.scroll)
        self.views.addTab(t,'Table')
        self.payTab=QTableWidget(0,5)
        self.payTab.setHorizontalHeaderLabels(['Profile ID','Payment stage','Saved at','Link','Alert'])
        self.payTab.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.payTab.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.payTab.verticalHeader().setDefaultSectionSize(44)
        self.views.addTab(self.payTab,'Payments')
        self.views.addTab(schedule,'Schedules')
        self.refresh_pay()
        signals.payment.connect(self.payment)

        self.log=QTextEdit()
        self.log.setReadOnly(True)
        self.log.document().setMaximumBlockCount(400)
        self.views.addTab(self.log,"Logs")
        signals.log.connect(self.write)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.tick()
    def show_cards(self):
        self.views.setCurrentIndex(0)
        self.refresh()
    def render(self,rows):
        counts=[len(rows),sum(x[6]=='Online' for x in rows),sum(x[4]=='SEARCH' for x in rows),sum(x[4]=='BOOKING' for x in rows),sum(x[8]!='—' for x in rows)]
        for b,count in zip(self.filters,counts):b.setText(b.title+'   '+str(count))
        idx=self.filters.index(next(b for b in self.filters if b.isChecked()))
        rows=[x for x in rows if [True,x[6]=='Online',x[4]=='SEARCH',x[4]=='BOOKING',x[8]!='—'][idx] and self.search.text().lower() in ' '.join(x).lower()]
        cols=max(1,min(6,self.scroll.viewport().width()//281))
        key=(cols,str(rows))
        if key==self.lastCards:return
        self.lastCards=key
        grid=self.cards
        while grid.count():
            w=grid.takeAt(0).widget()
            if w:w.hide();w.deleteLater()
        for i,v in enumerate(rows):
            pid,name,visa,aid,g,nxt,state,phase,issue,stamp=v
            color='#6be1bd' if state=='Online' else '#a1acc2'
            card=QFrame()
            card.setStyleSheet('QFrame{background:#192844;border-radius:10px} QLabel{background:transparent;border:none}')
            lay=QVBoxLayout(card);lay.setContentsMargins(14,12,14,12);lay.setSpacing(7)
            def line(left,right='',lc='#f3f7ff',rc='#a7bbd8',bold=False):
                h=QHBoxLayout()
                for j,(value,col) in enumerate([(left,lc),(right,rc)]):
                    label=QLabel()
                    label.setTextFormat(Qt.PlainText)
                    label.setStyleSheet('color:'+col+';font-size:'+('15px;font-weight:600' if bold else '13px'))
                    label.setToolTip(value)
                    label.setText(label.fontMetrics().elidedText(value,Qt.ElideRight,max(85,self.scroll.viewport().width()//cols-(149 if right else 70)) if not j else 85))
                    h.addWidget(label,1 if not j else 0)
                lay.addLayout(h)
            line(name or 'Profile '+pid,'#'+pid,'#ffffff','#96b1dc',True)
            line(visa or '—','','#b9cbe6')
            line(g,'● '+state,'#8eb5ff' if g=='SEARCH' else '#c4a2ff',color)
            if issue!='—' or phase.startswith('Killer • '):
                txt=issue if issue!='—' else phase[len('Killer • '):]
                details=QTextEdit()
                details.setReadOnly(True)
                details.setPlainText(txt)
                details.setStyleSheet('QTextEdit{background:#111e34;border:none;border-radius:4px;padding:4px;font-size:13px;color:'+('#ff9c99' if issue!='—' else '#bcd6ff')+'}')
                details.setFixedHeight(max(60,min(162,28+19*(len(txt)//31+txt.count(chr(10))+1))))
                lay.addWidget(details)
            else:line(phase,stamp,'#8cdece')
            line('Next trigger',nxt,'#9bafd1','#ffffff')
            grid.addWidget(card,i//cols,i%cols)
        if not rows:grid.addWidget(QLabel('No matching profiles'),0,0)
    def payment(self,entry):
        owner,name,kind,first=entry
        for client,profile in self.profiles.items():
            if owner==profile.get('pid') or owner==client:
                label=self.labels.get(client,{})
                if label.get('pid')==profile.get('pid') and label.get('name'):name=label['name']
                elif profile.get('name'):name=profile['name']
                break
        self.refresh_pay()
        if first:
            self.notice.setText('Payment   •   '+name+'   /   '+kind)
            self.notice.show()
            QApplication.beep()
            QApplication.alert(self,8000)
            payments.announce(name)
    def refresh_pay(self):
        with payments.connect() as db:
            rows=db.execute('SELECT owner,kind,stamp,hash FROM links ORDER BY rowid DESC').fetchall()
        self.payTab.setRowCount(len(rows))
        self.views.setTabText(2,'Payments   '+str(len(rows)))
        for i,(owner,kind,stamp,key) in enumerate(rows):
            for j,v in enumerate([owner,kind,stamp]):
                self.payTab.setItem(i,j,QTableWidgetItem(v))
            for j,title,fn in [(3,'Copy link',lambda _,k=key:self.copy_link(k)),(4,'Re-arm profile',lambda _,o=owner:self.rearm(o))]:
                b=QPushButton(title);b.clicked.connect(fn);self.payTab.setCellWidget(i,j,b)
    def copy_link(self,key):
        try:
            with payments.connect() as db:raw=db.execute('SELECT secret FROM links WHERE hash=?',(key,)).fetchone()[0]
            QApplication.clipboard().setText(payments.crypt(raw,True).decode())
            self.write('Link copied')
        except Exception:self.write('Cannot decrypt payment link with this Windows account')
    def rearm(self,owner):
        with payments.connect() as db:db.execute('DELETE FROM satim_alerts WHERE owner=?',(owner,))
        self.notice.hide()
        self.write('Next new SATIM order will alert for profile '+owner)
    def killer_detail(self,i,j):
        if j not in (7,8):return
        value=self.table.item(i,j).text()
        if not value or value=='—':return
        from PyQt5.QtWidgets import QDialog
        win=QDialog(self)
        win.setWindowTitle('Killer  /  '+self.table.item(i,1).text())
        win.resize(640,300)
        layout=QVBoxLayout(win)
        field=QTextEdit()
        field.setReadOnly(True)
        field.setPlainText(value)
        layout.addWidget(field)
        copy=QPushButton('Copy')
        copy.clicked.connect(lambda:QApplication.clipboard().setText(value))
        layout.addWidget(copy)
        win.exec_()
    def profile(self,cid,p):
        if p.get('group') not in groups or not re.fullmatch('[a-f0-9-]{36}',cid):return
        row=self.profiles.setdefault(cid,{})
        if p.get('pid') and p['pid']!=row.get('pid'):row.clear()
        if p.get('aid') and p['aid']!=row.get('aid'):row.pop('visa',None)
        previous=row.get('error','')
        source=p.get('source') or 'Update extension and refresh VFS'
        diagnostic=str(p.get('bridge','old'))+' / '+source
        if diagnostic!=row.get('diagnostic'):
            self.write('Killer  /  '+str(p.get('pid') or cid[:8])+'  /  '+diagnostic)
            row['diagnostic']=diagnostic
        row['phase']=str(p.get('phase',''))
        row['stamp']=str(p.get('stamp',''))
        if p.get('lastEntry'):row['phase']='Killer • '+str(p['lastEntry'])
        issue=str(p.get('error',''))
        if issue or row['phase'] not in ('No log','Waiting','Killer: Alt + click') or p.get('run'):
            row['error']=issue
        for k in ('name','visa','group','pid','aid'):
            val=str(p.get(k,'')).strip()[:70]
            if val:row[k]=val
        if issue and issue!=previous:
            who=row.get('name') or row.get('pid') or cid[:8]
            self.write('Killer  /  '+who+'\n'+issue)
        self.refresh()
    def refresh(self):
        with condition:active=set(clients)
        t=self.table
        ids=sorted(active|self.profiles.keys()|self.labels.keys(),key=lambda x:(x not in active,x))
        if t.state()==QAbstractItemView.EditingState:return
        t.blockSignals(True)
        t.setRowCount(len(ids))
        display=[]
        for i,cid in enumerate(ids):
            row=self.profiles.get(cid,{})
            group=row.get('group','')
            labels=self.labels.get(cid,{})
            if labels.get('pid')!=row.get('pid'):labels={}
            values=[row.get('pid','—'),labels.get('name') or row.get('name',''),labels.get('visa') or row.get('visa',''),row.get('aid','—'),group,
                    self.rows[group]['next'].text() if group and cid in active else '—','Online' if cid in active else 'Offline',
                    row.get('phase') or '—',row.get('error') or '—',row.get('stamp') or '—']
            display.append(values)
            for j,value in enumerate(values):
                item=t.item(i,j)
                if not item:
                    item=QTableWidgetItem()
                    if j not in (1,2):item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    t.setItem(i,j,item)
                item.setData(Qt.UserRole,cid)
                if item.text()!=value:item.setText(value)
                if j in (7,8):
                    item.setForeground(QColor('#ff818e' if (j==8 and value!='—') or value in ('Applicant failed','Error','No slots') else '#e1ebfa'))
                if j in (4,6):item.setForeground(QColor('#6ee7be' if value in ('Online','BOOKING') else '#84baff' if value=='SEARCH' else '#f6bc81'))
        t.blockSignals(False)
        self.render(display)
    def edit_label(self,item):
        if item.column() not in (1,2):return
        cid=item.data(Qt.UserRole)
        pid=self.profiles.get(cid,{}).get('pid')
        if self.labels.get(cid,{}).get('pid')!=pid:self.labels[cid]={'pid':pid}
        self.labels.setdefault(cid,{})[['name','visa'][item.column()-1]]=item.text().strip()[:70]
        try:
            tmp=self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(self.labels,ensure_ascii=False),encoding='utf8')
            tmp.replace(self.path)
        except OSError as e:self.write(str(e))
    def write(self,msg):
        from PyQt5.QtGui import QTextCursor
        self.log.moveCursor(QTextCursor.End)
        self.log.insertPlainText(time.strftime('%H:%M:%S  ')+msg+'\n')
    def pause(self):
        self.retry.setChecked(False)
        for row in self.rows.values():
            for k in ['hunter','trigger']:row[k].setChecked(False)
        self.apply(True)
    def apply(self,paused=False):
        global settings,version
        data={}
        for g,row in self.rows.items():
            d=data[g]={k:row[k].isChecked() for k in ['hunter','trigger','helper']}
            for k in ['go','login','times']:
                raw=row[k].text().strip()
                if paused:d[k]=settings[g][k];continue
                if not re.fullmatch(r'[0-5]?\d(\s*,\s*[0-5]?\d)*',raw):
                    return QMessageBox.warning(self,g,'Enter minutes 00–59 separated by commas.')
                d[k]=sorted(set(map(int,raw.split(','))))
                if k=='times' and not set(d[k])<={0,25,30,55}:
                    return QMessageBox.warning(self,g,'ITA Trigger options: 00,25,30,55')
        tmp=CONFIG_FILE.with_suffix('.tmp')
        try:
            tmp.write_text(json.dumps(data,indent=2))
            tmp.replace(CONFIG_FILE)
        except OSError as e:return QMessageBox.warning(self,'Save',str(e))
        with condition:
            settings=data
            version=str(time.time_ns())
            condition.notify_all()
        self.write('Schedules updated')
        self.tick()
    def tick(self):
        with condition:
            for cid,t in list(clients.items()):
                if time.monotonic()-t>45:del clients[cid]
            self.status.setText('HUNTER   /   TRIGGER      3.2.2      •      '+time.strftime('%H:%M:%S')+f'      •      {len(clients)} connected in 45s')
        now=time.localtime()
        for g,row in self.rows.items():
            d=settings[g]
            m=min(d['times'],key=lambda x:(x-now.tm_min)%60 or 60)
            row['next'].setText(f'{(now.tm_hour+(m<=now.tm_min))%24:02}:{m:02}' if d['trigger'] else 'OFF')
        self.refresh()
if __name__=='__main__':
    app=QApplication(sys.argv)
    try:server=Server(('127.0.0.1',8765),Handler)
    except OSError as e:
        QMessageBox.critical(None,'Port 8765',str(e))
        sys.exit(1)
    panel=Panel()
    panel.show()
    threading.Thread(target=server.serve_forever,daemon=True).start()
    sys.exit(app.exec_())
