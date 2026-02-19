"""Main GUI application for Keyence TMX-5000 measurement control."""

import sys
import time
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from .app_paths import get_app_dir
from .logger import init_logging, get_logger, log_path
from .keyence_communicator import KeyenceCommunicator, KeyenceError
from .excel_exporter import ExcelExporter
from .config import load_config, update_config

# Default tool IDs to fetch (device has 5 tools; requesting 12 causes error 22)
DEFAULT_TOOL_IDS = list(range(200, 205))


class KeyenceApp:
    """Main application window."""

    def __init__(self):
        init_logging()
        self._log = get_logger()
        self.root = tk.Tk()
        self.root.title("Keyence TMX-5000 Measurement Control")
        self.root.minsize(600, 500)
        self.config = load_config()
        self.root.geometry(self.config.get("window_geometry", "800x600"))

        self.comm = KeyenceCommunicator(verbose=True)
        data_dir = self.config.get("data_dir")
        if not data_dir:
            data_dir = str(get_app_dir() / "data")
        self.exporter = ExcelExporter(data_dir=data_dir)

        self._current_recipe = self.config.get("last_recipe", 1)
        self._current_lot = self.config.get("last_lot_number", "")
        self._recent_results: List[Dict[str, Any]] = []

        self._build_ui()

    def _build_ui(self) -> None:
        """Build the user interface."""
        # Menu bar
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Exit", command=self._on_exit)
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self._on_about)
        help_menu.add_command(label="Open log file location", command=self._on_open_log)

        main = ttk.Frame(self.root, padding=10)
        main.pack(fill=tk.BOTH, expand=True)

        # Connection panel
        conn_frame = ttk.LabelFrame(main, text="Connection", padding=5)
        conn_frame.pack(fill=tk.X, pady=(0, 5))

        row1 = ttk.Frame(conn_frame)
        row1.pack(fill=tk.X)
        ttk.Label(row1, text="IP Address:").pack(side=tk.LEFT, padx=(0, 5))
        self.ip_var = tk.StringVar(value=self.config.get("ip_address", "192.168.0.10"))
        self.ip_entry = ttk.Entry(row1, textvariable=self.ip_var, width=16)
        self.ip_entry.pack(side=tk.LEFT, padx=(0, 15))
        ttk.Label(row1, text="Port:").pack(side=tk.LEFT, padx=(0, 5))
        self.port_var = tk.StringVar(value=str(self.config.get("port", 8600)))
        self.port_entry = ttk.Entry(row1, textvariable=self.port_var, width=6)
        self.port_entry.pack(side=tk.LEFT, padx=(0, 15))

        self.connect_btn = ttk.Button(row1, text="Connect", command=self._on_connect)
        self.connect_btn.pack(side=tk.LEFT, padx=(0, 5))
        self.disconnect_btn = ttk.Button(row1, text="Disconnect", command=self._on_disconnect, state=tk.DISABLED)
        self.disconnect_btn.pack(side=tk.LEFT, padx=(0, 5))

        self.status_label = ttk.Label(conn_frame, text="Disconnected", foreground="gray")
        self.status_label.pack(anchor=tk.W, pady=(5, 0))
        self.version_label = ttk.Label(conn_frame, text="", foreground="gray")
        self.version_label.pack(anchor=tk.W)

        # Recipe selection
        recipe_frame = ttk.LabelFrame(main, text="Recipe", padding=5)
        recipe_frame.pack(fill=tk.X, pady=(0, 5))

        row2 = ttk.Frame(recipe_frame)
        row2.pack(fill=tk.X)
        ttk.Label(row2, text="Recipe:").pack(side=tk.LEFT, padx=(0, 5))
        self.recipe_var = tk.StringVar(value=str(self._current_recipe))
        self.recipe_combo = ttk.Combobox(row2, textvariable=self.recipe_var, values=[str(i) for i in range(1, 9)], width=5, state="readonly")
        self.recipe_combo.pack(side=tk.LEFT, padx=(0, 5))
        self.recipe_combo.bind("<<ComboboxSelected>>", self._on_recipe_changed)
        ttk.Button(row2, text="Apply", command=self._on_apply_recipe).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(row2, text="Refresh from Device", command=self._on_refresh_recipe).pack(side=tk.LEFT, padx=(0, 5))

        # Lot number
        lot_frame = ttk.LabelFrame(main, text="Lot Number", padding=5)
        lot_frame.pack(fill=tk.X, pady=(0, 5))

        row3 = ttk.Frame(lot_frame)
        row3.pack(fill=tk.X)
        ttk.Label(row3, text="Lot Number:").pack(side=tk.LEFT, padx=(0, 5))
        self.lot_var = tk.StringVar(value=self._current_lot)
        self.lot_entry = ttk.Entry(row3, textvariable=self.lot_var, width=20)
        self.lot_entry.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(row3, text="Set Lot", command=self._on_set_lot).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(row3, text="New Lot", command=self._on_new_lot).pack(side=tk.LEFT, padx=(0, 5))
        self.lot_status_label = ttk.Label(row3, text=f"Lot: {self._current_lot}" if self._current_lot else "No lot set", foreground="gray")
        self.lot_status_label.pack(side=tk.LEFT, padx=(15, 0))

        # Data storage location
        row3b = ttk.Frame(lot_frame)
        row3b.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(row3b, text="Data folder:").pack(side=tk.LEFT, padx=(0, 5))
        self.data_dir_var = tk.StringVar(value=str(self.exporter.get_data_dir()))
        self.data_dir_entry = ttk.Entry(row3b, textvariable=self.data_dir_var, width=50)
        self.data_dir_entry.pack(side=tk.LEFT, padx=(0, 5), fill=tk.X, expand=True)
        ttk.Button(row3b, text="Browse...", command=self._on_browse_data_dir).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(row3b, text="Apply", command=self._on_apply_data_dir).pack(side=tk.LEFT, padx=(0, 5))

        # Measurement control
        meas_frame = ttk.LabelFrame(main, text="Measurement", padding=10)
        meas_frame.pack(fill=tk.X, pady=(0, 5))

        # Large centered Trigger Measurement button
        trigger_frame = ttk.Frame(meas_frame)
        trigger_frame.pack(fill=tk.X, pady=(0, 8))
        style = ttk.Style()
        style.configure("Trigger.TButton", font=("", 14, "bold"), padding=(20, 12))
        self.trigger_btn = ttk.Button(
            trigger_frame, text="Trigger Measurement", command=self._on_trigger, state=tk.DISABLED, style="Trigger.TButton"
        )
        self.trigger_btn.pack(expand=True)

        # Secondary buttons row
        row4 = ttk.Frame(meas_frame)
        row4.pack(fill=tk.X)
        ttk.Button(row4, text="Clear Error", command=self._on_clear_error).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(row4, text="Reset Device", command=self._on_reset_device).pack(side=tk.LEFT, padx=(0, 5))

        self.meas_status_label = ttk.Label(meas_frame, text="", foreground="gray")
        self.meas_status_label.pack(anchor=tk.W, pady=(5, 0))

        # Results display
        results_frame = ttk.LabelFrame(main, text="Results", padding=5)
        results_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 5))

        self.results_text = scrolledtext.ScrolledText(results_frame, height=12, wrap=tk.WORD, state=tk.DISABLED)
        self.results_text.pack(fill=tk.BOTH, expand=True)
        ttk.Button(results_frame, text="Clear Results", command=self._clear_results).pack(anchor=tk.W, pady=(5, 0))

        self.root.protocol("WM_DELETE_WINDOW", self._on_exit)

    def _set_status(self, text: str, is_error: bool = False) -> None:
        """Update connection status label."""
        self.status_label.config(text=text, foreground="red" if is_error else "green" if "Connected" in text else "gray")

    def _set_meas_status(self, text: str, is_error: bool = False) -> None:
        """Update measurement status label."""
        self.meas_status_label.config(text=text, foreground="red" if is_error else "gray")

    def _update_connection_state(self, connected: bool) -> None:
        """Update UI based on connection state."""
        self.connect_btn.config(state=tk.NORMAL if not connected else tk.DISABLED)
        self.disconnect_btn.config(state=tk.NORMAL if connected else tk.DISABLED)
        self.trigger_btn.config(state=tk.NORMAL if connected else tk.DISABLED)
        self.ip_entry.config(state=tk.DISABLED if connected else tk.NORMAL)
        self.port_entry.config(state=tk.DISABLED if connected else tk.NORMAL)
        if connected:
            self._set_status("Connected")
        else:
            self._set_status("Disconnected")
            self.version_label.config(text="")

    def _on_connect(self) -> None:
        """Handle Connect button."""
        ip = self.ip_var.get().strip()
        try:
            port = int(self.port_var.get())
        except ValueError:
            self._set_status("Invalid port", is_error=True)
            return
        if not ip:
            self._set_status("Enter IP address", is_error=True)
            return

        try:
            self._log.info(f"[GUI] Connecting to {ip}:{port}...")
            self.comm.connect(ip, port)
            self._log.info("[GUI] Connected, switching to run mode (R0)...")
            self.comm.switch_to_run_mode()
            mode = self.comm.check_mode()
            if mode != 1:
                self._set_meas_status("Device may not be in Run mode", is_error=True)
            info = self.comm.get_version_info()
            self.version_label.config(text=f"{info.get('model', '')} {info.get('version', '')}")
            self._current_recipe = self.comm.get_current_recipe()
            self.recipe_var.set(str(self._current_recipe))
            update_config(last_recipe=self._current_recipe)
            self._update_connection_state(True)
            self._set_meas_status("Ready")
            update_config(ip_address=ip, port=port)
        except ConnectionError as e:
            self._log.error(f"[GUI] Connection failed: {e}")
            self._set_status(str(e), is_error=True)
            self.comm.disconnect()
        except KeyenceError as e:
            self._log.error(f"[GUI] Device error: {e}")
            self._set_status(f"Device error: {e.message}", is_error=True)
            self.comm.disconnect()
        except Exception as e:
            import traceback
            self._log.error(f"[GUI] Error: {e}\n{traceback.format_exc()}")
            self._set_status(f"Error: {e}", is_error=True)
            self.comm.disconnect()

    def _on_disconnect(self) -> None:
        """Handle Disconnect button."""
        self.comm.disconnect()
        self._update_connection_state(False)

    def _on_recipe_changed(self, event=None) -> None:
        """Recipe combo changed."""
        pass

    def _on_apply_recipe(self) -> None:
        """Apply selected recipe to device."""
        if not self.comm.is_connected():
            self._set_meas_status("Not connected", is_error=True)
            return
        try:
            n = int(self.recipe_var.get())
            if not 1 <= n <= 8:
                self._set_meas_status("Recipe must be 1-8", is_error=True)
                return
            self.comm.change_recipe(n)
            self._current_recipe = n
            update_config(last_recipe=n)
            self._set_meas_status(f"Recipe {n} applied")
        except KeyenceError as e:
            self._set_meas_status(f"Error: {e.message}", is_error=True)
        except ValueError:
            self._set_meas_status("Invalid recipe", is_error=True)

    def _on_refresh_recipe(self) -> None:
        """Read current recipe from device."""
        if not self.comm.is_connected():
            self._set_meas_status("Not connected", is_error=True)
            return
        try:
            n = self.comm.get_current_recipe()
            self._current_recipe = n
            self.recipe_var.set(str(n))
            update_config(last_recipe=n)
            self._set_meas_status(f"Recipe {n} (from device)")
        except KeyenceError as e:
            self._set_meas_status(f"Error: {e.message}", is_error=True)

    def _on_set_lot(self) -> None:
        """Set current lot number."""
        lot = self.lot_var.get().strip()
        if not lot:
            self._set_meas_status("Enter lot number", is_error=True)
            return
        self._current_lot = lot
        self.exporter.ensure_lot_file_exists(lot)
        update_config(last_lot_number=lot)
        self.lot_status_label.config(text=f"Lot: {lot}")

    def _on_new_lot(self) -> None:
        """Clear lot and start new."""
        self.lot_var.set("")
        self._current_lot = ""
        update_config(last_lot_number="")
        self.lot_status_label.config(text="No lot set")

    def _on_browse_data_dir(self) -> None:
        """Open folder browser to select data storage location."""
        initial = self.data_dir_var.get() or str(get_app_dir() / "data")
        folder = filedialog.askdirectory(title="Select folder for Excel data", initialdir=initial)
        if folder:
            self.data_dir_var.set(folder)
            self._on_apply_data_dir()

    def _on_apply_data_dir(self) -> None:
        """Apply the data directory from the entry field."""
        folder = self.data_dir_var.get().strip()
        if not folder:
            return
        try:
            self.exporter.set_data_dir(folder)
            update_config(data_dir=folder)
            self._set_meas_status(f"Data folder: {folder}")
        except Exception as e:
            self._set_meas_status(f"Invalid folder: {e}", is_error=True)

    def _on_trigger(self) -> None:
        """Trigger measurement."""
        if not self.comm.is_connected():
            self._set_meas_status("Not connected", is_error=True)
            self._log.info("[GUI] Trigger: Not connected")
            return
        try:
            self._log.info("[GUI] Clearing error...")
            self.comm.clear_error()
        except (KeyenceError, ConnectionError) as e:
            self._log.info(f"[GUI] Clear error: {e}")

        try:
            self._log.info("[GUI] Sending T1 trigger...")
            self.comm.trigger_measurement()
            self._log.info("[GUI] Reading auto-output measurement data...")
            tool_data = self.comm.get_measured_values(tool_ids=DEFAULT_TOOL_IDS, output_option=2)
            self._log.info(f"[GUI] get_measured_values returned {len(tool_data)} tools: {tool_data}")
            if not tool_data:
                self._set_meas_status("No measurement data received", is_error=True)
                self._log.warning("[GUI] No measurement data received - check GM response in log file")
                return

            ts = datetime.now()
            self._recent_results.append({"timestamp": ts, "recipe": self._current_recipe, "tool_data": tool_data})

            # Display
            lines = []
            for td in tool_data:
                j = "OK" if td.get("judgment", 0) == 0 else "NG"
                lines.append(f"Tool {td['tool_id']}: {td['value']}  {j}")
            self._append_results(f"[{ts.strftime('%Y-%m-%d %H:%M:%S')}] Recipe {self._current_recipe}\n" + "\n".join(lines) + "\n\n")

            # Excel
            if self._current_lot:
                self.exporter.add_measurement(self._current_lot, ts, self._current_recipe, tool_data)
                self._set_meas_status(f"Measurement saved to lot {self._current_lot}")
            else:
                self._set_meas_status("Measurement OK (no lot set - not saved to Excel)")
        except KeyenceError as e:
            self._log.error(f"[GUI] KeyenceError: {e}")
            self._set_meas_status(f"Error: {e.message}", is_error=True)
            self._append_results(f"ERROR: {e.message}\n\n", is_error=True)
        except ConnectionError as e:
            self._log.error(f"[GUI] ConnectionError: {e}")
            self._set_meas_status(str(e), is_error=True)
        except Exception as e:
            import traceback
            self._log.error(f"[GUI] Exception: {e}")
            self._log.error(traceback.format_exc())
            self._set_meas_status(f"Error: {e}", is_error=True)
            self._append_results(f"ERROR: {e}\n\n", is_error=True)

    def _append_results(self, text: str, is_error: bool = False) -> None:
        """Append text to results area."""
        self.results_text.config(state=tk.NORMAL)
        if is_error:
            self.results_text.insert(tk.END, text, "error")
            self.results_text.tag_config("error", foreground="red")
        else:
            self.results_text.insert(tk.END, text)
        self.results_text.see(tk.END)
        self.results_text.config(state=tk.DISABLED)

    def _clear_results(self) -> None:
        """Clear results display."""
        self.results_text.config(state=tk.NORMAL)
        self.results_text.delete(1.0, tk.END)
        self.results_text.config(state=tk.DISABLED)
        self._recent_results.clear()

    def _on_clear_error(self) -> None:
        """Send CE command."""
        if not self.comm.is_connected():
            self._set_meas_status("Not connected", is_error=True)
            return
        try:
            self.comm.clear_error()
            self._set_meas_status("Error cleared")
        except KeyenceError as e:
            self._set_meas_status(f"Error: {e.message}", is_error=True)

    def _on_reset_device(self) -> None:
        """Send RS command with confirmation."""
        if not self.comm.is_connected():
            self._set_meas_status("Not connected", is_error=True)
            return
        if not messagebox.askyesno("Reset Device", "Reset the device? This clears buffers and measurement count."):
            return
        try:
            self.comm.reset()
            self._set_meas_status("Device reset")
            self._on_refresh_recipe()
        except KeyenceError as e:
            self._set_meas_status(f"Error: {e.message}", is_error=True)

    def _on_about(self) -> None:
        """Show About dialog."""
        messagebox.showinfo("About", "Keyence TMX-5000 Measurement Control\n\nPython GUI for Ethernet non-procedural communication.")

    def _on_open_log(self) -> None:
        """Show log file location."""
        p = log_path()
        messagebox.showinfo(
            "Debug Log",
            f"All output is logged to:\n{p}\n\n"
            "When connected to the device, internet may drop.\n"
            "Disconnect, reconnect to internet, and share this log file for troubleshooting.",
        )

    def _on_exit(self) -> None:
        """Exit application."""
        try:
            geom = self.root.geometry()
            update_config(window_geometry=geom)
        except Exception:
            pass
        self.comm.disconnect()
        self.root.destroy()
        sys.exit(0)

    def run(self) -> None:
        """Start the application."""
        self.root.mainloop()


def main() -> None:
    """Entry point."""
    if sys.version_info < (3, 7):
        print("Python 3.7 or higher required")
        sys.exit(1)
    app = KeyenceApp()
    app.run()


if __name__ == "__main__":
    main()
