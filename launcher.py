import sys, payments, json, time, threading, re
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs

from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject, QByteArray
from PyQt5.QtGui import QColor, QFont, QTextCursor, QPalette, QKeySequence
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QLineEdit, QCheckBox, QTextEdit, QComboBox,
    QScrollArea, QFrame, QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox, QDialog, QStackedWidget, QButtonGroup,
    QSizePolicy, QMenu, QFormLayout, QShortcut
)

APP_DIR = Path(__file__).resolve().parent
CONFIG_FILE = APP_DIR / 'schedules.json'
LABELS_FILE = APP_DIR / 'profile_labels.json'
UI_FILE = APP_DIR / 'ui_state.json'
groups = ['SEARCH', 'BOOKING']
defaults = {g: dict(hunter=True, trigger=True, go=[18, 48], login=[20, 50], times=[0, 25, 30, 55]) for g in groups}
settings = json.loads(CONFIG_FILE.read_text()) if CONFIG_FILE.exists() else defaults
for cfg in settings.values():
    cfg.setdefault('helper', True)
version = str(time.time_ns())
condition = threading.Condition()
clients = {}
retry_on = threading.Event()
retry_on.set()

PAGE = 60
TITLE = 'Hunter & Trigger 3.2.2   /   ITA'


class Signals(QObject):
    log = pyqtSignal(str)
    payment = pyqtSignal(object)
    profile = pyqtSignal(str, dict)


signals = Signals()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/retry-enabled':
            self.send_response(200)
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(b'1' if retry_on.is_set() else b'0')
            return
        if url.path != '/settings':
            return self.send_error(404)
        q = parse_qs(url.query)
        with condition:
            clients[q.get('cid', [''])[0][:40]] = time.monotonic()
            condition.wait_for(lambda: q.get('v', [''])[0] != version, 20)
            data = json.dumps(dict(v=version, groups=settings)).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def do_POST(self):
        if self.path == '/payment':
            try:
                n = int(self.headers['Content-Length'])
                if not 0 < n <= 131072 or self.headers.get_content_type() != 'application/json':
                    raise ValueError()
                entry = payments.save(json.loads(self.rfile.read(n)))
                if entry:
                    signals.payment.emit(entry)
            except Exception:
                signals.log.emit('Payment link not saved. Check Windows protection and folder permissions.')
                return self.send_error(400)
            self.send_response(204)
            return self.end_headers()
        if self.path != '/event' or self.headers.get_content_type() != 'application/json':
            return self.send_error(400)
        try:
            n = int(self.headers['Content-Length'])
            if not 0 < n <= 1048576:
                raise ValueError
            obj = json.loads(self.rfile.read(n))
            if 'profile' in obj:
                signals.profile.emit(obj['client'], obj['profile'])
            else:
                signals.log.emit(str(obj['msg'])[:300])
        except Exception:
            return self.send_error(400)
        self.send_response(204)
        self.end_headers()


class Server(ThreadingHTTPServer):
    request_queue_size = 64


# ----------------------------- UI helpers -----------------------------

QSS = """
QWidget { color:#e6edf9; font-family:"Segoe UI"; font-size:13px; }
QWidget#root { background:#0a1120; }
QFrame#header { background:#0e182b; border-bottom:1px solid #1c2c49; }
QLabel#title { font-size:20px; font-weight:700; color:#f4f8ff; }
QLabel#subtitle { color:#7f94b6; font-size:12px; }
QLabel#statusPill { border-radius:11px; padding:4px 12px; font-weight:600; font-size:12px; }
QLabel#clock { color:#8fa5c8; font-family:Consolas; font-size:12px; }
QLabel#sectionTitle { font-size:15px; font-weight:600; color:#f0f5ff; }
QLabel#muted { color:#8ba0c2; font-size:12px; }
QLabel#notice { background:#0f3d33; color:#d8fff3; border:1px solid #1d6b59;
  border-radius:8px; padding:10px 14px; font-weight:600; }
QLabel#cardTitle { font-size:15px; font-weight:600; color:#f4f8ff; }
QLabel#cardMeta { color:#8ea5c9; font-family:Consolas; font-size:11px; }
QLabel#cardVisa { color:#c7d6ee; font-size:13px; }
QLabel#cardPhase { font-size:13px; font-weight:600; }
QLabel#cardFoot { color:#8fa5c8; font-size:11px; }
QLabel#emptyTitle { font-size:18px; font-weight:700; color:#dce8fa; }
QLabel#emptyText { color:#8ba0c2; font-size:13px; }
QLabel#emptyIcon { color:#29456f; font-size:46px; }
QFrame#profileCard { background:#111d33; border:1px solid #213556; border-radius:12px; }
QFrame#profileCard:hover { background:#14233d; border:1px solid #3a6cc4; }
QFrame#panel { background:#0f1a2e; border:1px solid #203354; border-radius:12px; }
QFrame#segments { background:#0d1728; border:1px solid #22375a; border-radius:9px; }
QPushButton { background:#17263f; color:#dbe7fb; border:1px solid #2a3f63;
  border-radius:7px; padding:7px 14px; font-weight:600; }
QPushButton:hover { background:#1e3152; border-color:#3b6fd8; }
QPushButton:pressed { background:#16233a; }
QPushButton:disabled { color:#5c6f8d; border-color:#1f2f4a; background:#101a2b; }
QPushButton#primary { background:#2e6ee8; border-color:#2e6ee8; color:#ffffff; }
QPushButton#primary:hover { background:#3d7cf2; }
QPushButton#danger { background:#5b2130; border-color:#7d2b3e; color:#ffd9e0; }
QPushButton#danger:hover { background:#6e2839; }
QPushButton#chip { background:#101b2e; color:#93a9ca; border:1px solid #203354;
  border-radius:15px; padding:6px 14px; font-weight:600; }
QPushButton#chip:hover { color:#e6eefc; border-color:#34547f; background:#14233b; }
QPushButton#chip:checked { background:#1e4180; color:#ffffff; border-color:#3f74db; }
QPushButton#seg { background:transparent; border:none; border-radius:6px; padding:6px 12px;
  color:#8fa3c4; font-weight:600; }
QPushButton#seg:hover { color:#dbe7fb; background:#16243c; }
QPushButton#seg:checked { background:#23508f; color:#ffffff; }
QPushButton#iconBtn { padding:5px 9px; border-radius:6px; font-weight:700; }
QLineEdit, QComboBox, QSpinBox { background:#0d182a; border:1px solid #24395c;
  border-radius:7px; padding:6px 10px; selection-background-color:#2e6ee8; min-height:18px; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border-color:#3f74db; }
QLineEdit:disabled, QComboBox:disabled { color:#5c6f8d; background:#0b1424; }
QComboBox::drop-down { border:none; width:20px; }
QComboBox QAbstractItemView { background:#101d32; border:1px solid #2a3f63;
  selection-background-color:#23508f; outline:none; }
QCheckBox { color:#c6d5ec; spacing:8px; }
QCheckBox::indicator { width:16px; height:16px; border-radius:4px;
  border:1px solid #38527b; background:#0d182a; }
QCheckBox::indicator:hover { border-color:#3f74db; }
QCheckBox::indicator:checked { background:#2e6ee8; border-color:#2e6ee8; }
QTabWidget::pane { border:none; }
QTabBar::tab { background:transparent; color:#8ba0c2; padding:8px 16px;
  margin-right:4px; border-radius:8px; font-weight:600; }
QTabBar::tab:hover { background:#14233b; color:#dbe7fb; }
QTabBar::tab:selected { background:#1c3a6b; color:#ffffff; }
QScrollArea { border:none; background:transparent; }
QScrollArea > QWidget > QWidget { background:transparent; }
QScrollBar:vertical { background:transparent; width:10px; margin:2px; }
QScrollBar::handle:vertical { background:#2a4164; border-radius:5px; min-height:32px; }
QScrollBar::handle:vertical:hover { background:#3a5a8c; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:transparent; }
QScrollBar:horizontal { background:transparent; height:10px; margin:2px; }
QScrollBar::handle:horizontal { background:#2a4164; border-radius:5px; min-width:32px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; }
QTableWidget { background:#0d1728; alternate-background-color:#101c30;
  gridline-color:#1a2b46; border:1px solid #203354; border-radius:10px;
  selection-background-color:#1e4180; selection-color:#ffffff; }
QTableWidget::item { padding:5px 7px; border:none; }
QTableWidget::item:selected { background:#1e4180; }
QHeaderView::section { background:#122039; color:#9db4d8; padding:8px 7px;
  border:none; border-right:1px solid #1a2b46; border-bottom:1px solid #203354;
  font-weight:600; }
QTextEdit { background:#0b1626; border:1px solid #203354; border-radius:8px;
  padding:6px; selection-background-color:#2e6ee8; }
QDialog { background:#0d1728; }
QMessageBox { background:#0d1728; }
QMessageBox QLabel { color:#e6edf9; }
QToolTip { background:#16263f; color:#e6edf9; border:1px solid #35507c; padding:5px; }
QMenu { background:#101d32; border:1px solid #2a3f63; padding:5px; }
QMenu::item { padding:6px 18px; border-radius:5px; }
QMenu::item:selected { background:#23508f; }
"""

FILTERS = [
    ('all', 'All'), ('online', 'Online'), ('search', 'Search'),
    ('booking', 'Booking'), ('issues', 'Issues'), ('offline', 'Offline'),
]
SORTS = [
    ('status', 'Status - online first'), ('name', 'Name A-Z'), ('pid', 'Profile ID'),
    ('visa', 'Visa / appointment'), ('aid', 'Appointment ID'), ('group', 'Group'),
    ('next', 'Next trigger'), ('phase', 'Killer stage'), ('error', 'Killer error'),
    ('stamp', 'Log time'), ('seen', 'Last seen'), ('issues', 'Issues first'),
]
COLUMN_SORT = {0: 'pid', 1: 'name', 2: 'visa', 3: 'aid', 4: 'group', 5: 'status',
               6: 'next', 7: 'phase', 8: 'error', 9: 'stamp', 10: 'seen'}


def elide(widget, text, width):
    text = str(text)
    return widget.fontMetrics().elidedText(text, Qt.ElideRight, max(20, int(width)))


def rel_age(seconds):
    if seconds is None:
        return '—'
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f'{seconds}s ago'
    if seconds < 3600:
        return f'{seconds // 60}m ago'
    return f'{seconds // 3600}h ago'


def make_pill(text, fg, bg):
    lab = QLabel(text)
    lab.setAlignment(Qt.AlignCenter)
    lab.setStyleSheet(f'background:{bg};color:{fg};border-radius:9px;'
                      'padding:2px 9px;font-weight:700;font-size:11px;')
    return lab


def phase_color(row):
    if row['error']:
        return '#ff8294'
    p = row['phase']
    if p in ('Applicant failed', 'Error', 'No slots'):
        return '#ffb454'
    if p.startswith('Killer'):
        return '#b9a4ff'
    if p in ('Searching', 'Waiting', 'Passport uploaded', 'Uploading passport',
             'Creating applicant', 'Applicant created'):
        return '#5fe0c0'
    return '#a9bcd9'


class ProfileCard(QFrame):
    clicked = pyqtSignal(str)

    def __init__(self, cid):
        super().__init__()
        self.cid = cid
        self.setObjectName('profileCard')
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.LeftButton and self.rect().contains(ev.pos()):
            self.clicked.emit(self.cid)
        super().mouseReleaseEvent(ev)


def load_ui():
    try:
        return json.loads(UI_FILE.read_text(encoding='utf8'))
    except Exception:
        return {}


class Panel(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName('root')
        self.setWindowTitle(TITLE)
        self.resize(1360, 840)
        self.setMinimumSize(980, 620)
        self.ui = load_ui()
        if not isinstance(self.ui, dict):
            self.ui = {}
        self.profiles = {}
        self.last_seen = {}
        self.rows_by_cid = {}
        self.all_rows = []
        self.visible_rows = []
        self.filter_key = self.ui.get('filter', 'all') if self.ui.get('filter') in dict(FILTERS) else 'all'
        self.view_mode = self.ui.get('view', 'cards') if self.ui.get('view') in ('cards', 'table') else 'cards'
        self.sort_key = self.ui.get('sort_key', 'status') if self.ui.get('sort_key') in dict(SORTS) else 'status'
        self.sort_desc = bool(self.ui.get('sort_desc', False))
        self.page_size = PAGE
        self.card_cache = {}
        self.card_order = []
        self.card_cols = 0
        self.card_width = 280
        self._syncing_sort = False
        self._updating = False
        self._more_btn = None

        self.path = LABELS_FILE
        try:
            self.labels = json.loads(self.path.read_text(encoding='utf8')) if self.path.exists() else {}
            if not isinstance(self.labels, dict):
                self.labels = {}
            self.labels = {k: v for k, v in self.labels.items() if isinstance(v, dict)}
        except Exception:
            self.labels = {}

        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        box.addWidget(self.build_header())

        self.notice = QLabel()
        self.notice.setObjectName('notice')
        self.notice.setTextFormat(Qt.PlainText)
        self.notice.hide()

        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(16, 0, 16, 12)
        cl.setSpacing(10)
        box.addWidget(content, 1)
        cl.addWidget(self.notice)

        self.views = QTabWidget()
        self.views.setDocumentMode(True)
        cl.addWidget(self.views, 1)

        self.views.addTab(self.build_profiles_page(), 'Profiles')
        self.views.addTab(self.build_payments_page(), 'Payments')
        self.views.addTab(self.build_schedule_page(), 'Schedules')
        self.views.addTab(self.build_logs_page(), 'Logs')
        self.refresh_pay()
        try:
            tab = int(self.ui.get('tab', 0) or 0)
        except (TypeError, ValueError):
            tab = 0
        self.views.setCurrentIndex(min(3, max(0, tab)))
        self.views.currentChanged.connect(self.save_ui)

        find = QShortcut(QKeySequence.Find, self)
        find.activated.connect(self.focus_search)

        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(140)
        self.search_timer.timeout.connect(self.refresh)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(80)
        self.refresh_timer.timeout.connect(self.refresh)

        signals.profile.connect(self.profile)
        signals.payment.connect(self.payment)
        signals.log.connect(self.write)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.tick()

    def build_header(self):
        header = QFrame()
        header.setObjectName('header')
        hl = QHBoxLayout(header)
        hl.setContentsMargins(20, 14, 20, 14)
        hl.setSpacing(12)
        tb = QVBoxLayout()
        tb.setSpacing(1)
        title = QLabel('VFS Tracker')
        title.setObjectName('title')
        self.subtitle = QLabel('Hunter & Trigger 3.2.2   ·   ITA')
        self.subtitle.setObjectName('subtitle')
        tb.addWidget(title)
        tb.addWidget(self.subtitle)
        hl.addLayout(tb)
        hl.addStretch(1)
        self.conn = QLabel('0 online')
        self.conn.setObjectName('statusPill')
        self.conn.setStyleSheet('background:#1a2438;color:#8fa3c4;border-radius:11px;'
                                'padding:4px 12px;font-weight:600;')
        hl.addWidget(self.conn)
        self.clock = QLabel(time.strftime('%H:%M:%S'))
        self.clock.setObjectName('clock')
        hl.addWidget(self.clock)
        self.retry = QCheckBox('OOPS retry')
        self.retry.setChecked(True)
        self.retry.toggled.connect(lambda on: retry_on.set() if on else retry_on.clear())
        hl.addWidget(self.retry)
        return header

    def schedule_refresh(self):
        if not hasattr(self, 'refresh_timer'):
            return
        if not self.refresh_timer.isActive():
            self.refresh_timer.start()

    def save_ui(self):
        data = {'view': self.view_mode, 'sort_key': self.sort_key,
                'sort_desc': self.sort_desc, 'filter': self.filter_key,
                'tab': self.views.currentIndex() if hasattr(self, 'views') else 0}
        try:
            data['geometry'] = bytes(self.saveGeometry().toBase64()).decode('ascii')
        except Exception:
            pass
        try:
            tmp = UI_FILE.with_suffix('.tmp')
            tmp.write_text(json.dumps(data), encoding='utf8')
            tmp.replace(UI_FILE)
        except OSError:
            pass

    def closeEvent(self, ev):
        self.save_ui()
        super().closeEvent(ev)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.schedule_refresh()

    def write(self, msg):
        self.log.moveCursor(QTextCursor.End)
        self.log.insertPlainText(time.strftime('%H:%M:%S  ') + msg + '\n')
        self.log.moveCursor(QTextCursor.End)

    # ----------------------------- Profiles page -----------------------------

    def build_profiles_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search name, profile ID, visa, appointment, error...')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _: self.search_timer.start())
        bar.addWidget(self.search, 1)
        esc = QShortcut(QKeySequence(Qt.Key_Escape), self.search)
        esc.setContext(Qt.WidgetWithChildrenShortcut)
        esc.activated.connect(self.search.clear)

        self.sort = QComboBox()
        self.sort.setMinimumWidth(190)
        for key, label in SORTS:
            self.sort.addItem(label, key)
        idx = max(0, self.sort.findData(self.sort_key))
        self._syncing_sort = True
        self.sort.setCurrentIndex(idx)
        self._syncing_sort = False
        self.sort.currentIndexChanged.connect(self.sort_changed)
        self.sort.setToolTip('Sort profiles and the table')
        bar.addWidget(self.sort)

        self.dir_btn = QPushButton('↓' if self.sort_desc else '↑')
        self.dir_btn.setObjectName('iconBtn')
        self.dir_btn.setFixedWidth(36)
        self.update_dir_tooltip()
        self.dir_btn.clicked.connect(self.toggle_dir)
        bar.addWidget(self.dir_btn)

        seg = QFrame()
        seg.setObjectName('segments')
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(3, 3, 3, 3)
        sl.setSpacing(2)
        self.view_group = QButtonGroup(self)
        for mode, label in (('cards', 'Cards'), ('table', 'Table')):
            b = QPushButton(label)
            b.setObjectName('seg')
            b.setCheckable(True)
            b.setChecked(mode == self.view_mode)
            b.clicked.connect(lambda _, m=mode: self.set_view(m))
            self.view_group.addButton(b)
            sl.addWidget(b)
        bar.addWidget(seg)
        lay.addLayout(bar)

        chips = QHBoxLayout()
        chips.setSpacing(7)
        self.chip_group = QButtonGroup(self)
        self.chips = {}
        for key, label in FILTERS:
            b = QPushButton(label)
            b.setObjectName('chip')
            b.setCheckable(True)
            b.setChecked(key == self.filter_key)
            b.clicked.connect(lambda _, k=key: self.set_filter(k))
            self.chip_group.addButton(b)
            chips.addWidget(b)
            self.chips[key] = b
        chips.addStretch(1)
        self.count_label = QLabel()
        self.count_label.setObjectName('muted')
        chips.addWidget(self.count_label)
        lay.addLayout(chips)

        self.view_stack = QStackedWidget()
        lay.addWidget(self.view_stack, 1)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setWidget(self.build_card_body())
        self.scroll.verticalScrollBar().valueChanged.connect(self.scroll_more)
        self.view_stack.addWidget(self.scroll)

        self.table = self.build_profile_table()
        self.view_stack.addWidget(self.table)
        self.view_stack.addWidget(self.build_empty_page())
        return page

    def build_card_body(self):
        body = QWidget()
        self.cards = QGridLayout(body)
        self.cards.setContentsMargins(0, 0, 2, 0)
        self.cards.setSpacing(12)
        self.cards.setAlignment(Qt.AlignTop)
        return body

    def build_empty_page(self):
        page = QWidget()
        ev = QVBoxLayout(page)
        ev.addStretch(1)
        icon = QLabel('◎')
        icon.setObjectName('emptyIcon')
        icon.setAlignment(Qt.AlignCenter)
        ev.addWidget(icon)
        self.empty_title = QLabel('No profiles connected')
        self.empty_title.setObjectName('emptyTitle')
        self.empty_title.setAlignment(Qt.AlignCenter)
        ev.addWidget(self.empty_title)
        self.empty_text = QLabel()
        self.empty_text.setObjectName('emptyText')
        self.empty_text.setAlignment(Qt.AlignCenter)
        self.empty_text.setWordWrap(True)
        ev.addWidget(self.empty_text)
        self.empty_clear = QPushButton('Clear search & filters')
        self.empty_clear.clicked.connect(self.clear_filters)
        ev.addWidget(self.empty_clear, 0, Qt.AlignHCenter)
        ev.addStretch(2)
        return page

    def update_dir_tooltip(self):
        self.dir_btn.setToolTip('Descending order' if self.sort_desc else 'Ascending order')

    def sort_changed(self, idx):
        if self._syncing_sort:
            return
        key = self.sort.itemData(idx)
        if not key:
            return
        self.sort_key = key
        self.sort_desc = key in ('stamp', 'seen')
        self.dir_btn.setText('↓' if self.sort_desc else '↑')
        self.update_dir_tooltip()
        self.page_size = PAGE
        self.save_ui()
        self.refresh()

    def toggle_dir(self):
        self.sort_desc = not self.sort_desc
        self.dir_btn.setText('↓' if self.sort_desc else '↑')
        self.update_dir_tooltip()
        self.page_size = PAGE
        self.save_ui()
        self.refresh()

    def apply_sort(self, key, desc=None):
        self.sort_key = key
        if desc is not None:
            self.sort_desc = desc
        self._syncing_sort = True
        self.sort.setCurrentIndex(max(0, self.sort.findData(key)))
        self._syncing_sort = False
        self.dir_btn.setText('↓' if self.sort_desc else '↑')
        self.update_dir_tooltip()
        self.page_size = PAGE
        self.save_ui()
        self.refresh()

    def set_filter(self, key):
        self.filter_key = key
        self.chips[key].setChecked(True)
        self.page_size = PAGE
        self.save_ui()
        self.refresh()

    def set_view(self, mode):
        self.view_mode = mode
        self.page_size = PAGE
        self.save_ui()
        self.refresh()

    def focus_search(self):
        self.views.setCurrentIndex(0)
        self.search.setFocus()
        self.search.selectAll()

    def clear_filters(self):
        self.search.clear()
        self.filter_key = 'all'
        self.chips['all'].setChecked(True)
        self.page_size = PAGE
        self.save_ui()
        self.refresh()

    # ----------------------------- Data rows -----------------------------

    def build_rows(self):
        with condition:
            active = dict(clients)
        now = time.monotonic()
        ids = set(active) | set(self.profiles) | set(self.labels)
        out = []
        clean = lambda s: ' '.join(str(s).split())
        for cid in ids:
            p = self.profiles.get(cid, {})
            labels = self.labels.get(cid, {})
            if p and labels.get('pid') != p.get('pid'):
                labels = {}
            pid = str(p.get('pid') or labels.get('pid') or '')
            name = clean(labels.get('name') or p.get('name') or '')
            visa = clean(labels.get('visa') or p.get('visa') or '')
            aid = clean(p.get('aid') or '')
            group = str(p.get('group') or '')
            online = cid in active
            last = active.get(cid) or self.last_seen.get(cid)
            age = now - last if last else None
            phase = clean(p.get('phase') or '—')
            error = str(p.get('error') or '')
            stamp = str(p.get('stamp') or '—')
            has_issue = bool(error) or phase in ('Applicant failed', 'Error', 'No slots')
            next_txt = '—'
            if online and group in self.rows:
                next_txt = self.rows[group]['next'].text()
            out.append(dict(
                cid=cid, pid=pid, name=name, visa=visa, aid=aid, group=group,
                online=online, state='Online' if online else 'Offline',
                phase=phase, error=error, stamp=stamp, has_issue=has_issue,
                next=next_txt, seen_text='now' if online else rel_age(age),
                last_ts=last or 0, diagnostic=str(p.get('diagnostic') or '')
            ))
        return out

    def passes_filter(self, r, counts=False):
        key = self.filter_key
        if key == 'online':
            return r['online']
        if key == 'offline':
            return not r['online']
        if key == 'search':
            return r['group'] == 'SEARCH'
        if key == 'booking':
            return r['group'] == 'BOOKING'
        if key == 'issues':
            return r['has_issue']
        return True

    def sort_value(self, r):
        key = self.sort_key
        if key == 'status':
            return (0 if r['online'] else 1, r['name'].lower() or '~', r['pid'])
        if key == 'name':
            return (r['name'].lower() or '~', r['pid'])
        if key == 'pid':
            return (r['pid'], r['name'].lower())
        if key == 'visa':
            return (r['visa'].lower() or '~', r['name'].lower())
        if key == 'aid':
            return (r['aid'] or '~', r['name'].lower())
        if key == 'group':
            return (r['group'] or '~', r['name'].lower())
        if key == 'next':
            return (r['next'] or '~', r['name'].lower())
        if key == 'phase':
            return (r['phase'].lower(), r['name'].lower())
        if key == 'error':
            return (0 if r['error'] else 1, r['name'].lower())
        if key == 'stamp':
            return (r['stamp'] or '', r['name'].lower())
        if key == 'seen':
            return (r['last_ts'], r['name'].lower())
        if key == 'issues':
            return (0 if r['has_issue'] else 1, 0 if r['online'] else 1, r['name'].lower())
        return (r['name'].lower(), r['pid'])

    def filtered_rows(self, rows):
        tokens = self.search.text().strip().lower().split()
        out = []
        for r in rows:
            if not self.passes_filter(r):
                continue
            if tokens:
                hay = ' '.join([r['cid'], r['pid'], r['name'], r['visa'], r['aid'],
                                r['group'], r['state'], r['phase'], r['error'],
                                r['stamp']]).lower()
                if not all(t in hay for t in tokens):
                    continue
            out.append(r)
        out.sort(key=self.sort_value, reverse=self.sort_desc)
        return out

    def refresh(self):
        if self.table.state() == QAbstractItemView.EditingState:
            return
        rows = self.build_rows()
        self.all_rows = rows
        self.rows_by_cid = {r['cid']: r for r in rows}
        visible = self.filtered_rows(rows)
        self.visible_rows = visible

        counts = {
            'all': len(rows),
            'online': sum(r['online'] for r in rows),
            'offline': sum(not r['online'] for r in rows),
            'search': sum(r['group'] == 'SEARCH' for r in rows),
            'booking': sum(r['group'] == 'BOOKING' for r in rows),
            'issues': sum(r['has_issue'] for r in rows),
        }
        for key, label in FILTERS:
            self.chips[key].setText(f'{label}   {counts[key]}')
        self.count_label.setText(f'{len(visible)} matching  ·  {len(rows)} total')
        self.views.setTabText(0, f'Profiles   {len(rows)}')
        self.subtitle.setText(f'Hunter & Trigger 3.2.2   ·   ITA   ·   {len(rows)} profiles')

        self.update_empty(visible)
        self.view_stack.setCurrentIndex(0 if (visible and self.view_mode == 'cards')
                                        else 1 if visible else 2)
        if not visible:
            return
        if self.view_mode == 'cards':
            self.render_cards(visible)
        else:
            self.render_table(visible)

    def update_empty(self, visible):
        if visible:
            return
        if not self.all_rows:
            self.empty_title.setText('No profiles connected')
            self.empty_text.setText('Open a VFS tab with the Trigger & Hunter bridge installed.\n'
                                    'Each connected Chrome profile appears here automatically.')
        else:
            self.empty_title.setText('No matching profiles')
            self.empty_text.setText('Try a different search or filter.')
        active = bool(self.search.text().strip()) or self.filter_key != 'all'
        self.empty_clear.setVisible(active)

    # ----------------------------- Card view -----------------------------

    def render_cards(self, rows):
        total = len(rows)
        limit = min(total, max(PAGE, self.page_size))
        view = max(320, self.scroll.viewport().width())
        cols = max(1, min(8, view // 290))
        spacing = self.cards.spacing()
        width = max(230, (view - (cols - 1) * spacing - 4) // cols)
        order = [r['cid'] for r in rows[:limit]]
        layout_changed = (order != self.card_order or cols != self.card_cols
                          or width // 10 != self.card_width // 10)
        bar = self.scroll.verticalScrollBar()
        old_scroll = bar.value() if layout_changed else 0
        keep = set(order)

        for cid in list(self.card_cache):
            if cid not in keep:
                sig, card = self.card_cache.pop(cid)
                self.cards.removeWidget(card)
                card.hide()
                card.deleteLater()

        rebuild = {}
        for i, r in enumerate(rows[:limit]):
            cid = r['cid']
            sig = (cols, width // 10, r['name'], r['pid'], r['visa'], r['aid'],
                   r['group'], r['online'], r['next'], r['phase'], r['error'], r['stamp'])
            ent = self.card_cache.get(cid)
            if ent and ent[0] == sig:
                card = ent[1]
            else:
                if ent:
                    self.cards.removeWidget(ent[1])
                    ent[1].hide()
                    ent[1].deleteLater()
                card = self.build_card(r, width)
                card.clicked.connect(self.open_detail)
                self.card_cache[cid] = (sig, card)
                rebuild[cid] = True
            if layout_changed or cid in rebuild:
                self.cards.removeWidget(card)
                self.cards.addWidget(card, i // cols, i % cols)
            card.show()

        more_index = self.cards.indexOf(self._more_btn) if self._more_btn else -1
        if limit < total:
            if not self._more_btn:
                self._more_btn = QPushButton()
                self._more_btn.clicked.connect(self.load_more)
            self._more_btn.setText(f'Load {min(PAGE, total - limit)} more   ·   {limit} of {total}')
            if more_index < 0 or layout_changed:
                if more_index >= 0:
                    self.cards.removeWidget(self._more_btn)
                self.cards.addWidget(self._more_btn, limit // cols + (1 if limit % cols else 0),
                                     0, 1, cols)
            self._more_btn.show()
        elif self._more_btn:
            if more_index >= 0:
                self.cards.removeWidget(self._more_btn)
            self._more_btn.hide()

        if cols != self.card_cols:
            for c in range(6):
                self.cards.setColumnStretch(c, 1 if c < cols else 0)
        self.card_order = order
        self.card_cols = cols
        self.card_width = width
        if layout_changed and old_scroll:
            QTimer.singleShot(0, lambda v=old_scroll: bar.setValue(min(v, bar.maximum())))

    def build_card(self, r, width):
        card = ProfileCard(r['cid'])
        lay = QVBoxLayout(card)
        lay.setContentsMargins(13, 11, 13, 11)
        lay.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        name = QLabel()
        name.setObjectName('cardTitle')
        name.setTextFormat(Qt.PlainText)
        txt = r['name'] or ('Profile ' + r['pid'][:8] if r['pid'] else 'Unknown profile')
        name.setText(elide(name, txt, width - 130))
        top.addWidget(name, 1)
        online = r['online']
        top.addWidget(make_pill('● ONLINE' if online else 'OFFLINE',
                                '#43e0b0' if online else '#8fa3c4',
                                '#0f3a2f' if online else '#1a2438'))
        lay.addLayout(top)

        meta = QLabel()
        meta.setObjectName('cardMeta')
        meta.setTextFormat(Qt.PlainText)
        parts = ['#' + (r['pid'][:13] if r['pid'] else '—')]
        if r['group']:
            parts.append(r['group'])
        if r['aid']:
            parts.append('Appt ' + r['aid'])
        meta.setText(elide(meta, '   ·   '.join(parts), width - 28))
        lay.addWidget(meta)

        visa = QLabel()
        visa.setObjectName('cardVisa')
        visa.setTextFormat(Qt.PlainText)
        visa.setText(elide(visa, r['visa'] or 'No visa / appointment detected', width - 28))
        lay.addWidget(visa)

        ph = QHBoxLayout()
        ph.setSpacing(6)
        dot = QLabel('●')
        dot.setStyleSheet('color:' + phase_color(r) + ';font-size:10px;')
        ph.addWidget(dot)
        phase = QLabel()
        phase.setObjectName('cardPhase')
        phase.setTextFormat(Qt.PlainText)
        phase.setStyleSheet('color:' + phase_color(r) + ';')
        phase.setText(elide(phase, r['phase'] or '—', width - 130))
        ph.addWidget(phase, 1)
        stamp = QLabel(r['stamp'] if r['stamp'] != '—' else '')
        stamp.setObjectName('cardFoot')
        stamp.setTextFormat(Qt.PlainText)
        ph.addWidget(stamp)
        lay.addLayout(ph)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        nxt = QLabel('Next   ' + r['next'])
        nxt.setObjectName('cardFoot')
        nxt.setTextFormat(Qt.PlainText)
        foot.addWidget(nxt)
        foot.addStretch(1)
        seen = QLabel('Seen   ' + ('now' if r['online'] else 'offline'))
        seen.setObjectName('cardFoot')
        seen.setTextFormat(Qt.PlainText)
        foot.addWidget(seen)
        lay.addLayout(foot)

        if r['error']:
            err = QLabel()
            err.setTextFormat(Qt.PlainText)
            err.setStyleSheet('background:#2a1620;color:#ff9caa;border-radius:6px;'
                              'padding:5px 8px;font-size:11px;')
            err.setText(elide(err, '⚠  ' + ' '.join(r['error'].split()), width - 44))
            lay.addWidget(err)
        lay.addStretch(1)
        return card

    def load_more(self):
        self.page_size = min(len(self.visible_rows), self.page_size + PAGE)
        self.render_cards(self.visible_rows)

    def scroll_more(self, value):
        if self.view_mode != 'cards' or not self.visible_rows:
            return
        bar = self.scroll.verticalScrollBar()
        if value >= bar.maximum() - 48 and len(self.card_order) < len(self.visible_rows):
            self.page_size = min(len(self.visible_rows), self.page_size + PAGE)
            self.render_cards(self.visible_rows)

    # ----------------------------- Table view -----------------------------

    def build_profile_table(self):
        t = QTableWidget(0, 11)
        t.setHorizontalHeaderLabels(['Profile ID', 'Name', 'Visa / Appointment', 'Appt ID',
                                     'Group', 'Status', 'Next', 'Killer stage',
                                     'Killer error', 'Log time', 'Last seen'])
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        t.setAlternatingRowColors(True)
        t.setShowGrid(False)
        t.setWordWrap(False)
        t.setTextElideMode(Qt.ElideRight)
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(32)
        h = t.horizontalHeader()
        h.setSectionsClickable(True)
        h.setHighlightSections(False)
        h.setSortIndicatorShown(False)
        h.setSectionResizeMode(QHeaderView.Interactive)
        for col, w in {0: 130, 3: 80, 4: 95, 5: 90, 6: 78, 9: 88, 10: 92}.items():
            t.setColumnWidth(col, w)
        for col in (1, 2, 7, 8):
            h.setSectionResizeMode(col, QHeaderView.Stretch)
        t.itemChanged.connect(self.edit_label)
        t.cellDoubleClicked.connect(self.table_double)
        t.horizontalHeader().sectionClicked.connect(self.sort_by_column)
        t.setContextMenuPolicy(Qt.CustomContextMenu)
        t.customContextMenuRequested.connect(self.table_menu)
        return t

    def render_table(self, rows):
        t = self.table
        if t.state() == QAbstractItemView.EditingState:
            return
        sel_cid = None
        cur = t.currentRow()
        if cur >= 0 and t.item(cur, 0):
            sel_cid = t.item(cur, 0).data(Qt.UserRole)
        bar = t.verticalScrollBar()
        old_scroll = bar.value()
        self._updating = True
        t.setUpdatesEnabled(False)
        t.blockSignals(True)
        try:
            if t.rowCount() != len(rows):
                t.setRowCount(len(rows))
            for i, r in enumerate(rows):
                err_short = ' '.join(r['error'].split()) or '—'
                values = [r['pid'] or '—', r['name'], r['visa'], r['aid'] or '—',
                          r['group'] or '—', r['state'], r['next'], r['phase'],
                          err_short, r['stamp'], r['seen_text']]
                for j, value in enumerate(values):
                    item = t.item(i, j)
                    if not item:
                        item = QTableWidgetItem()
                        if j in (0, 3, 9, 10):
                            item.setFont(QFont('Consolas', 9))
                        t.setItem(i, j, item)
                    item.setData(Qt.UserRole, r['cid'])
                    if item.text() != value:
                        item.setText(value)
                    item.setToolTip(r['error'] if j == 8 and r['error'] else value)
                    flags = item.flags()
                    if j in (1, 2):
                        item.setFlags(flags | Qt.ItemIsEditable)
                    else:
                        item.setFlags(flags & ~Qt.ItemIsEditable)
                    if j == 5:
                        item.setForeground(QColor('#5fe0c0' if r['online'] else '#7f94b6'))
                    elif j == 4:
                        item.setForeground(QColor('#7db4ff' if r['group'] == 'SEARCH'
                                                  else '#c3a4ff' if r['group'] == 'BOOKING'
                                                  else '#7f94b6'))
                    elif j == 7:
                        item.setForeground(QColor(phase_color(r)))
                    elif j == 8:
                        item.setForeground(QColor('#ff8294' if r['error'] else '#e1ebfa'))
                    elif j in (0, 3, 9, 10):
                        item.setForeground(QColor('#8fa3c4'))
                    else:
                        item.setForeground(QColor('#e6edf9'))
        finally:
            t.blockSignals(False)
            t.setUpdatesEnabled(True)
            self._updating = False

        if sel_cid:
            for i in range(t.rowCount()):
                it = t.item(i, 0)
                if it and it.data(Qt.UserRole) == sel_cid:
                    t.selectRow(i)
                    break
        QTimer.singleShot(0, lambda v=old_scroll: bar.setValue(min(v, bar.maximum())))

    def sort_by_column(self, col):
        key = COLUMN_SORT.get(col)
        if not key:
            return
        desc = (not self.sort_desc) if key == self.sort_key else key in ('stamp', 'seen')
        self.apply_sort(key, desc)

    def table_double(self, row, col):
        if col in (1, 2):
            return
        item = self.table.item(row, 0)
        if item:
            self.open_detail(item.data(Qt.UserRole))

    def table_menu(self, pos):
        idx = self.table.indexAt(pos)
        if not idx.isValid():
            return
        item = self.table.item(idx.row(), 0)
        if not item:
            return
        cid = item.data(Qt.UserRole)
        row = self.rows_by_cid.get(cid)
        if not row:
            return
        menu = QMenu(self)
        menu.addAction('Open details', lambda: self.open_detail(cid))
        menu.addSeparator()
        for label, value in (('Copy profile ID', row['pid']), ('Copy name', row['name']),
                             ('Copy visa / appointment', row['visa']),
                             ('Copy appointment ID', row['aid']),
                             ('Copy Killer error', row['error'])):
            act = menu.addAction(label)
            act.setEnabled(bool(value))
            act.triggered.connect(lambda _=False, v=value: QApplication.clipboard().setText(v))
        menu.addSeparator()
        menu.addAction('Clear local labels', lambda: self.clear_labels(cid))
        menu.exec_(self.table.viewport().mapToGlobal(pos))

    # ----------------------------- Details dialog -----------------------------

    def open_detail(self, cid):
        r = self.rows_by_cid.get(cid)
        if not r:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle('Profile  /  ' + (r['name'] or (r['pid'][:8] if r['pid'] else cid[:8])))
        dlg.resize(780, 620)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        name = QLabel(r['name'] or 'Unnamed profile')
        name.setStyleSheet('font-size:19px;font-weight:700;color:#f4f8ff;')
        head.addWidget(name, 1)
        if r['group']:
            head.addWidget(make_pill(r['group'], '#7db4ff' if r['group'] == 'SEARCH' else '#c3a4ff',
                                     '#15335c' if r['group'] == 'SEARCH' else '#2c2147'))
        head.addWidget(make_pill('● ONLINE' if r['online'] else 'OFFLINE',
                                 '#43e0b0' if r['online'] else '#8fa3c4',
                                 '#0f3a2f' if r['online'] else '#1a2438'))
        lay.addLayout(head)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(8)
        fields = [
            ('Profile ID', r['pid'] or '—'),
            ('Appointment ID', r['aid'] or '—'),
            ('Visa / appointment', r['visa'] or '—'),
            ('Connection', f"{r['state']}  ·  last seen {r['seen_text']}"),
            ('Next trigger', r['next']),
            ('Killer stage', r['phase']),
            ('Log time', r['stamp']),
            ('Bridge / source', r['diagnostic'] or '—'),
        ]
        for label, value in fields:
            lab = QLabel(label)
            lab.setObjectName('muted')
            box = QHBoxLayout()
            box.setSpacing(6)
            field = QLineEdit(value)
            field.setReadOnly(True)
            box.addWidget(field, 1)
            cp = QPushButton('Copy')
            cp.setFixedWidth(58)
            cp.clicked.connect(lambda _=False, v=value: QApplication.clipboard().setText(v))
            box.addWidget(cp)
            form.addRow(lab, box)
        lay.addLayout(form)

        edit = QFrame()
        edit.setObjectName('panel')
        el = QGridLayout(edit)
        el.setContentsMargins(14, 12, 14, 12)
        el.setHorizontalSpacing(10)
        el.setVerticalSpacing(8)
        caption = QLabel('Local label overrides')
        caption.setObjectName('sectionTitle')
        el.addWidget(caption, 0, 0, 1, 3)
        note = QLabel('Stored only on this PC. Clear the text to fall back to detected values.')
        note.setObjectName('muted')
        el.addWidget(note, 1, 0, 1, 3)
        name_edit = QLineEdit(r['name'])
        name_edit.setPlaceholderText('Display name')
        visa_edit = QLineEdit(r['visa'])
        visa_edit.setPlaceholderText('Visa / appointment label')
        el.addWidget(QLabel('Name'), 2, 0)
        el.addWidget(name_edit, 2, 1, 1, 2)
        el.addWidget(QLabel('Visa'), 3, 0)
        el.addWidget(visa_edit, 3, 1, 1, 2)
        lay.addWidget(edit)

        err_caption = QLabel('Killer error')
        err_caption.setObjectName('sectionTitle')
        lay.addWidget(err_caption)
        err = QTextEdit()
        err.setReadOnly(True)
        err.setMinimumHeight(90)
        err.setPlainText(r['error'] or 'No active Killer error.')
        lay.addWidget(err, 1)

        buttons = QHBoxLayout()
        save = QPushButton('Save labels')
        save.setObjectName('primary')
        save.clicked.connect(lambda: self.save_dialog_labels(cid, name_edit.text(),
                                                             visa_edit.text(), dlg))
        reset = QPushButton('Clear labels')
        reset.clicked.connect(lambda: self.clear_labels(cid, dlg))
        copy_all = QPushButton('Copy summary')
        copy_all.clicked.connect(lambda: QApplication.clipboard().setText(self.row_summary(r)))
        close = QPushButton('Close')
        close.clicked.connect(dlg.accept)
        buttons.addWidget(save)
        buttons.addWidget(reset)
        buttons.addStretch(1)
        buttons.addWidget(copy_all)
        buttons.addWidget(close)
        lay.addLayout(buttons)
        dlg.exec_()

    def row_summary(self, r):
        return '\n'.join([
            f"Name: {r['name'] or '—'}", f"Profile ID: {r['pid'] or '—'}",
            f"Appointment ID: {r['aid'] or '—'}", f"Visa: {r['visa'] or '—'}",
            f"Group: {r['group'] or '—'}", f"Status: {r['state']}",
            f"Killer stage: {r['phase']}", f"Log time: {r['stamp']}",
            f"Next trigger: {r['next']}", f"Last seen: {r['seen_text']}",
            f"Bridge / source: {r['diagnostic'] or '—'}",
            '', 'Killer error:', r['error'] or '—',
        ])

    # ----------------------------- Labels -----------------------------

    def save_dialog_labels(self, cid, name, visa, dlg=None):
        self.set_label(cid, 'name', name)
        self.set_label(cid, 'visa', visa)
        self.refresh()
        if dlg:
            dlg.accept()

    def clear_labels(self, cid, dlg=None):
        self.labels.pop(cid, None)
        self.save_labels()
        self.refresh()
        if dlg:
            dlg.accept()

    def set_label(self, cid, field, text):
        pid = self.profiles.get(cid, {}).get('pid') or self.labels.get(cid, {}).get('pid')
        if self.labels.get(cid, {}).get('pid') != pid:
            self.labels[cid] = {'pid': pid}
        self.labels.setdefault(cid, {})[field] = str(text).strip()[:70]
        self.save_labels()

    def save_labels(self):
        try:
            tmp = self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(self.labels, ensure_ascii=False), encoding='utf8')
            tmp.replace(self.path)
        except OSError as e:
            self.write(str(e))

    def edit_label(self, item):
        if self._updating or item.column() not in (1, 2):
            return
        cid = item.data(Qt.UserRole)
        if not cid:
            return
        self.set_label(cid, ['name', 'visa'][item.column() - 1], item.text())
        self.schedule_refresh()

    # ----------------------------- Incoming profile -----------------------------

    def profile(self, cid, p):
        if p.get('group') not in groups or not re.fullmatch('[a-f0-9-]{36}', cid):
            return
        self.last_seen[cid] = time.monotonic()
        row = self.profiles.setdefault(cid, {})
        if p.get('pid') and p['pid'] != row.get('pid'):
            row.clear()
        if p.get('aid') and p['aid'] != row.get('aid'):
            row.pop('visa', None)
        previous = row.get('error', '')
        source = p.get('source') or 'Update extension and refresh VFS'
        diagnostic = str(p.get('bridge', 'old')) + ' / ' + source
        if diagnostic != row.get('diagnostic'):
            self.write('Killer  /  ' + str(p.get('pid') or cid[:8]) + '  /  ' + diagnostic)
            row['diagnostic'] = diagnostic
        row['phase'] = str(p.get('phase', ''))
        row['stamp'] = str(p.get('stamp', ''))
        if p.get('lastEntry'):
            row['phase'] = 'Killer • ' + str(p['lastEntry'])
        issue = str(p.get('error', ''))
        if issue or row['phase'] not in ('No log', 'Waiting', 'Killer: Alt + click') or p.get('run'):
            row['error'] = issue
        for k in ('name', 'visa', 'group', 'pid', 'aid'):
            val = str(p.get(k, '')).strip()[:70]
            if val:
                row[k] = val
        if issue and issue != previous:
            who = row.get('name') or row.get('pid') or cid[:8]
            self.write('Killer  /  ' + who + '\n' + issue)
        self.schedule_refresh()

    # ----------------------------- Schedules page -----------------------------

    def build_schedule_page(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 12, 0, 0)
        outer.setSpacing(12)

        head = QHBoxLayout()
        tb = QVBoxLayout()
        tb.setSpacing(1)
        title = QLabel('Automation schedules')
        title.setObjectName('sectionTitle')
        desc = QLabel('Applies to every connected profile in the group.')
        desc.setObjectName('muted')
        tb.addWidget(title)
        tb.addWidget(desc)
        head.addLayout(tb)
        head.addStretch(1)
        outer.addLayout(head)

        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.rows = {}
        for g in groups:
            cards.addWidget(self.build_group_card(g), 1)
        outer.addLayout(cards)

        note = QLabel('Minutes are local hour minutes (00–59). Trigger minutes must be 00, 25, 30, 55. '
                      'Helper replaces fixed Go minutes when the countdown drops below 05:00. '
                      'Login minutes stay unchanged.')
        note.setObjectName('muted')
        note.setWordWrap(True)
        outer.addWidget(note)
        outer.addStretch(1)

        bar = QHBoxLayout()
        apply = QPushButton('Apply schedules')
        apply.setObjectName('primary')
        apply.clicked.connect(lambda: self.apply(False))
        pause = QPushButton('Pause both groups')
        pause.setObjectName('danger')
        pause.clicked.connect(self.pause)
        bar.addWidget(apply)
        bar.addWidget(pause)
        bar.addStretch(1)
        outer.addLayout(bar)
        return page

    def build_group_card(self, g):
        card = QFrame()
        card.setObjectName('panel')
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        top = QHBoxLayout()
        title = QLabel(g)
        title.setObjectName('sectionTitle')
        top.addWidget(title)
        top.addStretch(1)
        next_lbl = QLabel('—')
        next_lbl.setStyleSheet('background:#102a25;color:#5fe0c0;border-radius:9px;'
                               'padding:3px 10px;font-weight:700;font-size:12px;')
        top.addWidget(next_lbl)
        lay.addLayout(top)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(9)

        hunter = QCheckBox('Hunter enabled')
        hunter.setChecked(settings[g]['hunter'])
        trigger = QCheckBox('Trigger enabled')
        trigger.setChecked(settings[g]['trigger'])
        go = QLineEdit(','.join(f'{x:02}' for x in settings[g]['go']))
        login = QLineEdit(','.join(f'{x:02}' for x in settings[g]['login']))
        times = QLineEdit(','.join(f'{x:02}' for x in settings[g]['times']))
        helper = QCheckBox('Helper < 05:00  (auto Login)')
        helper.setChecked(settings[g]['helper'])
        helper.setToolTip('Use the remaining session countdown instead of fixed Go minutes.')
        go.setDisabled(helper.isChecked())
        helper.toggled.connect(go.setDisabled)

        for w in (go, login, times):
            w.setMinimumWidth(150)
        grid.addWidget(hunter, 0, 0)
        grid.addWidget(trigger, 0, 1)
        grid.addWidget(QLabel('Fixed Go / min'), 1, 0)
        grid.addWidget(QLabel('Trigger / min'), 1, 1)
        grid.addWidget(go, 2, 0)
        grid.addWidget(times, 2, 1)
        grid.addWidget(QLabel('Login / min'), 3, 0)
        grid.addWidget(login, 4, 0)
        grid.addWidget(helper, 5, 0, 1, 2)
        lay.addLayout(grid)

        row = dict(hunter=hunter, trigger=trigger, go=go, login=login,
                   times=times, helper=helper, next=next_lbl)
        self.rows[g] = row
        return card

    # ----------------------------- Payments page -----------------------------

    def build_payments_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(8)
        head = QHBoxLayout()
        title = QLabel('Payment links')
        title.setObjectName('sectionTitle')
        head.addWidget(title)
        head.addStretch(1)
        hint = QLabel('Encrypted on this PC with Windows DPAPI')
        hint.setObjectName('muted')
        head.addWidget(hint)
        lay.addLayout(head)

        self.payTab = QTableWidget(0, 5)
        self.payTab.setHorizontalHeaderLabels(['Profile ID', 'Payment stage', 'Saved at', 'Link', 'Alert'])
        self.payTab.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.payTab.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.payTab.setAlternatingRowColors(True)
        self.payTab.setShowGrid(False)
        self.payTab.verticalHeader().setVisible(False)
        self.payTab.verticalHeader().setDefaultSectionSize(42)
        h = self.payTab.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Stretch)
        h.setSectionResizeMode(3, QHeaderView.Fixed)
        h.setSectionResizeMode(4, QHeaderView.Fixed)
        self.payTab.setColumnWidth(3, 120)
        self.payTab.setColumnWidth(4, 140)
        lay.addWidget(self.payTab, 1)
        return page

    def payment(self, entry):
        owner, name, kind, first = entry
        for client, profile in self.profiles.items():
            if owner == profile.get('pid') or owner == client:
                label = self.labels.get(client, {})
                if label.get('pid') == profile.get('pid') and label.get('name'):
                    name = label['name']
                elif profile.get('name'):
                    name = profile['name']
                break
        self.refresh_pay()
        if first:
            self.notice.setText('Payment   •   ' + name + '   /   ' + kind)
            self.notice.show()
            QApplication.beep()
            QApplication.alert(self, 8000)
            payments.announce(name)

    def refresh_pay(self):
        with payments.connect() as db:
            rows = db.execute('SELECT owner,kind,stamp,hash FROM links ORDER BY rowid DESC').fetchall()
        self.payTab.setRowCount(len(rows))
        self.views.setTabText(1, 'Payments   ' + str(len(rows)))
        for i, (owner, kind, stamp, key) in enumerate(rows):
            for j, v in enumerate([owner, kind, stamp]):
                item = self.payTab.item(i, j)
                if not item:
                    item = QTableWidgetItem()
                    if j == 0:
                        item.setFont(QFont('Consolas', 9))
                    self.payTab.setItem(i, j, item)
                item.setText(v)
                item.setToolTip(v)
            for j, title, fn in [(3, 'Copy link', lambda _, k=key: self.copy_link(k)),
                                 (4, 'Re-arm profile', lambda _, o=owner: self.rearm(o))]:
                b = QPushButton(title)
                b.clicked.connect(fn)
                self.payTab.setCellWidget(i, j, b)

    def copy_link(self, key):
        try:
            with payments.connect() as db:
                raw = db.execute('SELECT secret FROM links WHERE hash=?', (key,)).fetchone()[0]
            QApplication.clipboard().setText(payments.crypt(raw, True).decode())
            self.write('Link copied')
        except Exception:
            self.write('Cannot decrypt payment link with this Windows account')

    def rearm(self, owner):
        with payments.connect() as db:
            db.execute('DELETE FROM satim_alerts WHERE owner=?', (owner,))
        self.notice.hide()
        self.write('Next new SATIM order will alert for profile ' + owner)

    # ----------------------------- Logs page -----------------------------

    def build_logs_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(8)
        head = QHBoxLayout()
        title = QLabel('Live log')
        title.setObjectName('sectionTitle')
        head.addWidget(title)
        head.addStretch(1)
        clear = QPushButton('Clear')
        clear.clicked.connect(lambda: self.log.clear())
        head.addWidget(clear)
        lay.addLayout(head)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.document().setMaximumBlockCount(2000)
        self.log.setStyleSheet('font-family:Consolas;font-size:12px;')
        lay.addWidget(self.log, 1)
        return page

    # ----------------------------- Lifecycle -----------------------------

    def pause(self):
        self.retry.setChecked(False)
        for row in self.rows.values():
            for k in ['hunter', 'trigger']:
                row[k].setChecked(False)
        self.apply(True)

    def apply(self, paused=False):
        global settings, version
        data = {}
        for g, row in self.rows.items():
            d = data[g] = {k: row[k].isChecked() for k in ['hunter', 'trigger', 'helper']}
            for k in ['go', 'login', 'times']:
                raw = row[k].text().strip()
                if paused:
                    d[k] = settings[g][k]
                    continue
                if not re.fullmatch(r'[0-5]?\d(\s*,\s*[0-5]?\d)*', raw):
                    return QMessageBox.warning(self, g, 'Enter minutes 00–59 separated by commas.')
                d[k] = sorted(set(map(int, raw.split(','))))
                if k == 'times' and not set(d[k]) <= {0, 25, 30, 55}:
                    return QMessageBox.warning(self, g, 'ITA Trigger options: 00,25,30,55')
        tmp = CONFIG_FILE.with_suffix('.tmp')
        try:
            tmp.write_text(json.dumps(data, indent=2))
            tmp.replace(CONFIG_FILE)
        except OSError as e:
            return QMessageBox.warning(self, 'Save', str(e))
        with condition:
            settings = data
            version = str(time.time_ns())
            condition.notify_all()
        self.write('Schedules updated')
        self.tick()

    def tick(self):
        with condition:
            now = time.monotonic()
            for cid, t in list(clients.items()):
                self.last_seen[cid] = t
                if now - t > 45:
                    del clients[cid]
            n = len(clients)
        if n:
            self.conn.setText(f'● {n} online')
            self.conn.setStyleSheet('background:#0f3a2f;color:#43e0b0;border-radius:11px;'
                                    'padding:4px 12px;font-weight:600;')
        else:
            self.conn.setText('waiting')
            self.conn.setStyleSheet('background:#1a2438;color:#8fa3c4;border-radius:11px;'
                                    'padding:4px 12px;font-weight:600;')
        self.clock.setText(time.strftime('%H:%M:%S'))
        now_t = time.localtime()
        for g, row in self.rows.items():
            d = settings[g]
            m = min(d['times'], key=lambda x: (x - now_t.tm_min) % 60 or 60)
            row['next'].setText(f'{(now_t.tm_hour + (m <= now_t.tm_min)) % 24:02}:{m:02}'
                                if d['trigger'] else 'OFF')
        self.schedule_refresh()


if __name__ == '__main__':
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor('#0a1120'))
    palette.setColor(QPalette.Base, QColor('#0d1728'))
    palette.setColor(QPalette.AlternateBase, QColor('#101c30'))
    palette.setColor(QPalette.Text, QColor('#e6edf9'))
    palette.setColor(QPalette.WindowText, QColor('#e6edf9'))
    palette.setColor(QPalette.Button, QColor('#17263f'))
    palette.setColor(QPalette.ButtonText, QColor('#dbe7fb'))
    palette.setColor(QPalette.Highlight, QColor('#2e6ee8'))
    palette.setColor(QPalette.HighlightedText, QColor('#ffffff'))
    palette.setColor(QPalette.ToolTipBase, QColor('#16263f'))
    palette.setColor(QPalette.ToolTipText, QColor('#e6edf9'))
    app.setPalette(palette)
    app.setStyleSheet(QSS)
    try:
        server = Server(('127.0.0.1', 8765), Handler)
    except OSError as e:
        QMessageBox.critical(None, 'Port 8765', str(e))
        sys.exit(1)
    panel = Panel()
    geometry = panel.ui.get('geometry')
    if geometry:
        try:
            panel.restoreGeometry(QByteArray.fromBase64(geometry.encode('ascii')))
        except Exception:
            pass
    panel.show()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sys.exit(app.exec_())




