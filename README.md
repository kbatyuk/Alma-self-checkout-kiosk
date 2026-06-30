# Alma API Self-Checkout Kiosk

A standalone, lightweight Windows desktop application built with **PyQt6** that serves as a public-facing self-checkout terminal for libraries using the **ExLibris Alma** Integrated Library System (ILS).

This application processes student, researcher, or patron checkouts locally by communicating directly with the Alma REST APIs. It is explicitly designed to bypass dynamic cross-library routing traps by locking transactions into a fixed circulation context defined completely in an external settings file.

---

## 🚀 End-User Installation Guide (No Python Required)

If you just want to run the kiosk on a workstation without dealing with code, follow these steps:

1. Go to the **Releases** section on the right side of this GitHub repository page.
2. Download the latest compiled `kiosk.exe` file.
3. Place `kiosk.exe` into a permanent deployment folder on the workstation (e.g., `C:\Kiosk\`).
4. **Important:** Place a custom branding image named `logo.png` in that same folder if you want your institution's logo to display in the header interface.
5. Double-click `kiosk.exe` to launch it. On the very first launch, the application will automatically generate a default configuration file named `settings.ini` in the same directory.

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
