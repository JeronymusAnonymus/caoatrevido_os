"""
Navegador com PySide6 + QWebEngineView (Chromium via Qt WebEngine)
- Abas (tabs), barra de endereço, botões back/forward/reload, criar/fechar abas

Instalação:
    pip install PySide6

Executar:
    python qt_browser.py

Se a instalação falhar, tenta `pip install PyQt6 PyQt6-WebEngine` como alternativa.
"""

import sys
import os
import json
import datetime
import subprocess
import base64
import re
import platform
import socket
from urllib.parse import urlparse
from PySide6.QtCore import QUrl, Slot, QTimer
from PySide6.QtGui import QGuiApplication
from media_compat import MediaCompatManager
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QHeaderView, QListWidget, QListWidgetItem, QMainWindow, QSpinBox, QTableWidget, QTableWidgetItem, QToolBar, QLineEdit, QTabWidget,
    QWidget, QVBoxLayout, QMessageBox, QMenuBar, QStatusBar,
    QDialog, QLabel, QPushButton, QFormLayout, QFileDialog, QCheckBox
)
from PySide6.QtGui import QAction
from PySide6.QtWebEngineWidgets import QWebEngineView

try:
    from cryptography.fernet import Fernet  # type: ignore
except ImportError:
    Fernet = None

try:
    from firebase_sync import FirebaseSync
except ImportError:
    FirebaseSync = None


def is_online() -> bool:
    """Verifica se há conexão com a internet"""
    try:
        sock = socket.create_connection(('8.8.8.8', 53), timeout=2)
        sock.close()
        return True
    except (socket.timeout, socket.error):
        return False


PIXLET_ONLINE_ROUTES = {
    'pixgo://home': 'https://pixlet.netlify.app',
    'pixgo://login': 'https://pixlet.netlify.app/login',
    'pixgo://search-motor': 'https://pixlet.netlify.app/search-motor',
    'pixgo://developer': 'https://pixlet.netlify.app/developer',
}


class BrowserTab(QWidget):
    def __init__(self, url: str = 'https://www.google.com', compat_manager: MediaCompatManager | None = None, personalization: dict | None = None):
        super().__init__()
        self.layout = QVBoxLayout(self)
        self.view = QWebEngineView()
        self.compat_manager = compat_manager
        self.personalization = personalization or {}
        self._configure_view()
        self._apply_media_compat(url)
        self._navigate_to_url(url)
        self.layout.addWidget(self.view)

    def _configure_view(self):
        page = self.view.page()
        try:
            page.featurePermissionRequested.connect(self._on_feature_permission_requested)
            page.permissionRequested.connect(self._on_permission_requested)
        except Exception:
            pass

    def build_special_html(self, page_id: str, personalization: dict | None = None) -> str:
        cfg = personalization or self.personalization or {}
        font_family = cfg.get('font_family', 'Segoe UI')
        font_size = cfg.get('font_size', 16)
        high_contrast = bool(cfg.get('high_contrast', False))
        
        if high_contrast:
            bg = '#0f172a'
            fg = '#fff'
            accent = '#ffd166'
            card_bg = '#1e293b'
        else:
            bg = '#a8d8ea'
            fg = '#132238'
            accent = '#0066cc'
            card_bg = '#ffffff'
        
        if page_id == 'home':
            return self._build_home_page(font_family, font_size, bg, fg, accent, card_bg)
        elif page_id == 'login':
            return self._build_login_page(font_family, font_size, bg, fg, accent, card_bg)
        elif page_id == 'search-motor':
            return self._build_search_motor_page(font_family, font_size, bg, fg, accent, card_bg)
        elif page_id == 'developer':
            return self._build_developer_page(font_family, font_size, bg, fg, accent, card_bg)
        else:
            return self._build_home_page(font_family, font_size, bg, fg, accent, card_bg)

    def _build_home_page(self, font_family: str, font_size: int, bg: str, fg: str, accent: str, card_bg: str) -> str:
        return f"""
        <html><head><meta charset='utf-8'><style>
        body {{ 
            font-family: '{font_family}', sans-serif; 
            margin: 0; 
            padding: 0; 
            background: {bg}; 
            color: {fg}; 
            min-height: 100vh;
            display: flex;
            flex-direction: column;
        }}
        .header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 16px 24px;
            background: transparent;
        }}
        .header-left {{ display: flex; gap: 12px; }}
        .menu-btn {{ 
            background: {card_bg}; 
            border: none; 
            border-radius: 8px; 
            padding: 8px 12px;
            cursor: pointer;
            font-size: 20px;
        }}
        .header-right {{ display: flex; gap: 12px; }}
        .header-btn {{
            background: transparent;
            border: none;
            color: {accent};
            cursor: pointer;
            font-size: 12px;
            font-weight: 600;
            padding: 4px 8px;
            text-decoration: underline;
        }}
        .main {{
            flex: 1;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-direction: column;
            text-align: center;
            padding: 24px;
        }}
        .title {{
            font-size: {font_size + 24}px;
            font-weight: 700;
            margin: 0 0 32px 0;
            color: {fg};
        }}
        .search-container {{
            display: flex;
            gap: 8px;
            margin-bottom: 16px;
            max-width: 600px;
        }}
        .search-input {{
            flex: 1;
            padding: 12px 16px;
            border: 1px solid #ccc;
            border-radius: 4px;
            font-size: {font_size}px;
            font-family: '{font_family}', sans-serif;
        }}
        .search-btn {{
            padding: 12px 24px;
            background: #f0f0f0;
            border: 1px solid #ccc;
            border-radius: 4px;
            cursor: pointer;
            font-size: {font_size - 2}px;
            font-weight: 600;
        }}
        .search-btn:hover {{
            background: #e0e0e0;
        }}
        .switch-motor {{
            color: {accent};
            text-decoration: underline;
            cursor: pointer;
            font-size: {font_size - 2}px;
        }}
        .footer {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 16px 24px;
            background: transparent;
        }}
        .footer-btn {{
            padding: 10px 16px;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-size: {font_size - 2}px;
            font-weight: 600;
            background: {accent};
            color: {card_bg};
        }}
        .footer-btn:hover {{
            opacity: 0.9;
        }}
        </style></head><body>
        <div class='header'>
            <div class='header-left'>
                <button class='menu-btn'>☰</button>
            </div>
            <div class='header-right'>
                <button class='header-btn' onclick="navigateTo('pixgo://login')">Login</button>
            </div>
        </div>
        
        <div class='main'>
            <h1 class='title'>Welcome to Pixlet</h1>
            <div class='search-container'>
                <input class='search-input' id='searchInput' type='text' placeholder='Search...' />
                <button class='search-btn' onclick="performSearch()">Search</button>
            </div>
            <div class='switch-motor' onclick="navigateTo('pixgo://search-motor')">Switch Search Motor</div>
        </div>
        
        <div class='footer'>
            <button class='footer-btn dev-btn' onclick="navigateTo('pixgo://developer')">Site do Desenvolvedor</button>
            <button class='footer-btn login-btn' onclick="navigateTo('pixgo://login')">Login</button>
        </div>
        
        <script>
        function navigateTo(url) {{
            window.location.href = url;
        }}
        function performSearch() {{
            const query = document.getElementById('searchInput').value;
            if (query.trim()) {{
                window.location.href = 'https://www.google.com/search?q=' + encodeURIComponent(query);
            }}
        }}
        document.getElementById('searchInput').addEventListener('keypress', function(e) {{
            if (e.key === 'Enter') performSearch();
        }});
        </script>
        </body></html>
        """

    def _build_login_page(self, font_family: str, font_size: int, bg: str, fg: str, accent: str, card_bg: str) -> str:
        return f"""
        <html><head><meta charset='utf-8'><style>
        body {{ font-family: '{font_family}', sans-serif; margin: 0; padding: 0; background: {bg}; color: {fg}; min-height: 100vh; display: flex; flex-direction: column; }}
        .header {{ display: flex; justify-content: space-between; align-items: center; padding: 16px 24px; }}
        .header-btn {{ background: transparent; border: none; color: {accent}; cursor: pointer; font-weight: 600; text-decoration: underline; }}
        .main {{ flex: 1; display: flex; align-items: center; justify-content: center; padding: 24px; }}
        .card {{ width: min(400px, 100%); background: {card_bg}; border-radius: 12px; padding: 32px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); }}
        .title {{ font-size: {font_size + 8}px; font-weight: 700; margin: 0 0 24px 0; }}
        .form-group {{ margin-bottom: 16px; }}
        .form-label {{ font-size: {font_size - 2}px; font-weight: 600; margin-bottom: 6px; display: block; }}
        .form-input {{ width: 100%; padding: 10px; border: 1px solid #ccc; border-radius: 4px; font-size: {font_size}px; font-family: '{font_family}', sans-serif; box-sizing: border-box; }}
        .submit-btn {{ width: 100%; padding: 12px; background: {accent}; color: {card_bg}; border: none; border-radius: 4px; font-weight: 700; cursor: pointer; margin-top: 16px; }}
        .submit-btn:hover {{ opacity: 0.9; }}
        </style></head><body>
        <div class='header'>
            <button class='header-btn' onclick="navigateTo('pixgo://home')">← Home</button>
        </div>
        <div class='main'>
            <div class='card'>
                <h1 class='title'>Login</h1>
                <div class='form-group'>
                    <label class='form-label'>Email</label>
                    <input type='email' class='form-input' placeholder='your@email.com' />
                </div>
                <div class='form-group'>
                    <label class='form-label'>Password</label>
                    <input type='password' class='form-input' placeholder='••••••••' />
                </div>
                <button class='submit-btn' onclick="alert('Login não está implementado nesta versão')">Login</button>
            </div>
        </div>
        <script>
        function navigateTo(url) {{ window.location.href = url; }}
        </script>
        </body></html>
        """

    def _build_search_motor_page(self, font_family: str, font_size: int, bg: str, fg: str, accent: str, card_bg: str) -> str:
        return f"""
        <html><head><meta charset='utf-8'><style>
        body {{ font-family: '{font_family}', sans-serif; margin: 0; padding: 0; background: {bg}; color: {fg}; min-height: 100vh; display: flex; flex-direction: column; }}
        .header {{ display: flex; justify-content: space-between; align-items: center; padding: 16px 24px; }}
        .header-btn {{ background: transparent; border: none; color: {accent}; cursor: pointer; font-weight: 600; text-decoration: underline; }}
        .main {{ flex: 1; display: flex; align-items: center; justify-content: center; padding: 24px; }}
        .card {{ width: min(500px, 100%); background: {card_bg}; border-radius: 12px; padding: 32px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); }}
        .title {{ font-size: {font_size + 8}px; font-weight: 700; margin: 0 0 24px 0; }}
        .option {{ margin-bottom: 16px; padding: 12px; border: 2px solid #ddd; border-radius: 8px; cursor: pointer; transition: all 0.3s; }}
        .option:hover {{ border-color: {accent}; background: rgba(0,102,204,0.05); }}
        .option-title {{ font-weight: 700; margin-bottom: 4px; }}
        .option-desc {{ font-size: {font_size - 2}px; color: #666; }}
        </style></head><body>
        <div class='header'>
            <button class='header-btn' onclick="navigateTo('pixgo://home')">← Home</button>
        </div>
        <div class='main'>
            <div class='card'>
                <h1 class='title'>Search Motor</h1>
                <div class='option' onclick="setSearchMotor('google')">
                    <div class='option-title'>Google</div>
                    <div class='option-desc'>A busca mais popular e completa</div>
                </div>
                <div class='option' onclick="setSearchMotor('bing')">
                    <div class='option-title'>Bing</div>
                    <div class='option-desc'>Alternativa com visual único</div>
                </div>
                <div class='option' onclick="setSearchMotor('duckduckgo')">
                    <div class='option-title'>DuckDuckGo</div>
                    <div class='option-desc'>Privado e sem rastreamento</div>
                </div>
                <div class='option' onclick="setSearchMotor('wikipedia')">
                    <div class='option-title'>Wikipedia</div>
                    <div class='option-desc'>Enciclopédia online</div>
                </div>
            </div>
        </div>
        <script>
        function navigateTo(url) {{ window.location.href = url; }}
        function setSearchMotor(motor) {{
            alert('Motor de busca alterado para: ' + motor);
            navigateTo('pixgo://home');
        }}
        </script>
        </body></html>
        """

    def _build_developer_page(self, font_family: str, font_size: int, bg: str, fg: str, accent: str, card_bg: str) -> str:
        return f"""
        <html><head><meta charset='utf-8'><style>
        body {{ font-family: '{font_family}', sans-serif; margin: 0; padding: 0; background: {bg}; color: {fg}; min-height: 100vh; display: flex; flex-direction: column; }}
        .header {{ display: flex; justify-content: space-between; align-items: center; padding: 16px 24px; }}
        .header-btn {{ background: transparent; border: none; color: {accent}; cursor: pointer; font-weight: 600; text-decoration: underline; }}
        .main {{ flex: 1; display: flex; align-items: center; justify-content: center; padding: 24px; }}
        .card {{ width: min(600px, 100%); background: {card_bg}; border-radius: 12px; padding: 32px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); }}
        .title {{ font-size: {font_size + 8}px; font-weight: 700; margin: 0 0 16px 0; }}
        .section {{ margin-bottom: 24px; }}
        .section-title {{ font-size: {font_size + 2}px; font-weight: 700; margin-bottom: 8px; color: {accent}; }}
        .link {{ display: inline-block; color: {accent}; text-decoration: underline; cursor: pointer; margin-right: 12px; margin-bottom: 8px; }}
        .link:hover {{ opacity: 0.7; }}
        .description {{ font-size: {font_size - 2}px; line-height: 1.6; color: #666; }}
        </style></head><body>
        <div class='header'>
            <button class='header-btn' onclick="navigateTo('pixgo://home')">← Home</button>
        </div>
        <div class='main'>
            <div class='card'>
                <h1 class='title'>Pixlet - Developer Site</h1>
                
                <div class='section'>
                    <div class='section-title'>About Pixlet</div>
                    <div class='description'>Pixlet é um navegador leve baseado em PySide6 com foco em acessibilidade e personalização. Oferece uma experiência de navegação moderna com recursos de gerenciamento de senhas, histórico e bookmarks.</div>
                </div>
                
                <div class='section'>
                    <div class='section-title'>Resources</div>
                    <div class='link' onclick="openExternalLink('https://github.com/MCAI14/Pixlet-Go')">GitHub Repository</div>
                    <div class='link' onclick="openExternalLink('https://github.com/MCAI14/Pixlet-Go/issues')">Report Issues</div>
                    <div class='link' onclick="openExternalLink('https://github.com/MCAI14/Pixlet-Go/wiki')">Documentation</div>
                </div>
                
                <div class='section'>
                    <div class='section-title'>Features</div>
                    <div class='description'>• Navegação com abas<br/>• Gestor de senhas encriptadas<br/>• Histórico e bookmarks<br/>• Compatibilidade com media<br/>• Preenchimento automático de formulários<br/>• Temas personalizáveis</div>
                </div>
            </div>
        </div>
        <script>
        function navigateTo(url) {{ window.location.href = url; }}
        function openExternalLink(url) {{ 
            window.location.href = url; 
        }}
        </script>
        </body></html>
        """

    def _navigate_to_url(self, url: str):
        if url.startswith('pixgo://'):
            # Verificar se está online e redirecionar para versão real se disponível
            if is_online() and url in PIXLET_ONLINE_ROUTES:
                self.view.setUrl(QUrl(PIXLET_ONLINE_ROUTES[url]))
                return
            
            # Fallback: usar páginas internas quando offline ou rota não mapeada
            if url == 'pixgo://home':
                self.view.setHtml(self.build_special_html('home', self.personalization))
                return
            elif url == 'pixgo://login':
                self.view.setHtml(self.build_special_html('login', self.personalization))
                return
            elif url == 'pixgo://search-motor':
                self.view.setHtml(self.build_special_html('search-motor', self.personalization))
                return
            elif url == 'pixgo://developer':
                self.view.setHtml(self.build_special_html('developer', self.personalization))
                return
            
            self.view.setHtml(self.build_special_html('home', self.personalization))
            return
        self.view.setUrl(QUrl(url))

    def _on_feature_permission_requested(self, security_origin, feature):
        try:
            self.view.page().setFeaturePermission(
                security_origin,
                feature,
                QWebEnginePage.PermissionPolicy.PermissionGrantedByUser,
            )
        except Exception:
            pass

    def _on_permission_requested(self, permission):
        permission_type = getattr(permission, 'permissionType', None)
        if permission_type in (None,):
            return
        try:
            permission.grant()
        except Exception:
            pass

    def _apply_media_compat(self, url: str):
        if not self.compat_manager:
            return
        try:
            profile = self.view.page().profile()
            self.compat_manager.prepare_for_url(url, profile)
        except Exception:
            pass

    def navigate_to(self, url: str):
        self._apply_media_compat(url)
        self._navigate_to_url(url)

    def set_url(self, url: str):
        self.navigate_to(url)

    def url(self):
        return self.view.url().toString()


class HistoryManager:
    """Gerencia histórico de navegação com timestamps"""
    def __init__(self, base_path: str):
        self.history_file = os.path.join(base_path, 'history.json')
        self.history = self.load_history()

    def add_entry(self, url: str, title: str = ''):
        """Adiciona entrada ao histórico"""
        entry = {
            'url': url,
            'title': title,
            'timestamp': datetime.datetime.now().isoformat(),
            'visited': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        self.history.append(entry)
        self.save_history()

    def load_history(self) -> list:
        """Carrega histórico de ficheiro"""
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def save_history(self):
        """Guarda histórico em ficheiro"""
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.history, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def clear_history(self):
        """Limpa todo o histórico"""
        self.history = []
        self.save_history()

    def get_recent(self, limit: int = 50) -> list:
        """Retorna últimas entradas"""
        return sorted(self.history, key=lambda x: x.get('timestamp', ''), reverse=True)[:limit]


class BookmarksManager:
    """Gerencia bookmarks/favoritos"""
    def __init__(self, base_path: str):
        self.bookmarks_file = os.path.join(base_path, 'bookmarks.json')
        self.bookmarks = self.load_bookmarks()

    def add_bookmark(self, url: str, title: str):
        """Adiciona bookmark"""
        bookmark = {
            'url': url,
            'title': title,
            'added': datetime.datetime.now().isoformat()
        }
        self.bookmarks.append(bookmark)
        self.save_bookmarks()

    def remove_bookmark(self, url: str):
        """Remove bookmark por URL"""
        self.bookmarks = [b for b in self.bookmarks if b['url'] != url]
        self.save_bookmarks()

    def load_bookmarks(self) -> list:
        """Carrega bookmarks"""
        if os.path.exists(self.bookmarks_file):
            try:
                with open(self.bookmarks_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def save_bookmarks(self):
        """Guarda bookmarks"""
        try:
            with open(self.bookmarks_file, 'w', encoding='utf-8') as f:
                json.dump(self.bookmarks, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


class PasswordManager:
    """Gerencia senhas encriptadas"""
    def __init__(self, base_path: str):
        self.passwords_file = os.path.join(base_path, 'passwords.json')
        self.key_file = os.path.join(base_path, '.key')
        self.cipher = self._init_cipher()
        self.passwords = self.load_passwords()

    def _normalize_origin(self, origin: str) -> str:
        if not origin:
            return ''
        parsed = urlparse(origin)
        host = parsed.netloc or parsed.path or origin
        host = host.lower().replace('www.', '')
        return host

    def get_credentials_for_origin(self, origin: str) -> list:
        if not origin:
            return []
        normalized = self._normalize_origin(origin)
        results = []
        for entry in self.passwords:
            service = str(entry.get('service', '')).strip()
            if not service:
                continue
            service_norm = self._normalize_origin(service)
            if service_norm and (service_norm in normalized or normalized in service_norm):
                results.append(entry)
        return results

    def _init_cipher(self):
        """Inicializa encriptação Fernet"""
        if not Fernet:
            return None
        if os.path.exists(self.key_file):
            try:
                with open(self.key_file, 'rb') as f:
                    key = f.read()
                return Fernet(key)
            except Exception:
                return None
        else:
            try:
                key = Fernet.generate_key()
                with open(self.key_file, 'wb') as f:
                    f.write(key)
                return Fernet(key)
            except Exception:
                return None

    def add_password(self, service: str, username: str, password: str):
        """Adiciona senha encriptada"""
        if not self.cipher:
            raise Exception('Encriptação não disponível. Instale: pip install cryptography')
        
        encrypted = self.cipher.encrypt(password.encode()).decode()
        entry = {
            'service': service,
            'username': username,
            'password': encrypted,
            'added': datetime.datetime.now().isoformat()
        }
        self.passwords.append(entry)
        self.save_passwords()

    def get_password(self, service: str, username: str) -> str:
        """Recupera senha desencriptada"""
        if not self.cipher:
            return None
        for entry in self.passwords:
            if entry['service'] == service and entry['username'] == username:
                try:
                    decrypted = self.cipher.decrypt(entry['password'].encode()).decode()
                    return decrypted
                except Exception:
                    return None
        return None

    def remove_password(self, service: str, username: str):
        """Remove entrada de senha"""
        self.passwords = [p for p in self.passwords if not (p['service'] == service and p['username'] == username)]
        self.save_passwords()

    def load_passwords(self) -> list:
        """Carrega senhas"""
        if os.path.exists(self.passwords_file):
            try:
                with open(self.passwords_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def save_passwords(self):
        """Guarda senhas"""
        try:
            with open(self.passwords_file, 'w', encoding='utf-8') as f:
                json.dump(self.passwords, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Pixlet - Qt Browser')
        self.resize(1200, 800)
        self.clipboard = QGuiApplication.clipboard()

        # Simple settings (in-memory for now)
        self.settings = {
            'homepage': 'pixgo://home',
            'default_new_tab': 'pixgo://home',
            'font_family': 'Segoe UI',
            'font_size': 16,
            'high_contrast': False,
        }

        self.media_compat_manager = MediaCompatManager(storage_path=os.path.join(self.storage_base(), 'media_compat'))

        # Inicializar managers
        base_path = self.storage_base()
        self.history_manager = HistoryManager(base_path)
        self.bookmarks_manager = BookmarksManager(base_path)
        self.password_manager = PasswordManager(base_path)

        # Inicializar Firebase Sync (opcional)
        self.firebase_sync = None
        self.sync_enabled = False
        if FirebaseSync:
            try:
                self.firebase_sync = FirebaseSync()
            except Exception:
                self.firebase_sync = None

        # Status de conectividade
        self.online_status = is_online()
        
        # Menu bar (File / View / Settings)
        menubar = self.menuBar()
        file_menu = menubar.addMenu('File')
        new_tab_action = file_menu.addAction('New Tab')
        new_tab_action.triggered.connect(lambda: self.add_tab(self.settings.get('default_new_tab', 'about:blank')))
        file_menu.addSeparator()
        exit_action = file_menu.addAction('Exit')
        exit_action.triggered.connect(self.close)

        view_menu = menubar.addMenu('View')
        toggle_tabs_action = view_menu.addAction('Toggle Tab Bar')
        toggle_tabs_action.triggered.connect(self.toggle_tab_bar)

        tools_menu = menubar.addMenu('Tools')
        settings_action = tools_menu.addAction('Settings')
        settings_action.triggered.connect(self.open_settings)
        save_snapshot_action = tools_menu.addAction('Save Snapshot')
        save_snapshot_action.triggered.connect(self.save_settings_snapshot)
        tools_menu.addSeparator()
        history_action = tools_menu.addAction('View History')
        history_action.triggered.connect(self.open_history_dialog)
        bookmarks_action = tools_menu.addAction('Manage Bookmarks')
        bookmarks_action.triggered.connect(self.open_bookmarks_dialog)
        passwords_action = tools_menu.addAction('Manage Passwords')
        passwords_action.triggered.connect(self.open_passwords_dialog)
        # Disable passwords action if encryption is not available
        try:
            passwords_action.setEnabled(bool(self.password_manager.cipher))
            if not self.password_manager.cipher:
                passwords_action.setToolTip('cryptography not installed; pip install cryptography')
        except Exception:
            pass
        tools_menu.addSeparator()
        firebase_menu = tools_menu.addMenu('Firebase Sync')
        login_firebase = firebase_menu.addAction('Login to Firebase')
        login_firebase.triggered.connect(self.firebase_login)
        sync_now = firebase_menu.addAction('Sync Now')
        sync_now.triggered.connect(self.firebase_sync_now)
        # Disable Firebase actions if firebase client not available
        try:
            enabled = bool(self.firebase_sync)
            login_firebase.setEnabled(enabled)
            sync_now.setEnabled(enabled)
            if not enabled:
                login_firebase.setToolTip('pyrebase4 not installed or Firebase unavailable; pip install pyrebase4')
                sync_now.setToolTip('pyrebase4 not installed or Firebase unavailable; pip install pyrebase4')
        except Exception:
            pass
        tools_menu.addSeparator()
        open_data_action = tools_menu.addAction('Open Data Folder')
        open_data_action.triggered.connect(self.open_data_folder)

        # Status bar
        self.setStatusBar(QStatusBar(self))
        self.update_connectivity_status()
        
        # Timer para verificar conectividade a cada 5 segundos
        self.connectivity_timer = QTimer(self)
        self.connectivity_timer.timeout.connect(self.update_connectivity_status)
        self.connectivity_timer.start(5000)  # 5 segundos

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.on_tab_changed)
        self.setCentralWidget(self.tabs)

        # Toolbar
        navtb = QToolBar('Navigation')
        self.addToolBar(navtb)

        back_btn = QAction('←', self)
        back_btn.triggered.connect(self.go_back)
        navtb.addAction(back_btn)

        forward_btn = QAction('→', self)
        forward_btn.triggered.connect(self.go_forward)
        navtb.addAction(forward_btn)

        reload_btn = QAction('⟲', self)
        reload_btn.triggered.connect(self.reload)
        navtb.addAction(reload_btn)

        new_btn = QAction('＋', self)
        new_btn.triggered.connect(self.add_tab)
        navtb.addAction(new_btn)

        navtb.addSeparator()

        bookmark_btn = QAction('⭐', self)
        bookmark_btn.triggered.connect(self.add_current_to_bookmarks)
        navtb.addAction(bookmark_btn)

        navtb.addSeparator()

        self.urlbar = QLineEdit()
        self.urlbar.returnPressed.connect(self.navigate_to_url)
        navtb.addWidget(self.urlbar)

        go_btn = QAction('Ir', self)
        go_btn.triggered.connect(self.navigate_to_url)
        navtb.addAction(go_btn)

        # Primeira aba
        self.add_tab(self.settings.get('homepage', 'pixgo://home'))

    def _inject_password_helpers(self, view):
        if not view:
            return
        try:
            page = view.page()
            page.javaScriptConsoleMessage.connect(lambda level, message, line, source: None)
        except Exception:
            pass

    def _apply_clipboard_sync(self, view):
        if not view:
            return
        try:
            page = view.page()
            page.profile().setPersistentCookiesPolicy(page.profile().PersistentCookiesPolicy.NoPersistentCookies)
        except Exception:
            pass

        # Load persisted settings if available
        try:
            self.load_latest_settings()
        except Exception:
            # ignore load errors
            pass

    def add_tab(self, url: str = 'pixgo://home'):
        tab = BrowserTab(url, compat_manager=self.media_compat_manager, personalization=self.settings)
        index = self.tabs.addTab(tab, 'Nova Aba')
        self._inject_password_helpers(tab.view)
        self._apply_clipboard_sync(tab.view)
        tab.view.loadFinished.connect(lambda ok, view=tab.view: self._handle_page_ready(ok, view))
        self.tabs.setCurrentIndex(index)
        # atualizar título quando mudar
        tab.view.titleChanged.connect(lambda t, i=index: self.tabs.setTabText(i, t))
        tab.view.urlChanged.connect(lambda q, i=index: self.on_url_changed(i, q))
        # Update status when load finished
        tab.view.loadFinished.connect(lambda ok, i=index: self.statusBar().showMessage(f'Carregada: {tab.view.url().toString()}' if ok else 'Erro ao carregar'))
        # Adicionar ao histórico quando a página carrega
        tab.view.loadFinished.connect(lambda ok, i=index: self._record_history(i) if ok else None)

    def close_tab(self, i):
        if self.tabs.count() < 2:
            # não fechar a última aba
            return
        self.tabs.removeTab(i)

    def update_connectivity_status(self):
        """Verifica e atualiza o status de conectividade"""
        prev_status = self.online_status
        self.online_status = is_online()
        
        # Atualizar barra de status
        status_text = '🟢 Online | Usando páginas reais (pixlet.netlify.app)' if self.online_status else '🔴 Offline | Usando páginas internas'
        self.statusBar().showMessage(status_text)
        
        # Se mudou de offline para online, avisar o utilizador
        if not prev_status and self.online_status:
            self.append_status('Conectado à internet! Usando páginas do pixlet.netlify.app')
        elif prev_status and not self.online_status:
            self.append_status('Desconectado! Usando páginas internas (offline mode)')

    def current_browser(self) -> QWebEngineView:
        widget = self.tabs.currentWidget()
        if widget:
            return widget.view
        return None

    def navigate_to_url(self):
        url_text = self.urlbar.text().strip()
        if not url_text:
            return

        if url_text.startswith('pixgo://'):
            current_tab = self.tabs.currentWidget()
            if current_tab and hasattr(current_tab, 'navigate_to'):
                current_tab.navigate_to(url_text)
            else:
                self.add_tab(url_text)
            return

        if not url_text.startswith(('http://', 'https://', 'about:')):
            url_text = 'https://' + url_text
        view = self.current_browser()
        if view:
            view.setUrl(QUrl(url_text))

    @Slot()
    def go_back(self):
        view = self.current_browser()
        if view and view.history().canGoBack():
            view.back()

    @Slot()
    def go_forward(self):
        view = self.current_browser()
        if view and view.history().canGoForward():
            view.forward()

    @Slot()
    def reload(self):
        view = self.current_browser()
        if view:
            view.reload()

    def _handle_page_ready(self, ok, view):
        if not ok or not view:
            return
        self._apply_password_autofill(view)
        self._ensure_media_permissions(view)
        self._sync_clipboard_from_page(view)

    def _apply_password_autofill(self, view):
        if not view:
            return
        try:
            url = view.url().toString()
            creds = self.password_manager.get_credentials_for_origin(url)
            if not creds:
                return
            username = ''
            password = ''
            for entry in creds:
                username = entry.get('username', '')
                password = entry.get('password', '')
                if self.password_manager.cipher:
                    try:
                        password = self.password_manager.cipher.decrypt(password.encode()).decode()
                    except Exception:
                        password = ''
                if username and password:
                    break
            if not username or not password:
                return
            script = f"""
            (function() {{
                const usernameValue = {json.dumps(username)};
                const passwordValue = {json.dumps(password)};
                const candidates = [
                    'input[type="email" i]',
                    'input[name*="email" i]',
                    'input[name*="user" i]',
                    'input[name*="login" i]',
                    'input[id*="email" i]',
                    'input[id*="user" i]',
                    'input[id*="login" i]'
                ];
                const passwordCandidates = ['input[type="password" i]'];
                function setValue(selector, value) {{
                    const el = document.querySelector(selector);
                    if (!el) return false;
                    el.value = value;
                    el.dispatchEvent(new Event('input', {{bubbles: true}}));
                    el.dispatchEvent(new Event('change', {{bubbles: true}}));
                    return true;
                }}
                let filled = false;
                for (const selector of candidates) {{
                    if (setValue(selector, usernameValue)) {{ filled = true; break; }}
                }}
                for (const selector of passwordCandidates) {{
                    if (setValue(selector, passwordValue)) {{ break; }}
                }}
                return filled;
            }})();
            """
            view.page().runJavaScript(script)
            self.append_status(f'Credenciais preenchidas para {url}')
        except Exception:
            pass

    def _ensure_media_permissions(self, view):
        if not view:
            return
        try:
            page = view.page()
            profile = page.profile()
            self.media_compat_manager.prepare_for_url(view.url().toString(), profile)
            origin = view.url()
            if not origin.isValid():
                return
            for feature in [
                QWebEnginePage.Feature.MediaAudioCapture,
                QWebEnginePage.Feature.MediaVideoCapture,
                QWebEnginePage.Feature.MediaAudioVideoCapture,
                QWebEnginePage.Feature.ClipboardReadWrite,
            ]:
                try:
                    page.setFeaturePermission(origin, feature, QWebEnginePage.PermissionPolicy.PermissionGrantedByUser)
                except Exception:
                    pass
        except Exception:
            pass

    def _sync_clipboard_from_page(self, view):
        if not view:
            return
        try:
            page = view.page()
            script = """
            (function(){
                if (!navigator.clipboard || !navigator.clipboard.writeText) return;
                const originalWrite = navigator.clipboard.writeText.bind(navigator.clipboard);
                navigator.clipboard.writeText = function(text){
                    window.__pixletClipboardText = String(text);
                    return originalWrite(text);
                };
                const originalRead = navigator.clipboard.readText.bind(navigator.clipboard);
                navigator.clipboard.readText = function(){
                    return Promise.resolve(window.__pixletClipboardText || originalRead());
                };
            })();
            """
            page.runJavaScript(script)
        except Exception:
            pass

    def on_tab_changed(self, i):
        view = self.current_browser()
        if view:
            self.urlbar.setText(view.url().toString())
            self.setWindowTitle(view.title())
            self.statusBar().showMessage(f'Página: {view.url().toString()}')
            self._apply_password_autofill(view)
            self._sync_clipboard_from_page(view)

    def on_url_changed(self, index, qurl):
        if index == self.tabs.currentIndex():
            self.urlbar.setText(qurl.toString())

    def toggle_tab_bar(self):
        bar = self.tabs.tabBar()
        visible = bar.isVisible()
        bar.setVisible(not visible)

    def open_settings(self):
        dlg = SettingsDialog(self, self.settings)
        if dlg.exec() == QDialog.Accepted:
            # update settings
            self.settings.update(dlg.get_values())
            self.append_status('Definições atualizadas')
            # persist immediately
            try:
                self.save_settings_snapshot()
            except Exception:
                pass

    def append_status(self, text: str):
        self.statusBar().showMessage(text, 5000)

    def storage_base(self) -> str:
        root = os.path.dirname(os.path.abspath(__file__))
        base = os.path.join(root, 'local_data')
        os.makedirs(base, exist_ok=True)
        return base

    def todays_folder(self) -> str:
        base = self.storage_base()
        dname = datetime.date.today().isoformat()
        folder = os.path.join(base, dname)
        os.makedirs(folder, exist_ok=True)
        return folder

    def save_settings_snapshot(self):
        folder = self.todays_folder()
        ts = datetime.datetime.now().strftime('%Y-%m-%d_%H%M%S')
        fname = os.path.join(folder, f'settings_{ts}.json')
        data = {
            'settings': self.settings,
            'tabs': [self.tabs.widget(i).view.url().toString() for i in range(self.tabs.count())],
            'saved_at': ts
        }
        with open(fname, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        # also update current.json for quick load
        try:
            self.save_current_settings()
        except Exception:
            pass
        self.append_status(f'Snapshot guardado em {fname}')

    def load_latest_settings(self):
        # Prefer explicit current.json if present
        cur = os.path.join(self.storage_base(), 'current.json')
        if os.path.exists(cur):
            try:
                with open(cur, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                s = data.get('settings') if isinstance(data, dict) else None
                if s:
                    self.settings.update(s)
                    self.append_status(f'Definições carregadas de {cur}')
                    return
            except Exception:
                pass

        base = self.storage_base()
        # find latest date folder
        dates = [d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))]
        if not dates:
            return
        dates.sort()
        latest = dates[-1]
        folder = os.path.join(base, latest)
        # find latest settings file
        files = [f for f in os.listdir(folder) if f.startswith('settings_') and f.endswith('.json')]
        if not files:
            return
        files.sort()
        latest_file = os.path.join(folder, files[-1])
        with open(latest_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        s = data.get('settings')
        if s:
            self.settings.update(s)
            self.append_status(f'Definições carregadas de {latest_file}')

    def save_current_settings(self):
        cur = os.path.join(self.storage_base(), 'current.json')
        data = {
            'settings': self.settings,
            'saved_at': datetime.datetime.now().isoformat()
        }
        with open(cur, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load_current_settings(self):
        cur = os.path.join(self.storage_base(), 'current.json')
        if not os.path.exists(cur):
            return False
        try:
            with open(cur, 'r', encoding='utf-8') as f:
                data = json.load(f)
            s = data.get('settings')
            if s:
                self.settings.update(s)
                self.append_status(f'Definições carregadas de {cur}')
                return True
        except Exception:
            pass
        return False

    def open_data_folder(self):
        path = self.storage_base()
        try:
            if sys.platform.startswith('win'):
                os.startfile(path)
            elif sys.platform == 'darwin':
                subprocess.run(['open', path])
            else:
                subprocess.run(['xdg-open', path])
        except Exception as e:
            QMessageBox.warning(self, 'Erro', f'Falha ao abrir a pasta de dados: {e}')

    def _record_history(self, index: int):
        """Registar página visitada no histórico"""
        if index < self.tabs.count():
            tab = self.tabs.widget(index)
            if tab:
                url = tab.view.url().toString()
                title = tab.view.title()
                if url and not url.startswith('about:'):
                    self.history_manager.add_entry(url, title)

    def add_current_to_bookmarks(self):
        """Adiciona página atual aos bookmarks"""
        view = self.current_browser()
        if not view:
            QMessageBox.warning(self, 'Erro', 'Nenhuma aba aberta')
            return
        url = view.url().toString()
        title = view.title()
        if not url:
            QMessageBox.warning(self, 'Erro', 'URL vazia')
            return
        try:
            self.bookmarks_manager.add_bookmark(url, title)
            self.append_status(f'Bookmark guardado: {title}')
        except Exception as e:
            QMessageBox.critical(self, 'Erro', f'Falha ao guardar bookmark: {e}')

    def open_history_dialog(self):
        """Abre diálogo de histórico"""
        dlg = HistoryDialog(self, self.history_manager)
        if dlg.exec() == QDialog.Accepted:
            url = dlg.get_selected_url()
            if url:
                self.add_tab(url)

    def open_bookmarks_dialog(self):
        """Abre diálogo de bookmarks"""
        dlg = BookmarksDialog(self, self.bookmarks_manager)
        if dlg.exec() == QDialog.Accepted:
            url = dlg.get_selected_url()
            if url:
                self.add_tab(url)

    def open_passwords_dialog(self):
        """Abre diálogo de senhas"""
        dlg = PasswordsDialog(self, self.password_manager)
        dlg.exec()

    def firebase_login(self):
        """Abre diálogo de login Firebase"""
        if not self.firebase_sync:
            QMessageBox.warning(self, 'Firebase', 'Firebase não disponível.\nInstale: pip install pyrebase4')
            return
        
        dlg = FirebaseLoginDialog(self, self.firebase_sync)
        if dlg.exec() == QDialog.Accepted:
            self.sync_enabled = True
            self.append_status('Conectado ao Firebase ✅')
            # Sincronizar automaticamente após login
            self.firebase_sync_now()

    def firebase_sync_now(self):
        """Sincroniza dados com Firebase agora"""
        if not self.firebase_sync or not self.sync_enabled:
            QMessageBox.warning(self, 'Firebase', 'Não autenticado no Firebase')
            return
        
        try:
            # Sincronizar histórico
            self.firebase_sync.sync_history(self.history_manager.history)
            # Sincronizar bookmarks
            self.firebase_sync.sync_bookmarks(self.bookmarks_manager.bookmarks)
            # Sincronizar senhas
            self.firebase_sync.sync_passwords(self.password_manager.passwords)
            
            self.append_status('Sincronização completa ✅')
            QMessageBox.information(self, 'Sucesso', 'Dados sincronizados com Firebase')
        except Exception as e:
            QMessageBox.critical(self, 'Erro', f'Falha ao sincronizar: {e}')


class SettingsDialog(QDialog):
    def __init__(self, parent=None, current_settings=None):
        super().__init__(parent)
        self.setWindowTitle('Settings')
        self.setModal(True)
        self.current = dict(current_settings or {})

        form = QFormLayout(self)
        self.home_edit = QLineEdit(self.current.get('homepage', 'pixgo://home'))
        form.addRow('Homepage:', self.home_edit)

        self.newtab_edit = QLineEdit(self.current.get('default_new_tab', 'pixgo://home'))
        form.addRow('Default new tab:', self.newtab_edit)

        self.font_family_edit = QLineEdit(self.current.get('font_family', 'Segoe UI'))
        form.addRow('Font family:', self.font_family_edit)

        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(10, 28)
        self.font_size_spin.setValue(int(self.current.get('font_size', 16)))
        form.addRow('Font size:', self.font_size_spin)

        self.high_contrast_check = QCheckBox('High contrast mode')
        self.high_contrast_check.setChecked(bool(self.current.get('high_contrast', False)))
        form.addRow('', self.high_contrast_check)

        # Buttons
        btns = QWidget()
        btn_layout = QVBoxLayout(btns)
        save_btn = QPushButton('Save')
        save_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton('Cancel')
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(save_btn)
        btn_layout.addWidget(cancel_btn)
        form.addRow(btns)

    def get_values(self):
        return {
            'homepage': self.home_edit.text().strip(),
            'default_new_tab': self.newtab_edit.text().strip(),
            'font_family': self.font_family_edit.text().strip() or 'Segoe UI',
            'font_size': int(self.font_size_spin.value()),
            'high_contrast': bool(self.high_contrast_check.isChecked()),
        }


class HistoryDialog(QDialog):
    """Diálogo para visualizar histórico"""
    def __init__(self, parent=None, history_manager=None):
        super().__init__(parent)
        self.setWindowTitle('Histórico de Navegação')
        self.setGeometry(100, 100, 700, 500)
        self.history_manager = history_manager
        self.selected_url = None

        layout = QVBoxLayout(self)
        
        label = QLabel('Clique num item para abrir, ou feche para cancelar:')
        layout.addWidget(label)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self.on_item_selected)
        layout.addWidget(self.list_widget)

        # Carregar histórico
        if history_manager:
            for entry in history_manager.get_recent(100):
                url = entry.get('url', '')
                title = entry.get('title', 'Sem título')
                visited = entry.get('visited', '')
                item_text = f"{title}\n{url}\n({visited})"
                item = QListWidgetItem(item_text)
                item.setData(256, url)  # Guardar URL em role 256
                self.list_widget.addItem(item)

        # Botões
        btn_layout = QHBoxLayout()
        open_btn = QPushButton('Abrir')
        open_btn.clicked.connect(self.on_item_selected)
        clear_btn = QPushButton('Limpar Histórico')
        clear_btn.clicked.connect(self.clear_all)
        close_btn = QPushButton('Fechar')
        close_btn.clicked.connect(self.reject)
        btn_layout.addWidget(open_btn)
        btn_layout.addWidget(clear_btn)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

    def on_item_selected(self):
        """Abre URL selecionada"""
        item = self.list_widget.currentItem()
        if item:
            self.selected_url = item.data(256)
            self.accept()

    def clear_all(self):
        """Limpa histórico"""
        reply = QMessageBox.question(self, 'Confirmar', 'Deseja limpar todo o histórico?',
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            if self.history_manager:
                self.history_manager.clear_history()
            self.list_widget.clear()
            QMessageBox.information(self, 'Sucesso', 'Histórico limpo')

    def get_selected_url(self):
        return self.selected_url


class BookmarksDialog(QDialog):
    """Diálogo para gerir bookmarks"""
    def __init__(self, parent=None, bookmarks_manager=None):
        super().__init__(parent)
        self.setWindowTitle('Bookmarks')
        self.setGeometry(100, 100, 700, 500)
        self.bookmarks_manager = bookmarks_manager
        self.selected_url = None

        layout = QVBoxLayout(self)

        label = QLabel('Bookmarks guardados:')
        layout.addWidget(label)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self.on_item_selected)
        layout.addWidget(self.list_widget)

        # Carregar bookmarks
        if bookmarks_manager:
            for bookmark in bookmarks_manager.bookmarks:
                url = bookmark.get('url', '')
                title = bookmark.get('title', 'Sem título')
                item_text = f"{title}\n{url}"
                item = QListWidgetItem(item_text)
                item.setData(256, url)
                self.list_widget.addItem(item)

        # Botões
        btn_layout = QHBoxLayout()
        open_btn = QPushButton('Abrir')
        open_btn.clicked.connect(self.on_item_selected)
        delete_btn = QPushButton('Remover')
        delete_btn.clicked.connect(self.remove_selected)
        close_btn = QPushButton('Fechar')
        close_btn.clicked.connect(self.reject)
        btn_layout.addWidget(open_btn)
        btn_layout.addWidget(delete_btn)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

    def on_item_selected(self):
        """Abre bookmark selecionado"""
        item = self.list_widget.currentItem()
        if item:
            self.selected_url = item.data(256)
            self.accept()

    def remove_selected(self):
        """Remove bookmark selecionado"""
        item = self.list_widget.currentItem()
        if item:
            url = item.data(256)
            if self.bookmarks_manager:
                self.bookmarks_manager.remove_bookmark(url)
            self.list_widget.takeItem(self.list_widget.row(item))
            QMessageBox.information(self, 'Sucesso', 'Bookmark removido')

    def get_selected_url(self):
        return self.selected_url


class PasswordsDialog(QDialog):
    """Diálogo para gerir senhas encriptadas"""
    def __init__(self, parent=None, password_manager=None):
        super().__init__(parent)
        self.setWindowTitle('Gestor de Senhas')
        self.setGeometry(100, 100, 800, 500)
        self.password_manager = password_manager

        layout = QVBoxLayout(self)

        if not password_manager.cipher:
            warning = QLabel('⚠️ Encriptação não disponível.\nInstale: pip install cryptography')
            layout.addWidget(warning)
            close_btn = QPushButton('Fechar')
            close_btn.clicked.connect(self.accept)
            layout.addWidget(close_btn)
            return

        label = QLabel('Senhas guardadas (encriptadas):')
        layout.addWidget(label)

        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(3)
        self.table_widget.setHorizontalHeaderLabels(['Serviço', 'Utilizador', ''])
        header = self.table_widget.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        layout.addWidget(self.table_widget)

        # Carregar senhas
        if password_manager:
            for i, pwd in enumerate(password_manager.passwords):
                self.table_widget.insertRow(i)
                service = QTableWidgetItem(pwd.get('service', ''))
                username = QTableWidgetItem(pwd.get('username', ''))
                delete_btn = QPushButton('Apagar')
                delete_btn.clicked.connect(lambda checked, row=i: self.delete_password(row))
                self.table_widget.setItem(i, 0, service)
                self.table_widget.setItem(i, 1, username)
                self.table_widget.setCellWidget(i, 2, delete_btn)

        # Formulário para adicionar nova senha
        form_layout = QFormLayout()
        self.service_edit = QLineEdit()
        self.username_edit = QLineEdit()
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        form_layout.addRow('Serviço:', self.service_edit)
        form_layout.addRow('Utilizador:', self.username_edit)
        form_layout.addRow('Senha:', self.password_edit)
        layout.addLayout(form_layout)

        # Botões
        btn_layout = QHBoxLayout()
        add_btn = QPushButton('Adicionar Senha')
        add_btn.clicked.connect(self.add_password)
        close_btn = QPushButton('Fechar')
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

    def add_password(self):
        """Adiciona nova senha"""
        service = self.service_edit.text().strip()
        username = self.username_edit.text().strip()
        password = self.password_edit.text().strip()

        if not all([service, username, password]):
            QMessageBox.warning(self, 'Erro', 'Todos os campos são obrigatórios')
            return

        try:
            self.password_manager.add_password(service, username, password)
            QMessageBox.information(self, 'Sucesso', 'Senha adicionada')
            self.service_edit.clear()
            self.username_edit.clear()
            self.password_edit.clear()
            # Recarregar tabela
            self.refresh_table()
        except Exception as e:
            QMessageBox.critical(self, 'Erro', f'Falha ao adicionar senha: {e}')

    def delete_password(self, row: int):
        """Remove senha da linha especificada"""
        service = self.table_widget.item(row, 0).text()
        username = self.table_widget.item(row, 1).text()
        reply = QMessageBox.question(self, 'Confirmar',
                                    f'Deseja apagar a senha para {service}/{username}?',
                                    QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.password_manager.remove_password(service, username)
            self.refresh_table()
            QMessageBox.information(self, 'Sucesso', 'Senha removida')

    def refresh_table(self):
        """Recarrega tabela de senhas"""
        self.table_widget.setRowCount(0)
        if self.password_manager:
            for i, pwd in enumerate(self.password_manager.passwords):
                self.table_widget.insertRow(i)
                service = QTableWidgetItem(pwd.get('service', ''))
                username = QTableWidgetItem(pwd.get('username', ''))
                delete_btn = QPushButton('Apagar')
                delete_btn.clicked.connect(lambda checked, row=i: self.delete_password(row))
                self.table_widget.setItem(i, 0, service)
                self.table_widget.setItem(i, 1, username)
                self.table_widget.setCellWidget(i, 2, delete_btn)


class FirebaseLoginDialog(QDialog):
    """Diálogo de login Firebase"""
    def __init__(self, parent=None, firebase_sync=None):
        super().__init__(parent)
        self.setWindowTitle('Firebase Login')
        self.setGeometry(100, 100, 400, 250)
        self.firebase_sync = firebase_sync
        self.logged_in = False

        layout = QVBoxLayout(self)

        label = QLabel('Login com email e senha\npara sincronizar dados com a cloud')
        layout.addWidget(label)

        form_layout = QFormLayout()
        self.email_edit = QLineEdit()
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        form_layout.addRow('Email:', self.email_edit)
        form_layout.addRow('Senha:', self.password_edit)
        layout.addLayout(form_layout)

        # Botões
        btn_layout = QHBoxLayout()
        login_btn = QPushButton('Login')
        login_btn.clicked.connect(self.do_login)
        register_btn = QPushButton('Registar')
        register_btn.clicked.connect(self.do_register)
        cancel_btn = QPushButton('Cancelar')
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(login_btn)
        btn_layout.addWidget(register_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

    def do_login(self):
        """Faz login Firebase"""
        email = self.email_edit.text().strip()
        password = self.password_edit.text().strip()

        if not email or not password:
            QMessageBox.warning(self, 'Erro', 'Email e senha são obrigatórios')
            return

        try:
            if self.firebase_sync.login(email, password):
                QMessageBox.information(self, 'Sucesso', f'Bem-vindo, {email}!')
                self.logged_in = True
                self.accept()
            else:
                QMessageBox.warning(self, 'Erro', 'Login falhou')
        except Exception as e:
            QMessageBox.critical(self, 'Erro', f'Falha no login: {e}')

    def do_register(self):
        """Registra novo utilizador Firebase"""
        email = self.email_edit.text().strip()
        password = self.password_edit.text().strip()

        if not email or not password:
            QMessageBox.warning(self, 'Erro', 'Email e senha são obrigatórios')
            return

        try:
            if self.firebase_sync.register(email, password):
                QMessageBox.information(self, 'Sucesso', 'Conta criada! Faça login agora.')
                self.do_login()
            else:
                QMessageBox.warning(self, 'Erro', 'Registo falhou (email pode já existir)')
        except Exception as e:
            QMessageBox.critical(self, 'Erro', f'Falha no registo: {e}')


def main():
    try:
        app = QApplication(sys.argv)
    except Exception as e:
        print('Erro ao criar QApplication:', e)
        return

    window = MainWindow()
    window.show()
    try:
        sys.exit(app.exec())
    except Exception as e:
        print('Erro no loop do app:', e)


if __name__ == '__main__':
    main()
