# Alma API Self-Checkout Kiosk

A standalone, lightweight Windows desktop application built with **PyQt6** that serves as a public-facing self-checkout terminal for libraries using the **ExLibris Alma** Integrated Library System (ILS).

This application processes student, researcher, or patron checkouts locally by communicating directly with the Alma REST APIs. It is explicitly designed to bypass dynamic cross-library routing traps by locking transactions into a fixed circulation context defined completely in an external settings file.

---
# Alma API Gateway Provisioning Guide

This section outlines the workflow required to register an application profile within the ExLibris developer framework, provision required resource endpoints, and generate an active production or sandbox authentication token.

---

## 🔐 API Credential & Endpoint Provisioning

Before configuring the workstation `settings.ini` file, your institution's system administrator must generate a valid REST API key with appropriate permissions.

### Step 1: Access the ExLibris Developer Hub
1. Navigate to the official [ExLibris Developer Network Portal](https://developers.exlibrisgroup.com/).
2. If your institution does not have a profile, click **Sign Up** to provision an administrative developer account.
3. If you have an active profile, select **Login** and authenticate using your institutional developer credentials.

### Step 2: Initialize an Application Container
1. Once authenticated, click on the **Dashboard** option located in the top-right management bar.
2. In the left-hand navigation sidebar, select **Applications**.
3. Click the **Build Application** or **Add Application** button to instantiate a fresh project container.
4. Provide a descriptive name for the terminal node (e.g., `Main_Floor_Self_Checkout_Kiosk`).

### Step 3: Configure Endpoint Resource Scopes
To enable successful user authentication and checkout executions, the application container requires read/write authorization over two distinct Alma subsystem modules. 

Add the following API permissions to the container:
* **Users API**: Set scope to **Read/Write**. *(Required to validate patron barcodes and attach dynamic loan records to user accounts).*
* **Bibs API**: Set scope to **Read/Write** or **Read-Only** depending on institutional policy. *(Required to pull bibliographic item metadata and verify barcode status during inventory transactions).*

### Step 4: Define Environment Targets & Token Generation
1. Locate the **Environment** toggle within your application configuration framework.
2. Select the target operational database mapping:
   * **Sandbox**: For testing code updates against simulated circulation rules.
   * **Production**: For actual terminal deployments routing live transactions on the library floor.
3. Save the configurations. The platform will automatically render a long cryptographic hash token string.
4. Copy this token string and map it directly to the `APIKey` parameter within your deployment node's `settings.ini` profile.

---

## 🔒 Security Infrastructure Rule
> [!WARNING]
> **API Key Confidentiality Notice:** The generated token grants deep administrative read/write programmatic access to your library automation system. Never share this key via communication loops, and ensure that any folder containing configuration files on development machines has local `.gitignore` protection explicitly active to prevent committing keys to public version control systems.

---


## 🚀 End-User Installation Guide (No Python Required)

If you just want to run the kiosk on a workstation without dealing with code, follow these steps:

1. Go to the **Releases** section on the right side of this GitHub repository page.
2. Download the latest compiled `kiosk.exe` and `settings.ini` files.
3. Place downloaded files into a permanent deployment folder on the workstation (e.g., `C:\Kiosk\`).
4. **Important:** Place a custom branding image named `logo.png` in that same folder if you want your institution's logo to display in the header interface.
5. Edit `settings.ini`.

---

## ⚙️ Configuration Management (`settings.ini`)

You can change API tokens, target desks, and UI text elements at any time without rebuilding the application. Simply open `settings.ini` in any plain text editor (like Notepad) and modify the parameters:

```ini
[ALMA_API]
BaseURL = ENTER_API_BASE_URL
APIKey = ENTER_API_KEY

[ROUTING]
LibraryCode = ENTER_LIBRARY_CODE
CirculationDesk = ENTER_CIRCULATION_DESK_CODE

[KIOSK]
LibraryName = ENTER_LIBRARY_NAME
ApplicationTitle = Self-Checkout Kiosk
HelpEmail = ENTER_HELP_EMAIL
HelpPhone = ENTER_HELP_PHONE
InactivityTimeoutSecs = 90
ShowDebugConsole = False
LaunchFullscreen = True

# Developer & Admin Architecture Guide

This repository contains a standalone, lightweight Windows desktop application built with **PyQt6** that serves as a public-facing self-checkout terminal for libraries utilizing the **ExLibris Alma** Integrated Library System (ILS). 

This guide details the internal architecture, network payload specifications, and state machines governing the application. It is designed for system administrators and technical professionals managing deployment automation, troubleshooting, or code forks.
```
---

# Information below is provided for development purpuses and is not required to run the application via release.
## 🏗️ System Architecture & Data Flow

The application is built on top of the **PyQt6 (Qt6)** framework, utilizing an event-driven loop on a single process. Network operations are handled synchronously via the `requests` engine inside blocking UI events, with interface updates managed dynamically using `QApplication.processEvents()`.

```text
  [ Patron Login Screen ] 
            │
            ▼ (Submits Barcode)
  [ GET /almaws/v1/users/{id} ] ──( 404 / Error )──► [ Show Status Msg ]
            │
            ▼ ( 200 OK: Cache ID & Swap Frame )
  [ Checkout Screen Workspace ] ◄────────────────┐
            │                                    │
            ▼ (Patron Scans Item Barcode)        │ (Loops next item)
  [ POST /almaws/v1/users/{id}/loans ] ──────────┘
            │
            ▼ (Session Idle Timer Hits 0s or Finish Button Clicked)
  [ Hard State Wipe / Memory Flush ] ──► [ Swap to Login Screen ]
```
# Environment Setup & Prerequisites Guide

This guide provides complete instructions for provisioning the development and runtime environment required to build, run, and compile the Alma API Self-Checkout Kiosk on a Windows workstation.

---

## 🛠️ System Environment Provisioning

### 1. Install Python 3.10+
The kiosk application utilizes modern Python standard library configurations, static type hinting syntax, and explicit exception mappings that require **Python 3.10 or higher**.

1. Download the latest stable executable installer from the official repository: [Python Downloads for Windows](https://www.python.org/downloads/windows/).
2. Launch the installer binary.
3. **Critical Configuration:** Check the box at the bottom labeled **"Add python.exe to PATH"** before clicking **Install Now**. Failure to do this will prevent your system terminal from recognizing python execution vectors.

### 2. Verify System Path Registration
Open a clean Command Prompt (`cmd`) or PowerShell terminal window and execute the following commands to confirm that the interpreter and its package manager are registered globally:

```cmd
python --version
pip --version
```

### 3. Dependency Manifest Installation

The application relies on three foundational packages: **PyQt6** for native graphical layouts, **requests** for synchronous API handshakes, and **pyinstaller** for executable binary compilation.

To provision your local development or staging environment, execute the following command within your terminal or command prompt:

```cmd
pip install PyQt6 requests pyinstaller
```

### 4. Execution Framework
1. Running Native Source Code
To test code updates, initiate local logs, or run structural changes interactively without building a full deployment asset, execute the script natively in `cmd`:
```cmd
python kiosk.py
```
2. Standalone Binary Compilation (.exe)
To lock dependencies and distribute the application to floor terminals that lack local Python interpreters, generate an immutable binary in `cmd`

Compilation Engineering Flags:

*   --onefile: Condenses the target Python engine, required libraries, and core dynamic link libraries (DLLs) into a unified runtime file (dist/kiosk.exe).
*    --noconsole: Suppresses the default standard output command prompt window behind the PyQt graphical engine on launch.
```cmd
python -m PyInstaller --noconsole --onefile kiosk.py
```
### 5. Deployment Build Directory Structure
Once compilation completes, move the output binary out of the local tracking space and organize your production directory tree exactly as follows:
```text
📁 C:\Kiosk\ (Or designated deployment home)
├── 📄 kiosk.exe              # Standalone production execution binary
├── 📄 settings.ini           # Generated automatically on first application launch
├── 🖼️ logo.png               # Custom institutional header branding image asset
└── 📄 kiosk_debug.log        # Active diagnostics engine runtime activity log
```
Asset Validation Rules
*    `logo.png` Must be placed in the same explicit folder hierarchy as kiosk.exe to override the generic fallback system glyph in the top left header bar.
*    `settings.ini` Initialized with safe, out-of-the-box fallback values on first run. Must be edited with your active production API credentials before public floor routing goes live.
