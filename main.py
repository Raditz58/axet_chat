import sys

from PySide6.QtWidgets import QApplication

from main_window import ChatWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = ChatWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
