import sys
import os
import asyncio
import aiofiles
import httpx
import ujson as json
import requests
from PySide6.QtGui import QStandardItemModel, QStandardItem, QPixmap, QIcon
from PySide6.QtCore import QBuffer, QIODevice
import base64
import zlib
import pygob
import collections
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
import threading
import re

# Add current directory to path to find pygob
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QTextEdit, QLabel, QFrame,
    QMessageBox, QGraphicsDropShadowEffect, QCompleter, QRadioButton,
    QFileDialog
)
from PySide6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QTimer, QThread, Signal, QRect, QStringListModel
from PySide6.QtGui import QFont, QColor, QPalette

HEADERS = {"User-Agent": "Mozilla/5.0"}

# Dark theme QSS
DARK_THEME_QSS = """
QMainWindow {
    background-color: #1a1a1a;
    color: #ffffff;
}

#card {
    background-color: #2d2d2d;
    border-radius: 15px;
    border: 1px solid #444444;
    padding: 20px;
}

QLineEdit {
    background-color: #3a3a3a;
    color: #ffffff;
    border: 2px solid #555555;
    border-radius: 10px;
    padding: 10px;
    font-size: 14px;
    font-family: 'Segoe UI', sans-serif;
}

QLineEdit:focus {
    border-color: #00aaff;
}

QComboBox {
    background-color: #3a3a3a;
    color: #ffffff;
    border: 2px solid #555555;
    border-radius: 10px;
    padding: 10px;
    font-size: 14px;
    font-family: 'Segoe UI', sans-serif;
}

QComboBox::drop-down {
    border: none;
}

QComboBox::down-arrow {
    image: none;
}

QComboBox QAbstractItemView {
    background-color: #3a3a3a;
    color: #ffffff;
    border: 1px solid #555555;
    selection-background-color: #00aaff;
}

QPushButton {
    background-color: #00aaff;
    color: #ffffff;
    border: none;
    border-radius: 10px;
    padding: 15px 30px;
    font-size: 16px;
    font-weight: bold;
    font-family: 'Segoe UI', sans-serif;
}

QPushButton:hover {
    background-color: #0088cc;
}

QPushButton:pressed {
    background-color: #006699;
}

QTextEdit {
    background-color: rgba(58, 58, 58, 0.8);
    color: #ffffff;
    border: 1px solid #555555;
    border-radius: 5px;
    font-family: 'Courier New', monospace;
    font-size: 10px;
}

QLabel {
    color: #cccccc;
    font-family: 'Segoe UI', sans-serif;
}
"""

# Core logic functions (copied from original)
def stack_error(exception: Exception) -> str:
    import traceback
    return ''.join(traceback.format_exception(type(exception), exception, exception.__traceback__))

def csharp_gzip(b64_string):
    compressed_data = base64.b64decode(b64_string)
    if len(compressed_data) <= 18:
        raise ValueError("Data too short to be gzip format")
    decompressor = zlib.decompressobj(-zlib.MAX_WBITS)
    decompressed_data = decompressor.decompress(compressed_data[10:])
    decompressed_data += decompressor.flush()
    return decompressed_data.decode('utf-8')

async def fetch_info(client, url, headers=None):
    try:
        r = await client.get(url, headers=headers)
        if r.status_code == 200:
            return r.json()
        return None
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None

async def get_content(client, url):
    try:
        r = await client.get(url)
        if r.status_code == 200:
            return r.read()
        return None
    except Exception as e:
        print(f"Error fetching content {url}: {e}")
        return None

async def symmetric_decrypt(key, ciphertext):
    try:
        iv = ciphertext[:AES.block_size]
        data = ciphertext[AES.block_size:]
        cipher_ecb = AES.new(key, AES.MODE_ECB)
        iv = cipher_ecb.decrypt(iv)
        cipher_cbc = AES.new(key, AES.MODE_CBC, iv)
        decrypted = cipher_cbc.decrypt(data)
        return unpad(decrypted, AES.block_size)
    except Exception as e:
        print(f"Decrypt error: {e}")
        return None

async def xor_decrypt(key, ciphertext):
    try:
        decrypted = bytearray(len(ciphertext))
        for i in range(len(ciphertext)):
            decrypted[i] = ciphertext[i] ^ key[i % len(key)]
        return bytes(decrypted)
    except Exception as e:
        print(f"XOR Decrypt error: {e}")
        return None

async def get_keys_from_luckygametools(client, app_id):
    repo = "luckygametools/steam-cfg"
    print(f"Searching {repo} for AppID {app_id}...")

    # 1. Get file list
    url = f'https://api.github.com/repos/{repo}/contents/steamdb2/{app_id}'
    r_json = await fetch_info(client, url)

    if not r_json or not isinstance(r_json, list):
        print("AppID not found in luckygametools.")
        return {}

    # 2. Find 00000encrypt.dat
    path = None
    for item in r_json:
        if item['name'] == '00000encrypt.dat':
            path = item['path']
            break

    if not path:
        print("00000encrypt.dat not found.")
        return {}

    # 3. Download and decrypt
    # Construct raw url
    raw_url = f'https://raw.githubusercontent.com/{repo}/main/{path}'
    content = await get_content(client, raw_url)

    if not content:
        print("Failed to download encrypted data.")
        return {}

    content_dec = await symmetric_decrypt(b" s  t  e  a  m  ", content)
    if not content_dec: return {}
    
    content_dec = await xor_decrypt(b"hail", content_dec)
    if not content_dec: return {}

    # 4. Parse GOB
    try:
        content_gob = list(pygob.load_all(bytes(content_dec)))
        print(f"GOB data length: {len(content_gob)}")
        print(f"GOB data types: {[type(x) for x in content_gob]}")
        
        # Try to find the Depots list dynamically or assume index
        # In the original script: AppInfo = ['Appid','Licenses', 'App', 'Depots', 'EncryptedAppTicket', 'AppOwnershipTicket']
        # Depots is index 3.
        
        depots_list = None
        if len(content_gob) == 1:
             # It's a single struct
             app_info_obj = content_gob[0]
             if hasattr(app_info_obj, 'Depots'):
                 depots_list = app_info_obj.Depots
        
        if not depots_list and len(content_gob) >= 4:
             # Check if index 3 looks like a list of structs
             if isinstance(content_gob[3], list):
                 depots_list = content_gob[3]
        
        if not depots_list:
            print("Could not find Depots list in GOB data.")
            return {}

        keys = {}
        for depot in depots_list:
            if hasattr(depot, 'Decryptkey') and hasattr(depot, 'Id'):
                keys[depot.Id] = depot.Decryptkey.hex()
        
        return keys
    except Exception as e:
        print(f"Error parsing GOB data: {e}")
        import traceback
        traceback.print_exc()
        return {}

async def generate_lua(app_id, filename, save_path):
    print(f"Generating Lua script for {app_id}...")

    async with httpx.AsyncClient(trust_env=True, verify=False) as client:
        keys = await get_keys_from_luckygametools(client, app_id)

        if not keys:
            raise ValueError("No decryption keys found for this AppID. Unable to generate Lua script.")

        print(f"Found {len(keys)} keys.")

        # Generate Lua content
        lua_content = []
        lua_content.append(f"addappid({app_id})")

        for depot_id, key in keys.items():
            lua_content.append(f'addappid({depot_id},0,"{key}")')

        output_file = os.path.join(save_path, f"{filename}.lua")
        async with aiofiles.open(output_file, "w", encoding="utf-8") as f:
            await f.write("\n".join(lua_content) + "\n")

        print(f"Successfully generated {output_file}")
        print("Content:")
        print("\n".join(lua_content))

        return "\n".join(lua_content)

def get_suggestions(term):
    url = f"https://store.steampowered.com/search/suggest?term={term}&f=games&cc=US&l=english"
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=5)
        if r.status_code == 200:
            html = r.text
            matches = re.findall(r'data-ds-appid="(\d+)".*?<div class="match_name">(.*?)</div>', html, re.S)
            results = []
            for appid, name in matches:
                results.append({
                    "appid": int(appid),
                    "name": name.strip(),
                })
            return results[:6]
    except:
        pass
    return []

# Worker thread for async tasks
class Worker(QThread):
    finished = Signal(object)
    error = Signal(str)

    def __init__(self, func, *args):
        super().__init__()
        self.func = func
        self.args = args

    def run(self):
        try:
            result = asyncio.run(self.func(*self.args))
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))

# Worker for sync tasks
class SyncWorker(QThread):
    finished = Signal(object)
    error = Signal(str)

    def __init__(self, func, *args):
        super().__init__()
        self.func = func
        self.args = args

    def run(self):
        try:
            result = self.func(*self.args)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Steam Lua Generator")
        self.setMinimumSize(600, 500)
        self.resize(800, 600)
        self.setStyleSheet(DARK_THEME_QSS)

        self.worker = None
        self.sync_worker = None
        self.is_loading_suggestions = False
        self.selected_suggestion = None

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(50, 50, 50, 50)
        layout.addStretch()

        # Card container
        self.card = QFrame()
        self.card.setObjectName("card")
        # Add shadow
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(15)
        shadow.setOffset(0, 0)
        shadow.setColor(QColor(0, 0, 0, 160))
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setSpacing(20)

        # Top: search bar with completer
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search Game Name or Enter App ID")
        self.search_edit.textChanged.connect(self.on_text_changed)
        self.completer = QCompleter()
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setCompletionMode(QCompleter.PopupCompletion)
        self.completer.activated.connect(self.on_completer_activated)
        self.search_edit.setCompleter(self.completer)
        card_layout.addWidget(self.search_edit)

        # Toggle for filename
        toggle_layout = QHBoxLayout()
        self.filename_radio_name = QRadioButton("Use Game Name for Lua File")
        self.filename_radio_appid = QRadioButton("Use App ID for Lua File")
        self.filename_radio_appid.setChecked(True)  # Default
        toggle_layout.addWidget(self.filename_radio_name)
        toggle_layout.addWidget(self.filename_radio_appid)
        card_layout.addLayout(toggle_layout)

        # Save path
        save_layout = QHBoxLayout()
        self.save_path_edit = QLineEdit()
        self.save_path_edit.setPlaceholderText("Select save location...")
        self.browse_btn = QPushButton("Browse")
        self.browse_btn.clicked.connect(self.on_browse)
        save_layout.addWidget(self.save_path_edit)
        save_layout.addWidget(self.browse_btn)
        card_layout.addLayout(save_layout)

        # Middle: button
        self.generate_btn = QPushButton("Generate")
        self.generate_btn.clicked.connect(self.on_generate)
        self.generate_btn.setMouseTracking(True)
        card_layout.addWidget(self.generate_btn, alignment=Qt.AlignCenter)

        # Developed by
        dev_label = QLabel("developed by: Araf")
        dev_label.setAlignment(Qt.AlignRight)
        card_layout.addWidget(dev_label, alignment=Qt.AlignBottom)

        layout.addWidget(self.card, alignment=Qt.AlignCenter)
        layout.addStretch()

        # Install event filters after widgets are created
        self.search_edit.installEventFilter(self)
        self.generate_btn.installEventFilter(self)

        # Animations
        self.setup_animations()

    def setup_animations(self):
        # Search bar focus animation (scale)
        self.search_scale_animation = QPropertyAnimation(self.search_edit, b"geometry")
        self.search_scale_animation.setDuration(200)
        self.search_scale_animation.setEasingCurve(QEasingCurve.InOutQuad)

        # Button press animation (scale down)
        self.button_press_animation = QPropertyAnimation(self.generate_btn, b"geometry")
        self.button_press_animation.setDuration(100)
        self.button_press_animation.setEasingCurve(QEasingCurve.InOutQuad)

    def eventFilter(self, obj, event):
        if obj == self.generate_btn:
            if event.type() == event.Type.MouseButtonPress:
                # Scale down
                rect = self.generate_btn.geometry()
                self.button_press_animation.setStartValue(rect)
                self.button_press_animation.setEndValue(QRect(rect.x() + 5, rect.y() + 5, rect.width() - 10, rect.height() - 10))
                self.button_press_animation.start()
            elif event.type() == event.Type.MouseButtonRelease:
                # Scale back
                rect = self.generate_btn.geometry()
                self.button_press_animation.setStartValue(rect)
                self.button_press_animation.setEndValue(QRect(rect.x() - 5, rect.y() - 5, rect.width() + 10, rect.height() + 10))
                self.button_press_animation.start()
        elif obj == self.search_edit:
            if event.type() == event.Type.FocusIn:
                # Scale up slightly
                rect = self.search_edit.geometry()
                self.search_scale_animation.setStartValue(rect)
                self.search_scale_animation.setEndValue(QRect(rect.x() - 2, rect.y() - 2, rect.width() + 4, rect.height() + 4))
                self.search_scale_animation.start()
            elif event.type() == event.Type.FocusOut:
                # Scale back
                rect = self.search_edit.geometry()
                self.search_scale_animation.setStartValue(rect)
                self.search_scale_animation.setEndValue(QRect(rect.x() + 2, rect.y() + 2, rect.width() - 4, rect.height() - 4))
                self.search_scale_animation.start()
        return super().eventFilter(obj, event)

    def on_text_changed(self, text):
        if len(text) > 2 and not text.isdigit() and not self.is_loading_suggestions:
            self.is_loading_suggestions = True
            self.sync_worker = SyncWorker(get_suggestions, text)
            self.sync_worker.finished.connect(self.on_suggestions_finished)
            self.sync_worker.error.connect(self.on_suggestions_error)
            self.sync_worker.start()

    def on_suggestions_finished(self, suggestions):
        self.is_loading_suggestions = False
        if isinstance(suggestions, list):
            suggestions_list = [f"{sug['name']} ({sug['appid']})" for sug in suggestions]
            model = QStringListModel(suggestions_list)
            self.completer.setModel(model)
            self.completer.complete()  # Show popup

    def on_suggestions_error(self, error_msg):
        self.is_loading_suggestions = False
        print(f"Suggestions error: {error_msg}")

    def on_completer_activated(self, text):
        # Hide the popup after selection
        self.completer.popup().hide()
        # Store selected suggestion
        if '(' in text and ')' in text:
            name_part = text.split(' (')[0]
            appid_part = text.split('(')[-1].split(')')[0]
            self.selected_suggestion = {"name": name_part, "appid": int(appid_part)}

    def on_browse(self):
        dir_path = QFileDialog.getExistingDirectory(self, "Select Save Directory")
        if dir_path:
            self.save_path_edit.setText(dir_path)

    def on_generate(self):
        text = self.search_edit.text().strip()
        app_id = None
        if text.isdigit():
            app_id = int(text)
        elif '(' in text and ')' in text:
            # Extract from "name (appid)"
            try:
                app_id_str = text.split('(')[-1].split(')')[0]
                app_id = int(app_id_str)
            except:
                pass
        if not app_id:
            QMessageBox.warning(self, "Error", "Please enter a valid App ID or select from suggestions")
            return

        # Determine filename
        if self.filename_radio_name.isChecked() and self.selected_suggestion:
            filename = self.selected_suggestion["name"]
        else:
            filename = str(app_id)

        save_path = self.save_path_edit.text().strip() or "."

        self.generate_btn.setEnabled(False)
        self.worker = Worker(generate_lua, app_id, filename, save_path)
        self.worker.finished.connect(self.on_generated)
        self.worker.error.connect(self.on_error)
        self.worker.start()

    def on_generated(self, content):
        self.generate_btn.setEnabled(True)
        QMessageBox.information(self, "Success", "Lua script generated successfully!")

    def on_error(self, error_msg):
        self.generate_btn.setEnabled(True)
        QMessageBox.critical(self, "Error", f"Failed: {error_msg}")

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.wait()
        if self.sync_worker and self.sync_worker.isRunning():
            self.sync_worker.wait()
        event.accept()

def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()