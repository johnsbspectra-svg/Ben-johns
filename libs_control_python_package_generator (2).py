"""
libs_control_package_generator.py

Run this script to create a working skeleton Python package for the LIBS Laser-Ablation system.
It generates a folder `libs_control/` with modules, a simple PySide6 GUI, a simulation mode, config, and README.

Usage:
    python libs_control_package_generator.py
    cd libs_control
    python -m libs_control.app

Requirements (for real hardware):
    pip install pyserial pyvisa pyftdi adafruit-circuitpython-ads1x15 PySide6 h5py numpy

The generated package is intentionally simple and portable. Edit `config.yaml` to match ports.

"""
import os
import textwrap

ROOT = 'libs_control'

def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf8') as f:
        f.write(textwrap.dedent(content))

# __init__.py
write(os.path.join(ROOT, '__init__.py'), """
__version__ = '0.1'
""")

# comms.py
write(os.path.join(ROOT, 'comms.py'), """
import serial
import threading
import time
import logging

logger = logging.getLogger('libs.comms')

class SerialDevice:
    def __init__(self, port, baud=115200, timeout=1):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self._lock = threading.Lock()
        self._ser = None

    def open(self):
        if self._ser is None:
            self._ser = serial.Serial(self.port, self.baud, timeout=self.timeout)
            logger.info(f'Opened serial {self.port} @ {self.baud}')

    def close(self):
        if self._ser:
            try:
                self._ser.close()
            except Exception:
                pass
            self._ser = None
            logger.info(f'Closed serial {self.port}')

    def write(self, data: bytes):
        with self._lock:
            self._ser.write(data)
            logger.debug(f'-> {data}')

    def writeline(self, line: str):
        self.write((line + '\r\n').encode())

    def read_until(self, term=b'\n'):
        with self._lock:
            return self._ser.read_until(term)

    def query(self, line: str, wait=0.05):
        self.writeline(line)
        time.sleep(wait)
        resp = self._ser.read_all()
        logger.debug(f'<- {resp}')
        return resp.decode(errors='ignore')
""")

# laser.py (with simulation)
write(os.path.join(ROOT, 'laser.py'), """
import time
import logging
from .comms import SerialDevice

logger = logging.getLogger('libs.laser')

class LaserController:
    def __init__(self, port=None, baud=115200, simulate=False):
        self.simulate = simulate
        self.port = port
        self.baud = baud
        self.dev = None
        self._energy = 10.0
        self._rep = 1

    def connect(self):
        if self.simulate:
            logger.info('Laser (SIM) connected')
            return
        if self.port is None:
            raise RuntimeError('No serial port for laser')
        self.dev = SerialDevice(self.port, baud=self.baud, timeout=0.5)
        self.dev.open()

    def set_energy(self, percent):
        self._energy = float(percent)
        if self.simulate:
            logger.info(f'Laser (SIM) set energy {percent}')
            return
        self.dev.writeline(f'SET EN {percent:.1f}')

    def set_rep_rate(self, hz):
        self._rep = float(hz)
        if self.simulate:
            logger.info(f'Laser (SIM) set rep {hz}')
            return
        self.dev.writeline(f'SET REP {hz}')

    def enable_output(self, on=True):
        if self.simulate:
            logger.info(f'Laser (SIM) enable {on}')
            return
        self.dev.writeline('OUTPUT ON' if on else 'OUTPUT OFF')

    def fire(self):
        # firing should be done via TTL in many systems; here we support direct command for simulation
        if self.simulate:
            logger.info('Laser (SIM) FIRE')
            return True
        self.dev.writeline('FIRE')
        time.sleep(0.01)
        return True

    def get_status(self):
        if self.simulate:
            return 'SIM_OK'
        return self.dev.query('STATUS?')

    def close(self):
        if self.simulate:
            logger.info('Laser (SIM) closed')
            return
        if self.dev:
            self.dev.close()
""")

# gpio_io.py (simulation + optional pyftdi)
write(os.path.join(ROOT, 'gpio_io.py'), """
import time
import logging

logger = logging.getLogger('libs.gpio')

class TTLController:
    def __init__(self, url=None, simulate=False):
        self.simulate = simulate
        self.url = url
        self.state = 0

    def connect(self):
        if self.simulate:
            logger.info('GPIO (SIM) connected')
        else:
            logger.info('GPIO: hardware mode not implemented in this skeleton')

    def set_line(self, pin, level):
        if self.simulate:
            logger.info(f'GPIO (SIM) pin {pin} -> {int(bool(level))}')
            return
        # implement hardware set here

    def pulse(self, pin, width_s=1e-6):
        if self.simulate:
            logger.info(f'GPIO (SIM) pulse pin {pin} width {width_s}s')
            return
        # hardware pulse
        time.sleep(width_s)

    def close(self):
        if self.simulate:
            logger.info('GPIO (SIM) closed')
""")

# stage.py (G-code style, simulation)
write(os.path.join(ROOT, 'stage.py'), """
import time
import logging
from .comms import SerialDevice

logger = logging.getLogger('libs.stage')

class StageController:
    def __init__(self, port=None, baud=115200, simulate=False):
        self.simulate = simulate
        self.port = port
        self.baud = baud
        self.dev = None
        self.pos = {'X':0.0, 'Y':0.0, 'Z':0.0}

    def connect(self):
        if self.simulate:
            logger.info('Stage (SIM) connected')
            return
        if self.port is None:
            raise RuntimeError('No serial port for stage')
        self.dev = SerialDevice(self.port, baud=self.baud, timeout=0.5)
        self.dev.open()

    def home(self):
        if self.simulate:
            self.pos = {'X':0.0, 'Y':0.0, 'Z':0.0}
            logger.info('Stage (SIM) homed')
            return
        self.dev.writeline('G28')

    def move_to(self, x=None, y=None, z=None, feed=500):
        if self.simulate:
            if x is not None: self.pos['X']=float(x)
            if y is not None: self.pos['Y']=float(y)
            if z is not None: self.pos['Z']=float(z)
            logger.info(f"Stage (SIM) move_to {self.pos}")
            time.sleep(0.05)
            return
        parts = []
        if x is not None: parts.append(f'X{x:.4f}')
        if y is not None: parts.append(f'Y{y:.4f}')
        if z is not None: parts.append(f'Z{z:.4f}')
        line = f"G0 {' '.join(parts)} F{feed}"
        self.dev.writeline(line)

    def get_position(self):
        if self.simulate:
            return self.pos.copy()
        return self.dev.query('M114')

    def close(self):
        if self.simulate:
            logger.info('Stage (SIM) closed')
            return
        if self.dev:
            self.dev.close()
""")

# oscilloscope.py (pyvisa optional + simulation)
write(os.path.join(ROOT, 'oscilloscope.py'), """
import logging
import numpy as np

logger = logging.getLogger('libs.scope')

class Oscilloscope:
    def __init__(self, resource=None, simulate=False):
        self.simulate = simulate
        self.resource = resource
        self.connected = False

    def connect(self):
        if self.simulate:
            self.connected = True
            logger.info('Scope (SIM) connected')
            return
        logger.info('Scope: hardware mode not implemented in this skeleton')

    def setup_acquisition(self, channel=1, timescale=1e-6):
        logger.info(f'Setup scope ch{channel} timescale={timescale}')

    def arm_single(self, source='CHAN1', level=0.5, slope='POS'):
        logger.info('Scope arm single (sim)')

    def fetch_waveform(self, channel=1, points=1000):
        if self.simulate:
            t = np.linspace(0, 1e-6, points)
            # synthetic plasma spike + noise
            wf = np.exp(-((t-0.2e-6)/50e-9)**2) * 1.0
            wf += 0.02 * np.random.randn(points)
            return t, wf
        # real instrument: use pyvisa & SCPI commands
        raise RuntimeError('Real scope not implemented in skeleton')

    def close(self):
        logger.info('Scope closed (sim)')
""")

# adc_pd.py (sim)
write(os.path.join(ROOT, 'adc_pd.py'), """
import time
import random

class PhotodiodeADC:
    def __init__(self, address=0x48, simulate=False):
        self.simulate = simulate
        self.addr = address

    def read_voltage(self):
        if self.simulate:
            return 0.1 + 0.05 * random.random()
        # real ADC reading should be implemented here
        raise RuntimeError('Real ADC not implemented in skeleton')

    def read_average(self, n=10, delay=0.001):
        s = 0.0
        for _ in range(n):
            s += self.read_voltage()
            if delay: time.sleep(delay)
        return s / n
""")

# utils/logger.py
write(os.path.join(ROOT, 'utils', 'logger.py'), """
import logging
import sys

def setup_logging(level=logging.INFO):
    fmt = '%(asctime)s [%(name)s] %(levelname)s: %(message)s'
    logging.basicConfig(stream=sys.stdout, level=level, format=fmt)
""")

# config.yaml
write(os.path.join(ROOT, 'config.yaml'), """
# Edit ports and simulation flags here
laser:
  port: null
  baud: 115200
  simulate: true
stage:
  port: null
  baud: 115200
  simulate: true
scope:
  resource: null
  simulate: true
adc:
  address: 0x48
  simulate: true
gpio:
  url: null
  simulate: true
""")

# app.py (PySide6 GUI)
write(os.path.join(ROOT, 'app.py'), """
import sys
import threading
import time
import os
import yaml
from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton, QLabel, QVBoxLayout, QWidget, QTextEdit, QHBoxLayout, QLineEdit
from PySide6.QtCore import Qt, Signal, QObject

from .utils.logger import setup_logging
from .laser import LaserController
from .stage import StageController
from .oscilloscope import Oscilloscope
from .adc_pd import PhotodiodeADC
from .gpio_io import TTLController

setup_logging()

class WorkerSignals(QObject):
    log = Signal(str)

class MainWindow(QMainWindow):
    def __init__(self, cfg):
        super().__init__()
        self.setWindowTitle('LIBS Control - Skeleton')
        self.resize(700,400)
        self.cfg = cfg
        self.signals = WorkerSignals()
        self.signals.log.connect(self.append_log)
        self._build_ui()
        self._create_controllers()

    def _build_ui(self):
        central = QWidget()
        v = QVBoxLayout()

        # control buttons
        h = QHBoxLayout()
        self.btn_connect = QPushButton('Connect')
        self.btn_connect.clicked.connect(self.on_connect)
        h.addWidget(self.btn_connect)

        self.btn_fire = QPushButton('Single Fire')
        self.btn_fire.clicked.connect(self.on_fire)
        self.btn_fire.setEnabled(False)
        h.addWidget(self.btn_fire)

        self.btn_move = QPushButton('Move Stage (10,10)')
        self.btn_move.clicked.connect(self.on_move)
        self.btn_move.setEnabled(False)
        h.addWidget(self.btn_move)

        v.addLayout(h)

        # energy / rep fields
        h2 = QHBoxLayout()
        h2.addWidget(QLabel('Energy %'))
        self.energy_in = QLineEdit('10')
        h2.addWidget(self.energy_in)
        h2.addWidget(QLabel('Rep (Hz)'))
        self.rep_in = QLineEdit('1')
        h2.addWidget(self.rep_in)
        v.addLayout(h2)

        # log output
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        v.addWidget(self.log)

        central.setLayout(v)
        self.setCentralWidget(central)

    def _create_controllers(self):
        # instantiate controllers using config
        self.laser = LaserController(port=self.cfg['laser']['port'], baud=self.cfg['laser']['baud'], simulate=self.cfg['laser'].get('simulate', True))
        self.stage = StageController(port=self.cfg['stage']['port'], baud=self.cfg['stage']['baud'], simulate=self.cfg['stage'].get('simulate', True))
        self.scope = Oscilloscope(resource=self.cfg['scope']['resource'], simulate=self.cfg['scope'].get('simulate', True))
        self.adc = PhotodiodeADC(address=self.cfg['adc']['address'], simulate=self.cfg['adc'].get('simulate', True))
        self.gpio = TTLController(url=self.cfg['gpio']['url'], simulate=self.cfg['gpio'].get('simulate', True))

    def append_log(self, txt):
        ts = time.strftime('%Y-%m-%d %H:%M:%S')
        self.log.append(f'[{ts}] {txt}')

    def on_connect(self):
        self.append_log('Connecting to devices...')
        try:
            self.laser.connect()
            self.stage.connect()
            self.scope.connect()
            self.gpio.connect()
            self.append_log('All devices connected (or simulated)')
            self.btn_fire.setEnabled(True)
            self.btn_move.setEnabled(True)
        except Exception as e:
            self.append_log(f'Connect error: {e}')

    def on_move(self):
        def job():
            self.signals.log.emit('Moving stage to X=10 Y=10 Z=0')
            self.stage.move_to(x=10.0, y=10.0, z=0.0)
            self.signals.log.emit('Stage move complete')
        threading.Thread(target=job, daemon=True).start()

    def on_fire(self):
        energy = float(self.energy_in.text())
        rep = float(self.rep_in.text())
        def job():
            self.signals.log.emit(f'Setting energy {energy}%, rep {rep}Hz')
            self.laser.set_energy(energy)
            self.laser.set_rep_rate(rep)
            self.signals.log.emit('Arming scope')
            self.scope.setup_acquisition(channel=1, timescale=1e-6)
            self.scope.arm_single()
            self.signals.log.emit('Firing laser (SIM)')
            # In many setups laser is triggered via TTL; here we call fire() for demo
            self.laser.fire()
            t,wf = self.scope.fetch_waveform()
            v = self.adc.read_average(20)
            import numpy as np
            peak = float(np.max(wf))
            self.signals.log.emit(f'Waveform captured, peak={peak:.4f} V, photodiode={v:.4f} V')
            # Save a simple HDF5 file
            try:
                import h5py
                import datetime
                fname = f'shot_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.h5'
                with h5py.File(fname,'w') as f:
                    g = f.create_group('waveform')
                    g.create_dataset('time', data=t)
                    g.create_dataset('voltage', data=wf)
                    f.attrs['energy_percent'] = energy
                    f.attrs['rep_hz'] = rep
                self.signals.log.emit(f'Saved HDF5 {fname}')
            except Exception as e:
                self.signals.log.emit(f'Warning: could not save waveform (h5py missing?) {e}')

        threading.Thread(target=job, daemon=True).start()


def load_config(path='config.yaml'):
    import yaml
    with open(path,'r') as f:
        return yaml.safe_load(f)


def main():
    cfg = load_config(os.path.join(os.path.dirname(__file__),'config.yaml'))
    app = QApplication(sys.argv)
    w = MainWindow(cfg)
    w.show()
    sys.exit(app.exec())

if __name__ == '__main__':
    main()
""")

# README
write(os.path.join(ROOT, 'README.md'), """
# LIBS Control - Skeleton

This is a generated skeleton package for controlling a LIBS laser ablation experiment. It includes:
- Laser controller (simulation mode)
- Stage controller (G-code style, simulation)
- Oscilloscope simulator
- Photodiode ADC simulator
- Simple PySide6 GUI application

Run:

```bash
python -m libs_control.app
```

Edit `libs_control/config.yaml` to point to your hardware ports and set `simulate: false` where you have hardware.

This is a starting point — expand the driver implementations to match your instruments' protocols.
""")

# setup scripts
write(os.path.join(ROOT, 'requirements.txt'), """
pyserial
pyvisa
pyftdi
adafruit-circuitpython-ads1x15
PySide6
h5py
numpy
pyyaml
""")

write(os.path.join(ROOT, 'run_example.sh'), """
#!/bin/bash
python -m libs_control.app
""")

print('Project generated in ./libs_control. Run: python -m libs_control.app')
