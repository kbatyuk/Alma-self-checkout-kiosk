import sys
import os
import requests
import logging
import configparser
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                             QStackedWidget, QTextEdit, QSplitter)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap

# ==============================================================================
# SETTINGS & CONFIGURATION MANAGEMENT
# ==============================================================================
if getattr(sys, 'frozen', False):
    APPLICATION_DIR = os.path.dirname(sys.executable)
else:
    APPLICATION_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(APPLICATION_DIR, "settings.ini")
config = configparser.ConfigParser()

def load_or_create_config():
    """Loads configuration parameters from ini file, creates defaults if missing."""
    if not os.path.exists(CONFIG_FILE):
        config['ALMA_API'] = {
            'BaseURL': 'ENTER_API_BASE_URL',
            'APIKey': 'ENTER_API_KEY'
        }
        config['ROUTING'] = {
            'LibraryCode': 'ENTER_LIBRARY_CODE',
            'CirculationDesk': 'ENTER_CIRCULATION_DESK_CODE'
        }
        config['KIOSK'] = {
            'LibraryName': 'ENTER_LIBRARY_NAME',
            'ApplicationTitle': 'Self-Checkout Kiosk',
            'HelpEmail': 'ENTER_HELP_EMAIL',
            'HelpPhone': 'ENTER_HELP_PHONE',
            'InactivityTimeoutSecs': '90',
            'ShowDebugConsole': 'False',
            'LaunchFullscreen': 'False'  # <-- True forces kiosk mode, False launches regular window
        }
        with open(CONFIG_FILE, 'w', encoding='utf-8') as configfile:
            config.write(configfile)
    else:
        config.read(CONFIG_FILE, encoding='utf-8')
        
        # Backward compatibility checks for new keys
        modified = False
        if not config.has_option('KIOSK', 'LibraryName'):
            config.set('KIOSK', 'LibraryName', 'MBLWHOI Library')
            modified = True
        if not config.has_option('KIOSK', 'ApplicationTitle'):
            config.set('KIOSK', 'ApplicationTitle', 'Self-Checkout Kiosk')
            modified = True
        if not config.has_option('KIOSK', 'LaunchFullscreen'):
            config.set('KIOSK', 'LaunchFullscreen', 'False')
            modified = True
            
        if modified:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as configfile:
                config.write(configfile)

# Initialize settings load
load_or_create_config()

ALMA_API_BASE = config.get('ALMA_API', 'BaseURL')
ALMA_API_KEY = config.get('ALMA_API', 'APIKey')
FIXED_LIBRARY = config.get('ROUTING', 'LibraryCode')
FIXED_DESK = config.get('ROUTING', 'CirculationDesk')

# New UI Customizable Strings
LIBRARY_NAME = config.get('KIOSK', 'LibraryName')
APP_TITLE = config.get('KIOSK', 'ApplicationTitle')

HELP_EMAIL = config.get('KIOSK', 'HelpEmail')
HELP_PHONE = config.get('KIOSK', 'HelpPhone')
INACTIVITY_TIMEOUT_SECS = config.getint('KIOSK', 'InactivityTimeoutSecs')
SHOW_DEBUG_CONSOLE = config.getboolean('KIOSK', 'ShowDebugConsole')
LAUNCH_FULLSCREEN = config.getboolean('KIOSK', 'LaunchFullscreen')

# ==============================================================================
# LOGGING SYSTEM CONFIGURATION
# ==============================================================================
LOG_FILE = os.path.join(APPLICATION_DIR, "kiosk_debug.log")
log_formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
file_handler.setFormatter(log_formatter)
file_handler.setLevel(logging.DEBUG)

logger = logging.getLogger()
logger.setLevel(logging.DEBUG)
logger.addHandler(file_handler)

class QtLogHandler(logging.Handler):
    def __init__(self, text_edit_widget):
        super().__init__()
        self.widget = text_edit_widget
        self.setFormatter(log_formatter)

    def emit(self, record):
        msg = self.format(record)
        if record.levelno >= logging.ERROR:
            html_msg = f"<font color='#e74c3c'>{msg}</font>"
        elif record.levelno >= logging.WARNING:
            html_msg = f"<font color='#f39c12'>{msg}</font>"
        elif "-->" in msg or "<--" in msg:
            html_msg = f"<font color='#3498db'>{msg}</font>"
        else:
            html_msg = f"<font color='#2ecc71'>{msg}</font>"
        self.widget.append(html_msg)

# ==============================================================================
# MAIN APPLICATION
# ==============================================================================
class SelfCheckoutApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{LIBRARY_NAME} - {APP_TITLE}")
        self.setGeometry(100, 100, 950, 700)
        
        self.current_patron_id = None
        
        self.kiosk_timer = QTimer()
        self.kiosk_timer.setInterval(1000)
        self.kiosk_timer.timeout.connect(self.update_timer)
        self.time_left = INACTIVITY_TIMEOUT_SECS
        
        main_central_widget = QWidget()
        main_central_widget.setObjectName("CentralWidget")
        main_layout = QVBoxLayout(main_central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        self.setCentralWidget(main_central_widget)
        
        self.setStyleSheet("""
            QWidget#CentralWidget { background-color: #f4f6f9; }
            QWidget#HeaderBar { background-color: #1a2a3a; border-bottom: 4px solid #00a896; }
            QLabel#HeaderTitle { color: #ffffff; font-size: 22px; font-weight: bold; font-family: 'Segoe UI', Arial, sans-serif; }
            QWidget#FooterBar { background-color: #eaecee; border-top: 1px solid #d5dbdb; }
            QLabel#FooterText { color: #566573; font-size: 13px; font-weight: 500; }
            QLabel#TimerLabel { color: #e74c3c; font-size: 13px; font-weight: bold; }
            QLineEdit { font-size: 16px; padding: 12px; border: 2px solid #bdc3c7; border-radius: 6px; background-color: #ffffff; color: #2c3e50; }
            QLineEdit:focus { border: 2px solid #00a896; }
            QPushButton#DangerBtn { background-color: #e74c3c !important; color: #ffffff !important; font-size: 16px; font-weight: bold; padding: 12px 24px; border: none; border-radius: 6px; }
            QPushButton#DangerBtn:hover { background-color: #c0392b !important; }
            QTextEdit { font-family: 'Consolas', 'Courier New', monospace; font-size: 14px; background-color: #ffffff; border: 1px solid #d5dbdb; border-radius: 6px; padding: 10px; }
            QTextEdit#DebugConsole { background-color: #1e1e1e; color: #f1f1f1; font-size: 12px; border-radius: 0px; border-top: 3px solid #7f8c8d; }
        """)
        
        self.create_header(main_layout)
        
        self.window_splitter = QSplitter(Qt.Orientation.Vertical)
        main_layout.addWidget(self.window_splitter, stretch=1)
        
        self.stacked_widget = QStackedWidget()
        self.window_splitter.addWidget(self.stacked_widget)
        
        self.debug_console = QTextEdit()
        self.debug_console.setObjectName("DebugConsole")
        self.debug_console.setReadOnly(True)
        self.window_splitter.addWidget(self.debug_console)
        
        if SHOW_DEBUG_CONSOLE:
            self.window_splitter.setSizes([500, 200])
            self.debug_console.show()
        else:
            self.debug_console.hide()
            self.window_splitter.setSizes([700, 0])
        
        self.qt_log_handler = QtLogHandler(self.debug_console)
        logger.addHandler(self.qt_log_handler)
        
        self.create_footer(main_layout)
        
        self.init_patron_screen()
        self.init_checkout_screen()
        
        self.stacked_widget.addWidget(self.patron_screen)
        self.stacked_widget.addWidget(self.checkout_screen)
        self.stacked_widget.setCurrentWidget(self.patron_screen)
        
        # Handle Window State Initialization
        if LAUNCH_FULLSCREEN:
            self.showFullScreen()
        else:
            self.showMaximized()
            
        logging.info(f"System initialization complete. Loaded parameters for library: {LIBRARY_NAME}")

    def create_header(self, parent_layout):
        header = QWidget()
        header.setObjectName("HeaderBar")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 15, 20, 15)
        
        self.logo_label = QLabel()
        logo_path = os.path.join(APPLICATION_DIR, "logo.png")
        if os.path.exists(logo_path):
            pixmap = QPixmap(logo_path)
            self.logo_label.setPixmap(pixmap.scaled(180, 50, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            self.logo_label.setText("🏛️")
            self.logo_label.setStyleSheet("font-size: 24px; margin-right: 10px;")
            
        # Dynamically set header based on settings parameters
        title = QLabel(f"{LIBRARY_NAME} {APP_TITLE}")
        title.setObjectName("HeaderTitle")
        
        header_layout.addWidget(self.logo_label)
        header_layout.addWidget(title)
        header_layout.addStretch()
        parent_layout.addWidget(header)

    def create_footer(self, parent_layout):
        footer = QWidget()
        footer.setObjectName("FooterBar")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(20, 10, 20, 10)
        
        help_text = QLabel(f"Questions or Issues? Contact the Circulation Desk at {HELP_PHONE} or email {HELP_EMAIL}")
        help_text.setObjectName("FooterText")
        
        self.timer_display = QLabel("")
        self.timer_display.setObjectName("TimerLabel")
        
        footer_layout.addWidget(help_text)
        footer_layout.addStretch()
        footer_layout.addWidget(self.timer_display)
        parent_layout.addWidget(footer)

    def init_patron_screen(self):
        self.patron_screen = QWidget()
        layout = QVBoxLayout(self.patron_screen)
        layout.setContentsMargins(50, 50, 50, 50)
        
        container = QWidget()
        container.setStyleSheet("background-color: white; border-radius: 8px; border: 1px solid #e2e8f0;")
        
        box_layout = QVBoxLayout(container)
        box_layout.setContentsMargins(40, 40, 40, 40)
        box_layout.setSpacing(20)
        
        label = QLabel("Welcome!\nPlease enter your Library Card Number and press Enter:")
        label.setStyleSheet("font-size: 20px; font-weight: bold; color: #2c3e50; line-height: 1.4;")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setWordWrap(True)
        
        self.patron_input = QLineEdit()
        self.patron_input.setPlaceholderText("Enter library card number...")
        self.patron_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.patron_input.setMinimumHeight(50)
        self.patron_input.setMinimumWidth(350)
        self.patron_input.returnPressed.connect(self.verify_patron)
        
        self.patron_status = QLabel("")
        self.patron_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.patron_status.setStyleSheet("font-size: 15px; font-weight: bold; color: #e74c3c;")
        
        box_layout.addWidget(label)
        box_layout.addWidget(self.patron_input)
        box_layout.addWidget(self.patron_status)
        
        hbox = QHBoxLayout()
        hbox.addStretch(1)
        hbox.addWidget(container, 2)
        hbox.addStretch(1)
        
        layout.addStretch(1)
        layout.addLayout(hbox)
        layout.addStretch(1)

    def init_checkout_screen(self):
        self.checkout_screen = QWidget()
        layout = QVBoxLayout(self.checkout_screen)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)
        
        self.welcome_patron_label = QLabel("Active Patron: ")
        self.welcome_patron_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #1a2a3a;")
        
        item_label = QLabel("Scan Item/Book Barcode:")
        item_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #34495e;")
        
        self.item_input = QLineEdit()
        self.item_input.setPlaceholderText("Scan book barcode...")
        self.item_input.setMinimumHeight(45)
        self.item_input.returnPressed.connect(self.checkout_item)
        
        log_label = QLabel("Session Activity:")
        log_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #34495e;")
        
        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        finish_btn = QPushButton("Finish & Logout")
        finish_btn.setObjectName("DangerBtn")
        finish_btn.clicked.connect(self.reset_kiosk)
        btn_layout.addWidget(finish_btn)
        
        layout.addWidget(self.welcome_patron_label)
        layout.addWidget(item_label)
        layout.addWidget(self.item_input)
        layout.addWidget(log_label)
        layout.addWidget(self.log_output)
        layout.addLayout(btn_layout)

    def verify_patron(self):
        patron_id = self.patron_input.text().strip()
        if not patron_id:
            return
        
        logging.info(f"Initiating login sequence for patron barcode: '{patron_id}'")
        
        headers = {
            "Authorization": f"apikey {ALMA_API_KEY}",
            "Accept": "application/json"
        }
        
        self.patron_status.setStyleSheet("color: #3498db; font-weight: bold;")
        self.patron_status.setText("Connecting to Alma Systems...")
        QApplication.processEvents()
        
        try:
            url = f"{ALMA_API_BASE}/users/{patron_id}"
            logging.debug(f"--> GET {url}")
            response = requests.get(url, headers=headers, timeout=10)
            logging.debug(f"<-- Response Received Status Code: {response.status_code}")
            
            if response.status_code == 200:
                user_data = response.json()
                full_name = user_data.get("full_name", "Patron")
                logging.info(f"Patron verified successfully: {full_name} ({patron_id})")
                
                self.current_patron_id = patron_id
                self.welcome_patron_label.setText(f"Active Patron: {full_name} ({patron_id})")
                self.log_output.clear()
                
                self.stacked_widget.setCurrentWidget(self.checkout_screen)
                self.start_inactivity_timer()
                self.item_input.setFocus()
            else:
                logging.warning(f"Failed patron validation check. Response body: {response.text}")
                self.patron_status.setStyleSheet("color: #e74c3c; font-weight: bold;")
                self.patron_status.setText("❌ Patron ID not found. Please try again.")
                self.patron_input.clear()
                
        except requests.exceptions.Timeout:
            logging.error("Timeout thrown while communicating with Alma user verification endpoint.")
            self.patron_status.setStyleSheet("color: #e74c3c; font-weight: bold;")
            self.patron_status.setText("❌ Connection timed out. Contact network routing admin.")
        except Exception as e:
            logging.error(f"Critical execution error during user lookup process: {str(e)}", exc_info=True)
            self.patron_status.setStyleSheet("color: #e74c3c; font-weight: bold;")
            self.patron_status.setText(f"❌ Error linking to Alma API: {str(e)}")

    def checkout_item(self):
        self.start_inactivity_timer()
        
        item_barcode = self.item_input.text().strip()
        if not item_barcode or not self.current_patron_id:
            return
        
        logging.info(f"Direct checkout execution targeting forced context rules: {FIXED_LIBRARY}/{FIXED_DESK}")
        
        headers = {
            "Authorization": f"apikey {ALMA_API_KEY}",
            "Accept": "application/json",
            "Content-Type": "application/json"
        }
        
        url = f"{ALMA_API_BASE}/users/{self.current_patron_id}/loans"
        params = {"item_barcode": item_barcode}
        body = {
            "library": {"value": FIXED_LIBRARY},
            "circ_desk": {"value": FIXED_DESK}
        }
        
        try:
            logging.debug(f"--> POST {url} | Params: {params} | Body: {body}")
            response = requests.post(url, headers=headers, params=params, json=body, timeout=10)
            logging.debug(f"<-- POST Loan Workflow Response Status Code: {response.status_code}")
            logging.debug(f"Raw Loan Response Body: {response.text}")
            
            if response.status_code == 200:
                loan_data = response.json()
                title = loan_data.get("title", "Unknown Title")
                due_date = loan_data.get("due_date", "Unknown Due Date")[:10]
                
                logging.info(f"Successful processing check out complete. Title: '{title}', Due: {due_date}")
                self.log_output.append(f"<font color='#27ae60'><b>✅ Success:</b> '{title}' checked out. Due: {due_date} ({FIXED_LIBRARY})</font>")
            else:
                err_msg = "Loan failed."
                try:
                    err_msg = response.json().get("errorList", {}).get("error", [{}])[0].get("errorMessage", err_msg)
                except:
                    pass
                logging.error(f"Alma operational checkout rejected: Code {response.status_code} | Msg: {err_msg}")
                self.log_output.append(f"<font color='#c0392b'><b>❌ Error scanning {item_barcode}:</b> {err_msg}</font>")
                
        except requests.exceptions.Timeout:
            logging.error("Post loan request timed out targeting ExLibris gateway servers.")
            self.log_output.append("<font color='#d35400'><b>⚠️ Timeout:</b> The request to Alma timed out.</font>")
        except Exception as e:
            logging.error(f"Unhandled operational network exception captured: {str(e)}", exc_info=True)
            self.log_output.append(f"<font color='#d35400'><b>⚠️ Network error:</b> {str(e)}</font>")
        
        self.item_input.clear()
        self.item_input.setFocus()

    def start_inactivity_timer(self):
        self.time_left = INACTIVITY_TIMEOUT_SECS
        self.timer_display.setText(f"Auto-logout in: {self.time_left}s")
        self.kiosk_timer.start()

    def update_timer(self):
        self.time_left -= 1
        if self.time_left <= 0:
            logging.info("Inactivity timeout threshold hit. Force-resetting kiosk back to login interface frame.")
            self.reset_kiosk()
        else:
            self.timer_display.setText(f"Auto-logout in: {self.time_left}s")

    def reset_kiosk(self):
        self.kiosk_timer.stop()
        self.current_patron_id = None
        self.timer_display.clear()
        
        # Improvement: Defensive clean sweep of text layouts on session end
        self.patron_input.clear()
        self.patron_status.clear()
        self.item_input.clear()
        
        self.stacked_widget.setCurrentWidget(self.patron_screen)
        self.patron_input.setFocus()
        logging.info("Kiosk environment state clear complete.")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    kiosk = SelfCheckoutApp()
    sys.exit(app.exec())import sys
import os
import requests
import logging
import configparser
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                             QStackedWidget, QTextEdit, QSplitter)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap

# ==============================================================================
# SETTINGS & CONFIGURATION MANAGEMENT
# ==============================================================================
if getattr(sys, 'frozen', False):
    APPLICATION_DIR = os.path.dirname(sys.executable)
else:
    APPLICATION_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(APPLICATION_DIR, "settings.ini")
config = configparser.ConfigParser()

def load_or_create_config():
    """Loads configuration parameters from ini file, creates defaults if missing."""
    if not os.path.exists(CONFIG_FILE):
        config['ALMA_API'] = {
            'BaseURL': 'ENTER_API_BASE_URL',
            'APIKey': 'ENTER_API_KEY'
        }
        config['ROUTING'] = {
            'LibraryCode': 'ENTER_LIBRARY_CODE',
            'CirculationDesk': 'ENTER_CIRCULATION_DESK_CODE'
        }
        config['KIOSK'] = {
            'LibraryName': 'ENTER_LIBRARY_NAME',
            'ApplicationTitle': 'Self-Checkout Kiosk',
            'HelpEmail': 'ENTER_HELP_EMAIL',
            'HelpPhone': 'ENTER_HELP_PHONE',
            'InactivityTimeoutSecs': '90',
            'ShowDebugConsole': 'False',
            'LaunchFullscreen': 'False'  # <-- True forces kiosk mode, False launches regular window
        }
        with open(CONFIG_FILE, 'w', encoding='utf-8') as configfile:
            config.write(configfile)
    else:
        config.read(CONFIG_FILE, encoding='utf-8')
        
        # Backward compatibility checks for new keys
        modified = False
        if not config.has_option('KIOSK', 'LibraryName'):
            config.set('KIOSK', 'LibraryName', 'MBLWHOI Library')
            modified = True
        if not config.has_option('KIOSK', 'ApplicationTitle'):
            config.set('KIOSK', 'ApplicationTitle', 'Self-Checkout Kiosk')
            modified = True
        if not config.has_option('KIOSK', 'LaunchFullscreen'):
            config.set('KIOSK', 'LaunchFullscreen', 'False')
            modified = True
            
        if modified:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as configfile:
                config.write(configfile)

# Initialize settings load
load_or_create_config()

ALMA_API_BASE = config.get('ALMA_API', 'BaseURL')
ALMA_API_KEY = config.get('ALMA_API', 'APIKey')
FIXED_LIBRARY = config.get('ROUTING', 'LibraryCode')
FIXED_DESK = config.get('ROUTING', 'CirculationDesk')

# New UI Customizable Strings
LIBRARY_NAME = config.get('KIOSK', 'LibraryName')
APP_TITLE = config.get('KIOSK', 'ApplicationTitle')

HELP_EMAIL = config.get('KIOSK', 'HelpEmail')
HELP_PHONE = config.get('KIOSK', 'HelpPhone')
INACTIVITY_TIMEOUT_SECS = config.getint('KIOSK', 'InactivityTimeoutSecs')
SHOW_DEBUG_CONSOLE = config.getboolean('KIOSK', 'ShowDebugConsole')
LAUNCH_FULLSCREEN = config.getboolean('KIOSK', 'LaunchFullscreen')

# ==============================================================================
# LOGGING SYSTEM CONFIGURATION
# ==============================================================================
LOG_FILE = os.path.join(APPLICATION_DIR, "kiosk_debug.log")
log_formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
file_handler.setFormatter(log_formatter)
file_handler.setLevel(logging.DEBUG)

logger = logging.getLogger()
logger.setLevel(logging.DEBUG)
logger.addHandler(file_handler)

class QtLogHandler(logging.Handler):
    def __init__(self, text_edit_widget):
        super().__init__()
        self.widget = text_edit_widget
        self.setFormatter(log_formatter)

    def emit(self, record):
        msg = self.format(record)
        if record.levelno >= logging.ERROR:
            html_msg = f"<font color='#e74c3c'>{msg}</font>"
        elif record.levelno >= logging.WARNING:
            html_msg = f"<font color='#f39c12'>{msg}</font>"
        elif "-->" in msg or "<--" in msg:
            html_msg = f"<font color='#3498db'>{msg}</font>"
        else:
            html_msg = f"<font color='#2ecc71'>{msg}</font>"
        self.widget.append(html_msg)

# ==============================================================================
# MAIN APPLICATION
# ==============================================================================
class SelfCheckoutApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{LIBRARY_NAME} - {APP_TITLE}")
        self.setGeometry(100, 100, 950, 700)
        
        self.current_patron_id = None
        
        self.kiosk_timer = QTimer()
        self.kiosk_timer.setInterval(1000)
        self.kiosk_timer.timeout.connect(self.update_timer)
        self.time_left = INACTIVITY_TIMEOUT_SECS
        
        main_central_widget = QWidget()
        main_central_widget.setObjectName("CentralWidget")
        main_layout = QVBoxLayout(main_central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        self.setCentralWidget(main_central_widget)
        
        self.setStyleSheet("""
            QWidget#CentralWidget { background-color: #f4f6f9; }
            QWidget#HeaderBar { background-color: #1a2a3a; border-bottom: 4px solid #00a896; }
            QLabel#HeaderTitle { color: #ffffff; font-size: 22px; font-weight: bold; font-family: 'Segoe UI', Arial, sans-serif; }
            QWidget#FooterBar { background-color: #eaecee; border-top: 1px solid #d5dbdb; }
            QLabel#FooterText { color: #566573; font-size: 13px; font-weight: 500; }
            QLabel#TimerLabel { color: #e74c3c; font-size: 13px; font-weight: bold; }
            QLineEdit { font-size: 16px; padding: 12px; border: 2px solid #bdc3c7; border-radius: 6px; background-color: #ffffff; color: #2c3e50; }
            QLineEdit:focus { border: 2px solid #00a896; }
            QPushButton#DangerBtn { background-color: #e74c3c !important; color: #ffffff !important; font-size: 16px; font-weight: bold; padding: 12px 24px; border: none; border-radius: 6px; }
            QPushButton#DangerBtn:hover { background-color: #c0392b !important; }
            QTextEdit { font-family: 'Consolas', 'Courier New', monospace; font-size: 14px; background-color: #ffffff; border: 1px solid #d5dbdb; border-radius: 6px; padding: 10px; }
            QTextEdit#DebugConsole { background-color: #1e1e1e; color: #f1f1f1; font-size: 12px; border-radius: 0px; border-top: 3px solid #7f8c8d; }
        """)
        
        self.create_header(main_layout)
        
        self.window_splitter = QSplitter(Qt.Orientation.Vertical)
        main_layout.addWidget(self.window_splitter, stretch=1)
        
        self.stacked_widget = QStackedWidget()
        self.window_splitter.addWidget(self.stacked_widget)
        
        self.debug_console = QTextEdit()
        self.debug_console.setObjectName("DebugConsole")
        self.debug_console.setReadOnly(True)
        self.window_splitter.addWidget(self.debug_console)
        
        if SHOW_DEBUG_CONSOLE:
            self.window_splitter.setSizes([500, 200])
            self.debug_console.show()
        else:
            self.debug_console.hide()
            self.window_splitter.setSizes([700, 0])
        
        self.qt_log_handler = QtLogHandler(self.debug_console)
        logger.addHandler(self.qt_log_handler)
        
        self.create_footer(main_layout)
        
        self.init_patron_screen()
        self.init_checkout_screen()
        
        self.stacked_widget.addWidget(self.patron_screen)
        self.stacked_widget.addWidget(self.checkout_screen)
        self.stacked_widget.setCurrentWidget(self.patron_screen)
        
        # Handle Window State Initialization
        if LAUNCH_FULLSCREEN:
            self.showFullScreen()
        else:
            self.showMaximized()
            
        logging.info(f"System initialization complete. Loaded parameters for library: {LIBRARY_NAME}")

    def create_header(self, parent_layout):
        header = QWidget()
        header.setObjectName("HeaderBar")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 15, 20, 15)
        
        self.logo_label = QLabel()
        logo_path = os.path.join(APPLICATION_DIR, "logo.png")
        if os.path.exists(logo_path):
            pixmap = QPixmap(logo_path)
            self.logo_label.setPixmap(pixmap.scaled(180, 50, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            self.logo_label.setText("🏛️")
            self.logo_label.setStyleSheet("font-size: 24px; margin-right: 10px;")
            
        # Dynamically set header based on settings parameters
        title = QLabel(f"{LIBRARY_NAME} {APP_TITLE}")
        title.setObjectName("HeaderTitle")
        
        header_layout.addWidget(self.logo_label)
        header_layout.addWidget(title)
        header_layout.addStretch()
        parent_layout.addWidget(header)

    def create_footer(self, parent_layout):
        footer = QWidget()
        footer.setObjectName("FooterBar")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(20, 10, 20, 10)
        
        help_text = QLabel(f"Questions or Issues? Contact the Circulation Desk at {HELP_PHONE} or email {HELP_EMAIL}")
        help_text.setObjectName("FooterText")
        
        self.timer_display = QLabel("")
        self.timer_display.setObjectName("TimerLabel")
        
        footer_layout.addWidget(help_text)
        footer_layout.addStretch()
        footer_layout.addWidget(self.timer_display)
        parent_layout.addWidget(footer)

    def init_patron_screen(self):
        self.patron_screen = QWidget()
        layout = QVBoxLayout(self.patron_screen)
        layout.setContentsMargins(50, 50, 50, 50)
        
        container = QWidget()
        container.setStyleSheet("background-color: white; border-radius: 8px; border: 1px solid #e2e8f0;")
        
        box_layout = QVBoxLayout(container)
        box_layout.setContentsMargins(40, 40, 40, 40)
        box_layout.setSpacing(20)
        
        label = QLabel("Welcome!\nPlease enter your Library Card Number and press Enter:")
        label.setStyleSheet("font-size: 20px; font-weight: bold; color: #2c3e50; line-height: 1.4;")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setWordWrap(True)
        
        self.patron_input = QLineEdit()
        self.patron_input.setPlaceholderText("Enter library card number...")
        self.patron_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.patron_input.setMinimumHeight(50)
        self.patron_input.setMinimumWidth(350)
        self.patron_input.returnPressed.connect(self.verify_patron)
        
        self.patron_status = QLabel("")
        self.patron_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.patron_status.setStyleSheet("font-size: 15px; font-weight: bold; color: #e74c3c;")
        
        box_layout.addWidget(label)
        box_layout.addWidget(self.patron_input)
        box_layout.addWidget(self.patron_status)
        
        hbox = QHBoxLayout()
        hbox.addStretch(1)
        hbox.addWidget(container, 2)
        hbox.addStretch(1)
        
        layout.addStretch(1)
        layout.addLayout(hbox)
        layout.addStretch(1)

    def init_checkout_screen(self):
        self.checkout_screen = QWidget()
        layout = QVBoxLayout(self.checkout_screen)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)
        
        self.welcome_patron_label = QLabel("Active Patron: ")
        self.welcome_patron_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #1a2a3a;")
        
        item_label = QLabel("Scan Item/Book Barcode:")
        item_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #34495e;")
        
        self.item_input = QLineEdit()
        self.item_input.setPlaceholderText("Scan book barcode...")
        self.item_input.setMinimumHeight(45)
        self.item_input.returnPressed.connect(self.checkout_item)
        
        log_label = QLabel("Session Activity:")
        log_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #34495e;")
        
        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        finish_btn = QPushButton("Finish & Logout")
        finish_btn.setObjectName("DangerBtn")
        finish_btn.clicked.connect(self.reset_kiosk)
        btn_layout.addWidget(finish_btn)
        
        layout.addWidget(self.welcome_patron_label)
        layout.addWidget(item_label)
        layout.addWidget(self.item_input)
        layout.addWidget(log_label)
        layout.addWidget(self.log_output)
        layout.addLayout(btn_layout)

    def verify_patron(self):
        patron_id = self.patron_input.text().strip()
        if not patron_id:
            return
        
        logging.info(f"Initiating login sequence for patron barcode: '{patron_id}'")
        
        headers = {
            "Authorization": f"apikey {ALMA_API_KEY}",
            "Accept": "application/json"
        }
        
        self.patron_status.setStyleSheet("color: #3498db; font-weight: bold;")
        self.patron_status.setText("Connecting to Alma Systems...")
        QApplication.processEvents()
        
        try:
            url = f"{ALMA_API_BASE}/users/{patron_id}"
            logging.debug(f"--> GET {url}")
            response = requests.get(url, headers=headers, timeout=10)
            logging.debug(f"<-- Response Received Status Code: {response.status_code}")
            
            if response.status_code == 200:
                user_data = response.json()
                full_name = user_data.get("full_name", "Patron")
                logging.info(f"Patron verified successfully: {full_name} ({patron_id})")
                
                self.current_patron_id = patron_id
                self.welcome_patron_label.setText(f"Active Patron: {full_name} ({patron_id})")
                self.log_output.clear()
                
                self.stacked_widget.setCurrentWidget(self.checkout_screen)
                self.start_inactivity_timer()
                self.item_input.setFocus()
            else:
                logging.warning(f"Failed patron validation check. Response body: {response.text}")
                self.patron_status.setStyleSheet("color: #e74c3c; font-weight: bold;")
                self.patron_status.setText("❌ Patron ID not found. Please try again.")
                self.patron_input.clear()
                
        except requests.exceptions.Timeout:
            logging.error("Timeout thrown while communicating with Alma user verification endpoint.")
            self.patron_status.setStyleSheet("color: #e74c3c; font-weight: bold;")
            self.patron_status.setText("❌ Connection timed out. Contact network routing admin.")
        except Exception as e:
            logging.error(f"Critical execution error during user lookup process: {str(e)}", exc_info=True)
            self.patron_status.setStyleSheet("color: #e74c3c; font-weight: bold;")
            self.patron_status.setText(f"❌ Error linking to Alma API: {str(e)}")

    def checkout_item(self):
        self.start_inactivity_timer()
        
        item_barcode = self.item_input.text().strip()
        if not item_barcode or not self.current_patron_id:
            return
        
        logging.info(f"Direct checkout execution targeting forced context rules: {FIXED_LIBRARY}/{FIXED_DESK}")
        
        headers = {
            "Authorization": f"apikey {ALMA_API_KEY}",
            "Accept": "application/json",
            "Content-Type": "application/json"
        }
        
        url = f"{ALMA_API_BASE}/users/{self.current_patron_id}/loans"
        params = {"item_barcode": item_barcode}
        body = {
            "library": {"value": FIXED_LIBRARY},
            "circ_desk": {"value": FIXED_DESK}
        }
        
        try:
            logging.debug(f"--> POST {url} | Params: {params} | Body: {body}")
            response = requests.post(url, headers=headers, params=params, json=body, timeout=10)
            logging.debug(f"<-- POST Loan Workflow Response Status Code: {response.status_code}")
            logging.debug(f"Raw Loan Response Body: {response.text}")
            
            if response.status_code == 200:
                loan_data = response.json()
                title = loan_data.get("title", "Unknown Title")
                due_date = loan_data.get("due_date", "Unknown Due Date")[:10]
                
                logging.info(f"Successful processing check out complete. Title: '{title}', Due: {due_date}")
                self.log_output.append(f"<font color='#27ae60'><b>✅ Success:</b> '{title}' checked out. Due: {due_date} ({FIXED_LIBRARY})</font>")
            else:
                err_msg = "Loan failed."
                try:
                    err_msg = response.json().get("errorList", {}).get("error", [{}])[0].get("errorMessage", err_msg)
                except:
                    pass
                logging.error(f"Alma operational checkout rejected: Code {response.status_code} | Msg: {err_msg}")
                self.log_output.append(f"<font color='#c0392b'><b>❌ Error scanning {item_barcode}:</b> {err_msg}</font>")
                
        except requests.exceptions.Timeout:
            logging.error("Post loan request timed out targeting ExLibris gateway servers.")
            self.log_output.append("<font color='#d35400'><b>⚠️ Timeout:</b> The request to Alma timed out.</font>")
        except Exception as e:
            logging.error(f"Unhandled operational network exception captured: {str(e)}", exc_info=True)
            self.log_output.append(f"<font color='#d35400'><b>⚠️ Network error:</b> {str(e)}</font>")
        
        self.item_input.clear()
        self.item_input.setFocus()

    def start_inactivity_timer(self):
        self.time_left = INACTIVITY_TIMEOUT_SECS
        self.timer_display.setText(f"Auto-logout in: {self.time_left}s")
        self.kiosk_timer.start()

    def update_timer(self):
        self.time_left -= 1
        if self.time_left <= 0:
            logging.info("Inactivity timeout threshold hit. Force-resetting kiosk back to login interface frame.")
            self.reset_kiosk()
        else:
            self.timer_display.setText(f"Auto-logout in: {self.time_left}s")

    def reset_kiosk(self):
        self.kiosk_timer.stop()
        self.current_patron_id = None
        self.timer_display.clear()
        
        # Improvement: Defensive clean sweep of text layouts on session end
        self.patron_input.clear()
        self.patron_status.clear()
        self.item_input.clear()
        
        self.stacked_widget.setCurrentWidget(self.patron_screen)
        self.patron_input.setFocus()
        logging.info("Kiosk environment state clear complete.")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    kiosk = SelfCheckoutApp()
    sys.exit(app.exec())
