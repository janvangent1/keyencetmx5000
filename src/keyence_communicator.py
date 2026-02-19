"""TCP/IP communication with Keyence TMX-5000 via Ethernet non-procedural protocol."""

import socket
import re
from typing import Optional, Tuple, List, Dict, Any

# Lazy import to avoid circular deps
def _get_logger():
    from .logger import get_logger
    return get_logger()


# Error code descriptions for ER,**,nn responses
ERROR_CODES = {
    "02": "Command error (invalid command)",
    "03": "Command action disabled (wrong mode or conditions)",
    "22": "Parameter error (value outside valid range)",
    "91": "Timeout error",
}

# Default connection settings
DEFAULT_PORT = 8600
DEFAULT_TIMEOUT = 5.0
COMMAND_DELIMITER = "\r"
RESPONSE_DELIMITERS = ("\r\n", "\r", "\n")


class KeyenceError(Exception):
    """Exception for Keyence device errors."""

    def __init__(self, command: str, error_code: str, message: str):
        self.command = command
        self.error_code = error_code
        self.message = message
        super().__init__(f"Keyence error {error_code}: {message} (command: {command})")


class KeyenceCommunicator:
    """Communicates with Keyence TMX-5000 via Ethernet non-procedural protocol."""

    def __init__(self, timeout: float = DEFAULT_TIMEOUT, verbose: bool = False):
        self._socket: Optional[socket.socket] = None
        self._timeout = timeout
        self._connected = False
        self._verbose = verbose

    def _log(self, msg: str) -> None:
        """Log to file and terminal when verbose mode is on."""
        if self._verbose:
            try:
                _get_logger().info(f"[Keyence] {msg}")
            except Exception:
                print(f"[Keyence] {msg}")

    def is_connected(self) -> bool:
        """Check if connected to the device."""
        return self._connected and self._socket is not None

    def connect(self, ip_address: str, port: int = DEFAULT_PORT) -> bool:
        """Establish TCP connection to the device."""
        try:
            self.disconnect()
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._socket.settimeout(self._timeout)
            self._socket.connect((ip_address, port))
            self._connected = True
            return True
        except (socket.error, OSError) as e:
            self._connected = False
            raise ConnectionError(f"Failed to connect to {ip_address}:{port}: {e}") from e

    def disconnect(self) -> None:
        """Close the connection."""
        if self._socket:
            try:
                self._socket.close()
            except OSError:
                pass
            self._socket = None
        self._connected = False

    def send_command(self, command: str) -> str:
        """
        Send a command and receive the response.
        Raises KeyenceError if the device returns an error response.
        """
        if not self.is_connected():
            raise ConnectionError("Not connected to device")

        cmd = command.strip()
        if not cmd.endswith(COMMAND_DELIMITER):
            cmd += COMMAND_DELIMITER

        self._log(f"SEND: {repr(cmd)}")
        self._socket.sendall(cmd.encode("ascii"))
        response = self._receive_response()
        self._log(f"RECV: {repr(response)}")

        # Check for error response
        if response.upper().startswith("ER,"):
            self._raise_error_response(response, command)

        return response.strip()

    def read_next_line(self) -> str:
        """Read one more line from the socket (for auto-output data after T1)."""
        if not self.is_connected():
            raise ConnectionError("Not connected to device")
        resp = self._receive_response()
        self._log(f"READ: {repr(resp)}")
        return resp.strip()

    def _flush_receive_buffer(self) -> None:
        """Drain any pending data in the socket buffer to stay in sync."""
        self._socket.settimeout(0.1)
        try:
            while True:
                chunk = self._socket.recv(1024)
                if not chunk:
                    break
                self._log(f"Flush discarded: {repr(chunk.decode('ascii', errors='replace')[:100])}")
        except socket.timeout:
            pass
        finally:
            self._socket.settimeout(self._timeout)

    def _receive_response(self) -> str:
        """Receive response from device (until CR/LF)."""
        data = b""
        while True:
            try:
                chunk = self._socket.recv(1024)
                if not chunk:
                    break
                data += chunk
                # Check for line ending
                text = data.decode("ascii", errors="replace")
                for delim in RESPONSE_DELIMITERS:
                    if delim in text:
                        return text.split(delim)[0].strip()
            except socket.timeout:
                break
        return data.decode("ascii", errors="replace").strip()

    def _raise_error_response(self, response: str, command: str) -> None:
        """Parse ER response and raise KeyenceError."""
        match = re.match(r"ER,([^,]+),(\d+)", response, re.IGNORECASE)
        if match:
            cmd = match.group(1)
            code = match.group(2)
            msg = self.get_error_description(code)
            raise KeyenceError(cmd, code, msg)
        raise KeyenceError(command, "?", "Unknown error response: " + response)

    @staticmethod
    def get_error_description(error_code: str) -> str:
        """Map error code to user-friendly description."""
        return ERROR_CODES.get(str(error_code), f"Unknown error code: {error_code}")

    @staticmethod
    def parse_error_response(response: str) -> Tuple[str, str]:
        """Parse ER,**,nn format. Returns (command, error_code)."""
        match = re.match(r"ER,([^,]+),(\d+)", response, re.IGNORECASE)
        if match:
            return match.group(1), match.group(2)
        return "", ""

    def switch_to_run_mode(self) -> str:
        """Send R0 command to switch to run mode."""
        return self.send_command("R0")

    def switch_to_setup_mode(self) -> str:
        """Send S0 command to switch to setup mode."""
        return self.send_command("S0")

    def check_mode(self) -> int:
        """Send RM command. Returns 0=Setup, 1=Run."""
        resp = self.send_command("RM")
        parts = resp.split(",")
        if len(parts) >= 2:
            return int(parts[1])
        return -1

    def get_current_recipe(self) -> int:
        """Send EXR command. Returns recipe number 1-8 (0 may mean recipe 1)."""
        resp = self.send_command("EXR")
        parts = resp.split(",")
        if len(parts) >= 2:
            n = int(parts[1])
            return n if n >= 1 else 1
        return 1

    def change_recipe(self, recipe_number: int) -> str:
        """Send EXW,n command. recipe_number must be 1-8."""
        if not 1 <= recipe_number <= 8:
            raise ValueError("Recipe number must be 1-8")
        return self.send_command(f"EXW,{recipe_number}")

    def trigger_measurement(self) -> str:
        """Send T1 command to trigger measurement."""
        return self.send_command("T1")

    def get_measured_values(
        self,
        tool_ids: Optional[List[int]] = None,
        output_option: int = 2,
        use_auto_output: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Get measured values. When device has auto-output configured (Ethernet non-procedural),
        the data is sent automatically after T1 - do NOT use GM command (causes error 22).
        use_auto_output=True: read the next line from buffer (data sent after T1)
        use_auto_output=False: send GM command (only when auto-output is disabled on device)
        """
        if tool_ids is None:
            tool_ids = []
        if not tool_ids:
            tool_ids = list(range(200, 205))

        if use_auto_output:
            # Device sends measurement data automatically after T1 - read it
            self._log("Reading auto-output data (sent after T1)...")
            resp = self.read_next_line()
            # Check for error
            if resp.upper().startswith("ER,"):
                self._raise_error_response(resp, "GM")
        else:
            # Use GM command (when auto-output disabled)
            t = min(len(tool_ids), 5)
            tool_ids = tool_ids[:t]
            ids_str = ",".join(str(tid) for tid in tool_ids)
            cmd = f"GM,{output_option},{t},{ids_str}"
            self._log(f"GM command: tool_ids={tool_ids}, output_option={output_option}")
            resp = self.send_command(cmd)

        # Parse: +0007.141,+0007.637,+0000.335,-999999.999,+000000.496
        parts = [p.strip() for p in resp.split(",")]
        self._log(f"Measurement response parts: {parts}")

        result = []

        if len(parts) >= 2 and parts[0].upper() == "GM":
            # Standard GM,t,m,j,... format
            idx = 2
            for tid in tool_ids:
                if idx >= len(parts):
                    break
                value_str = parts[idx]
                idx += 1
                info = 0
                judgment = 0
                if output_option >= 1 and idx < len(parts):
                    info = int(parts[idx]) if parts[idx].lstrip("-").isdigit() else 0
                    idx += 1
                if output_option >= 2 and idx < len(parts):
                    judgment = int(parts[idx]) if parts[idx].lstrip("-").isdigit() else 0
                    idx += 1
                result.append({"tool_id": tid, "value": value_str, "judgment": judgment, "info": info})
        else:
            # Values-only format (auto-output)
            for i, value_str in enumerate(parts):
                tid = 200 + i
                try:
                    val = float(value_str)
                    judgment = 1 if (val <= -99999 or val >= 999999) else 0
                except ValueError:
                    judgment = 1
                result.append({"tool_id": tid, "value": value_str, "judgment": judgment, "info": 0})

        return result

    def reset_measured_values(self) -> str:
        """Send MSR command (reset for active recipe)."""
        return self.send_command("MSR")

    def reset_all_measured_values(self) -> str:
        """Send RSA command (reset all recipes)."""
        return self.send_command("RSA")

    def enable_trigger_input(self, enabled: bool = True) -> str:
        """Send TE,n command. n=0 disabled, 1 enabled."""
        n = 1 if enabled else 0
        return self.send_command(f"TE,{n}")

    def clear_error(self) -> str:
        """Send CE command to clear error status."""
        return self.send_command("CE")

    def reset(self) -> str:
        """Send RS command (clears buffers, initializes outputs, clears measurement count)."""
        return self.send_command("RS")

    def reboot(self) -> str:
        """Send RB command (saves settings and reboots system)."""
        return self.send_command("RB")

    def save_program(self) -> str:
        """Send SS command (saves current program and global settings)."""
        return self.send_command("SS")

    def get_version_info(self) -> Dict[str, str]:
        """Send VI command. Returns dict with model and version."""
        resp = self.send_command("VI")
        parts = resp.split(",")
        if len(parts) >= 2:
            return {"model": parts[1], "version": parts[2] if len(parts) > 2 else ""}
        return {"model": "", "version": ""}

    def get_date_time(self) -> str:
        """Send TR command. Returns date/time string."""
        return self.send_command("TR")

    def get_program_info(self) -> Dict[str, Any]:
        """Send PR command. Returns SD card number and program number."""
        resp = self.send_command("PR")
        parts = resp.split(",")
        if len(parts) >= 3:
            return {"sd_card": int(parts[1]), "program": int(parts[2])}
        return {"sd_card": 0, "program": 0}
