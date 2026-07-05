"""现代化深色主题 (Qt QSS)。"""

ACCENT = "#5b8cff"
DIRTY = "#ffb454"

QSS = f"""
* {{
    font-family: "Segoe UI", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    font-size: 13px;
    color: #d7dae0;
    outline: none;
}}
QMainWindow, QWidget#Root {{ background: #1e2127; }}

/* ---- top bar ---- */
QFrame#TopBar {{
    background: #252a33;
    border-bottom: 1px solid #333a46;
}}
QLabel#AppTitle {{ font-size: 15px; font-weight: 600; color: #eef1f6; }}

/* ---- left panel ---- */
QWidget#LeftPanel {{ background: #21252e; border-right: 1px solid #333a46; }}
QLabel#PanelHeader {{ color: #8b93a1; font-size: 11px; font-weight: 600; letter-spacing: 1px; }}

QListWidget {{
    background: #1b1f27;
    border: 1px solid #333a46;
    border-radius: 8px;
    padding: 4px;
}}
QListWidget::item {{
    padding: 7px 10px;
    border-radius: 6px;
    margin: 1px 2px;
}}
QListWidget::item:hover {{ background: #2b313b; }}
QListWidget::item:selected {{ background: {ACCENT}; color: white; }}

/* ---- inputs ---- */
QLineEdit {{
    background: #1b1f27;
    border: 1px solid #3a4150;
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus {{ border: 1px solid {ACCENT}; }}
QLineEdit#Search {{
    background: #1b1f27;
    border-radius: 8px;
    padding: 7px 10px;
}}

QCheckBox {{ spacing: 6px; }}
QCheckBox::indicator {{
    width: 18px; height: 18px;
    border: 1px solid #3a4150; border-radius: 4px; background: #1b1f27;
}}
QCheckBox::indicator:checked {{
    background: {ACCENT}; border: 1px solid {ACCENT};
}}

/* ---- buttons ---- */
QPushButton {{
    background: #2b313b;
    border: 1px solid #3a4150;
    border-radius: 7px;
    padding: 6px 14px;
    font-weight: 500;
}}
QPushButton:hover {{ background: #333a46; }}
QPushButton:pressed {{ background: #262c35; }}
QPushButton:disabled {{ color: #5a616e; background: #262a31; }}
QPushButton#Primary {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: white; }}
QPushButton#Primary:hover {{ background: #6f9bff; }}
QPushButton#Primary:disabled {{ background: #33405c; border-color: #33405c; color: #8b93a1; }}

/* mode toggle */
QPushButton#ModeBtn {{ padding: 6px 18px; }}
QPushButton#ModeBtn:checked {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: white; }}

QComboBox {{
    background: #1b1f27; border: 1px solid #3a4150; border-radius: 7px;
    padding: 6px 10px; min-width: 180px;
}}
QComboBox:hover {{ border: 1px solid #4a5364; }}
QComboBox QAbstractItemView {{
    background: #21252e; border: 1px solid #3a4150;
    selection-background-color: {ACCENT}; outline: none;
}}

/* ---- collapsible section header ---- */
QToolButton#SectionHeader {{
    background: #2b313b;
    border: 1px solid #333a46;
    border-radius: 8px;
    padding: 9px 12px;
    font-size: 13px;
    font-weight: 600;
    color: #eef1f6;
    text-align: left;
}}
QToolButton#SectionHeader:hover {{ background: #333a46; }}
QToolButton#SectionHeader:checked {{ border-color: {ACCENT}; }}

/* ---- field row texts ---- */
QLabel#FieldLabel {{ font-weight: 600; color: #e6e9ef; }}
QLabel#FieldCaption {{ color: #7f8794; font-size: 11px; }}
QLabel#FieldPath {{ color: #6f93d6; font-size: 11px; font-family: Consolas, "Courier New", monospace; }}
QLabel#Unit {{ color: #8b93a1; }}
QWidget#FieldRow {{ border-bottom: 1px solid #262b34; }}
QWidget#FieldRow:hover {{ background: #232833; }}

QLabel#Placeholder {{ color: #6a7280; font-size: 14px; }}
QLabel#WeaponTitle {{ font-size: 17px; font-weight: 700; color: #f2f4f8; }}
QLabel#WeaponSub {{ color: #8b93a1; }}

/* ---- scrollbar ---- */
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #3a4150; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #4a5364; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QStatusBar {{ background: #252a33; color: #8b93a1; border-top: 1px solid #333a46; }}
QToolTip {{
    background: #2b313b; color: #e6e9ef; border: 1px solid {ACCENT};
    padding: 6px 8px; border-radius: 6px;
}}
"""
