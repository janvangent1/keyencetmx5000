# Keyence TMX-5000 Measurement Control

Python GUI application for communicating with the Keyence TMX-5000 measurement device via Ethernet non-procedural communication protocol. Trigger measurements, select recipes, manage lot numbers, and export timestamped results to Excel files.

## Requirements

- Python 3.7 or higher
- Keyence TMX-5000 controller with Ethernet connection
- Network configured: default controller IP `192.168.0.10`, port `8600`

## Setup

1. Create and activate the virtual environment:

   ```bash
   python -m venv venv
   ```

   Windows (PowerShell):
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```

   Windows (Command Prompt):
   ```cmd
   venv\Scripts\activate.bat
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

## Running the Application

**Option 1 – Executable (no Python required):**

```bash
dist\Keyence_TMX5000.exe
```

Config, log, and default data folder are created next to the .exe.

**Option 2 – From source:**

```bash
python run.py
```

## Building the Executable

To create a single-file .exe:

```bash
pip install pyinstaller
python build_exe.py
```

Output: `dist/Keyence_TMX5000.exe`

## Usage

1. **Connection**
   - Enter the IP address of your TMX-5000 (default: 192.168.0.10)
   - Enter the port (default: 8600)
   - Click **Connect** to establish connection and switch to Run mode

2. **Recipe**
   - Select recipe 1–8 from the dropdown
   - Click **Apply** to send the recipe to the device
   - Click **Refresh from Device** to read the current recipe

3. **Lot Number**
   - Enter a lot number and click **Set Lot**
   - A new Excel file is created for each lot in the `data/` folder
   - Click **New Lot** to clear and start a new lot

4. **Measurement**
   - Click **Trigger Measurement** to trigger a measurement and fetch results
   - Results are displayed in the Results area and appended to the lot’s Excel file
   - **Clear Error** sends the CE command to clear device errors
   - **Reset Device** sends the RS command (with confirmation)

5. **Excel Output**
   - Files are saved in `data/` as `Lot_{lot_number}_{timestamp}.xlsx`
   - Columns: Timestamp, Recipe Number, Tool ID, Measured Value, Judgment (OK/NG), Lot Number

## Configuration

Settings are stored in `config.json` in the project root and persist between sessions:

- **ip_address** – TMX-5000 IP (saved on connect)
- **port** – TCP port (saved on connect)
- **last_recipe** – Last selected recipe (1–8)
- **last_lot_number** – Last lot number entered
- **window_geometry** – Window size and position (saved on exit)
- **data_dir** – Folder where Excel files are stored

## Project Structure

```
Keyence TMX5000/
├── venv/                 # Virtual environment
├── src/
│   ├── main.py           # GUI application
│   ├── keyence_communicator.py  # TCP/IP communication
│   ├── excel_exporter.py # Excel file management
│   └── config.py         # Configuration
├── data/                 # Excel output files
├── requirements.txt
├── run.py                # Launch script
└── README.md
```

## Debug Logging (Offline Troubleshooting)

When you connect to the device over Ethernet, your internet may drop. All output is logged to **`keyence_debug.log`** in the project root. After disconnecting from the device and reconnecting to the internet, share this log file for troubleshooting.

- **GUI**: Help > Open log file location

## Troubleshooting

- **No reply from device**: Check IP address, subnet mask, and Ethernet cable
- **Error 03**: Ensure the device is in Run mode
- **Error 91**: Timeout – check connection and device status
- **Error 22**: Parameter error – check value ranges (e.g., recipe 1–8)

## Communication Protocol

The application uses the Keyence TMX-5000 Ethernet non-procedural communication protocol. Commands are sent as ASCII text with CR delimiter over TCP port 8600. See the Keyence documentation for full command reference.
