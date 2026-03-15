# Script to run the desktop application
from desktop.app import QtApp

if __name__ == "__main__":
    app = QtApp()
    raise SystemExit(app.run())
