import os
import webview
import sys
from engine.serial_manager import SerialManager, list_serial_ports
from engine.storage import ensure_dirs, export_csv_report, list_boards, load_board


class DesktopAPI:
    def __init__(self, manager: SerialManager):
        self.manager = manager

    def get_boards(self):
        return list_boards()

    def select_board(self, board_id: str):
        board = load_board(board_id)
        if not board:
            return None
        self.manager.set_board(board)
        return {
            "id": board.get("id", ""),
            "name": board.get("name", ""),
            "description": board.get("description", ""),
            "default_port": board.get("serial", {}).get("default_port", "COM7"),
        }

    def get_ports(self):
        return list_serial_ports()

    def set_port(self, port: str):
        self.manager.set_port(port)
        return True

    def set_mode(self, mode: str):
        self.manager.set_mode(mode)
        return True

    def get_state(self):
        return self.manager.get_state()

    def export_report(self, serial_number: str, operator: str):
        state = self.manager.get_state()
        return export_csv_report(
            board_name=state.get("board_name", "Unknown Board"),
            serial_number=serial_number,
            operator=operator,
            banks_data=state.get("banks", []),
        )


def main():
    ensure_dirs()
    boards = list_boards()
    if not boards:
        raise RuntimeError("No board JSON profiles found in user_data/boards/")

    initial_board = load_board(boards[0]["id"])
    manager = SerialManager(initial_board)
    api = DesktopAPI(manager)

    if getattr(sys, "frozen", False):
        ui_path = os.path.join(sys._MEIPASS, "ui", "index.html")
    else:
        ui_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "index.html")
    window = webview.create_window(
        title="BoardTwin Desktop",
        url=ui_path,
        js_api=api,
        width=1180,
        height=820,
        min_size=(860, 600),
    )

    try:
        webview.start(debug=False)
    finally:
        manager.stop()


if __name__ == "__main__":
    main()