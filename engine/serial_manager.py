import threading
import time
from datetime import datetime

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None

from .evaluator import eval_channel


def list_serial_ports() -> list:
    """Auto-detect available COM/serial ports on the machine."""
    if serial is None:
        return []
    ports = []
    for p in serial.tools.list_ports.comports():
        ports.append({
            "device": p.device,
            "description": p.description or p.device,
        })
    return ports


class SerialManager:
    def __init__(self, initial_board: dict):
        self.lock = threading.Lock()
        self.running = True
        self.board = initial_board
        self.port = initial_board.get("serial", {}).get("default_port", "COM7")
        self.mode = "DEMO"  # Start safely in DEMO until user clicks Live
        self.reconnect_flag = False

        self.state = {
            "connected": False,
            "mode": self.mode,
            "port": self.port,
            "baud": initial_board.get("serial", {}).get("baud", 2400),
            "board_id": initial_board.get("id", ""),
            "board_name": initial_board.get("name", ""),
            "last_update": "Waiting...",
            "error": "",
            "banks": [],
            "hex_log": [],
        }

        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def _add_log(self, direction: str, data_bytes: bytes):
        ts = datetime.now().strftime("%H:%M:%S")
        hex_str = " ".join(f"{b:02X}" for b in data_bytes)
        entry = f"[{ts}] {direction}: {hex_str}"
        with self.lock:
            self.state["hex_log"].insert(0, entry)
            self.state["hex_log"] = self.state["hex_log"][:30]

    def set_board(self, board: dict):
        with self.lock:
            self.board = board
            self.port = board.get("serial", {}).get("default_port", self.port)
            self.state["board_id"] = board.get("id", "")
            self.state["board_name"] = board.get("name", "")
            self.state["port"] = self.port
            self.state["baud"] = board.get("serial", {}).get("baud", 2400)
            self.state["banks"] = []
            self.reconnect_flag = True

    def set_mode(self, mode: str):
        with self.lock:
            self.mode = mode.upper()
            self.state["mode"] = self.mode
            self.reconnect_flag = True

    def set_port(self, port: str):
        with self.lock:
            self.port = port
            self.state["port"] = port
            self.reconnect_flag = True

    def get_state(self) -> dict:
        with self.lock:
            return dict(self.state)

    def _read_frame(self, ser, cmd: bytes, expected_len: int, timeout: float) -> bytes:
        ser.reset_input_buffer()
        ser.write(cmd)
        ser.flush()
        self._add_log("TX", cmd)

        start = time.time()
        buf = bytearray()
        while time.time() - start < timeout:
            n = ser.in_waiting
            if n > 0:
                buf.extend(ser.read(n))
                if len(buf) >= expected_len:
                    frame = bytes(buf[:expected_len])
                    self._add_log("RX", frame)
                    return frame
            time.sleep(0.02)

        frame = bytes(buf)
        if frame:
            self._add_log("RX (partial)", frame)
        return frame

    def _demo_tick(self, board: dict):
        tol = float(board.get("tolerance_c", 4.0))
        open_adc = int(board.get("open_adc", 8063))
        banks_out = []

        for bank in board.get("banks", []):
            demo_vals = bank.get("demo_values", [])
            channels_out = []
            for idx, ch_info in enumerate(bank.get("channels", [])):
                adc = demo_vals[idx] if idx < len(demo_vals) else open_adc
                channels_out.append(eval_channel(ch_info, adc, bank, tol, open_adc))
            banks_out.append({
                "id": bank.get("id", ""),
                "title": bank.get("title", ""),
                "channels": channels_out,
            })

        with self.lock:
            self.state["connected"] = False
            self.state["error"] = ""
            self.state["last_update"] = datetime.now().strftime("%H:%M:%S")
            self.state["banks"] = banks_out

    def _worker(self):
        while self.running:
            with self.lock:
                mode = self.mode
                board = self.board
                port = self.port
                self.reconnect_flag = False

            if mode == "DEMO":
                self._demo_tick(board)
                time.sleep(1.5)
                continue

            if serial is None:
                with self.lock:
                    self.state["connected"] = False
                    self.state["error"] = "pyserial is not installed (pip install pyserial)"
                time.sleep(2.0)
                continue

            ser_cfg = board.get("serial", {})
            baud = int(ser_cfg.get("baud", 2400))
            timeout_s = float(ser_cfg.get("timeout_s", 1.5))
            poll_interval = float(ser_cfg.get("poll_interval_s", 2.2))
            init_frames = [bytes.fromhex(f) for f in ser_cfg.get("init_frames", [])]

            try:
                with serial.Serial(port, baud, timeout=0.5) as ser:
                    ser.rts = True
                    ser.dtr = True
                    time.sleep(0.1)
                    if init_frames:
                        payload = b"".join(init_frames)
                        ser.write(payload)
                        ser.flush()
                        self._add_log("TX INIT", payload)
                        time.sleep(0.15)

                    with self.lock:
                        self.state["connected"] = True
                        self.state["error"] = ""

                    while self.running:
                        with self.lock:
                            if self.mode != "LIVE" or self.reconnect_flag:
                                break
                            cur_board = self.board

                        tol = float(cur_board.get("tolerance_c", 4.0))
                        open_adc = int(cur_board.get("open_adc", 8063))
                        banks_out = []

                        for bank in cur_board.get("banks", []):
                            cmd = bytes.fromhex(bank.get("poll_cmd", ""))
                            exp_len = int(bank.get("expected_len", 20))
                            header = bytes.fromhex(bank.get("header_hex", ""))
                            offset = int(bank.get("offset_bytes", 3))
                            endian = bank.get("endianness", "big")

                            rx = self._read_frame(ser, cmd, exp_len, timeout_s)
                            channels_out = []

                            if len(rx) == exp_len and (not header or rx[:len(header)] == header):
                                for idx, ch_info in enumerate(bank.get("channels", [])):
                                    start = offset + idx * 2
                                    adc = int.from_bytes(rx[start:start + 2], endian)
                                    channels_out.append(eval_channel(ch_info, adc, bank, tol, open_adc))

                            if channels_out:
                                banks_out.append({
                                    "id": bank.get("id", ""),
                                    "title": bank.get("title", ""),
                                    "channels": channels_out,
                                })
                            time.sleep(0.25)

                        with self.lock:
                            self.state["connected"] = True
                            self.state["error"] = ""
                            self.state["last_update"] = datetime.now().strftime("%H:%M:%S")
                            if banks_out:
                                self.state["banks"] = banks_out

                        time.sleep(poll_interval)
            except Exception as exc:
                with self.lock:
                    self.state["connected"] = False
                    self.state["error"] = str(exc)
                time.sleep(2.0)

    def stop(self):
        self.running = False