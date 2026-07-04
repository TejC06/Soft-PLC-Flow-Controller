import threading
import time
import logging
from abc import ABC, abstractmethod
import random
from typing import Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(levelname)s] - %(threadName)s - %(message)s'
)
logger = logging.getLogger("SoftPLC")

# ==========================================
# 1. Abstract Hardware Interface Pattern
# ==========================================
class HardwareInterface(ABC):
    """Abstract base class for device protocols (Modbus, ASCII, etc.)."""
    
    @abstractmethod
    def connect(self, port: str, baudrate: int) -> bool:
        pass
        
    @abstractmethod
    def disconnect(self) -> None:
        pass
        
    @abstractmethod
    def send_command(self, cmd: str) -> str:
        pass
        
    @abstractmethod
    def is_connected(self) -> bool:
        pass

# ==========================================
# Concrete Protocols
# ==========================================
class ModbusProtocol(HardwareInterface):
    """Implementation for Modbus RTU serial devices."""
    def __init__(self):
        self._connected = False
        self._port = None
        
    def connect(self, port: str, baudrate: int) -> bool:
        # In a real scenario, this would initialize minimalmodbus or pymodbus
        logger.info(f"ModbusProtocol attempting to connect to {port} at {baudrate} baud...")
        self._port = port
        self._connected = True
        return True
        
    def disconnect(self) -> None:
        logger.info("ModbusProtocol disconnecting...")
        self._connected = False
        
    def send_command(self, cmd: str) -> str:
        if not self._connected:
            raise ConnectionError(f"Cannot send command '{cmd}', Modbus device not connected.")
        return f"MODBUS_ACK: {cmd}"
        
    def is_connected(self) -> bool:
        return self._connected

class AsciiProtocol(HardwareInterface):
    """Implementation for ASCII command line devices (e.g., Alicat standard)."""
    def __init__(self):
        self._connected = False
        self._port = None
        
    def connect(self, port: str, baudrate: int) -> bool:
        # In a real scenario, this would initialize pyserial
        logger.info(f"AsciiProtocol attempting to connect to {port} at {baudrate} baud...")
        self._port = port
        self._connected = True
        return True
        
    def disconnect(self) -> None:
        logger.info("AsciiProtocol disconnecting...")
        self._connected = False
        
    def send_command(self, cmd: str) -> str:
        if not self._connected:
            raise ConnectionError(f"Cannot send command '{cmd}', ASCII device not connected.")
        return f"ASCII_ACK: {cmd}"
        
    def is_connected(self) -> bool:
        return self._connected

class SimulationProtocol(HardwareInterface):
    """Mock protocol for simulation mode."""
    def __init__(self):
        self._connected = False
        self._port = None
        self._flow_rate = 0.0
        
    def connect(self, port: str, baudrate: int) -> bool:
        logger.info(f"[SIMULATION] Connecting to virtual port {port}...")
        self._port = port
        self._connected = True
        return True
        
    def disconnect(self) -> None:
        logger.info("[SIMULATION] Disconnecting virtual port...")
        self._connected = False
        
    def send_command(self, cmd: str) -> str:
        if not self._connected:
            raise ConnectionError("[SIMULATION] Device physically disconnected.")
        
        # Simulate occasional random hardware dropouts (5% chance)
        if random.random() < 0.05:
            self._connected = False
            raise ConnectionError("[SIMULATION] Simulated hardware dropout occurred!")
            
        if cmd.startswith("SET_FLOW"):
            self._flow_rate = float(cmd.split(":")[1])
            return f"ACK: Flow set to {self._flow_rate} SCCM"
        elif cmd == "GET_FLOW":
            # Add some noise to the reading
            reading = self._flow_rate + random.uniform(-0.5, 0.5)
            return f"FLOW:{reading:.2f}"
        return "ACK"
        
    def is_connected(self) -> bool:
        return self._connected

# ==========================================
# 2. Thread-Safe Connection Manager
# ==========================================
class ConnectionManager:
    """Manages thread-safe access to the hardware interface."""
    def __init__(self, interface: HardwareInterface):
        self.interface = interface
        self.lock = threading.Lock()
        
    def connect(self, port: str, baudrate: int = 9600) -> bool:
        with self.lock:
            try:
                return self.interface.connect(port, baudrate)
            except Exception as e:
                logger.error(f"Connection error: {e}")
                return False
                
    def disconnect(self) -> None:
        with self.lock:
            self.interface.disconnect()
            
    def execute_command(self, cmd: str) -> Optional[str]:
        with self.lock:
            try:
                return self.interface.send_command(cmd)
            except ConnectionError as e:
                logger.warning(f"Hardware execution failed: {e}")
                raise
            except Exception as e:
                logger.error(f"Unexpected error executing command '{cmd}': {e}")
                raise

# ==========================================
# 3. Soft PLC Core Logic
# ==========================================
class SoftPLC:
    """Main controller running background polling and recovery loops."""
    def __init__(self, port: str, protocol: str = "simulation"):
        self.port = port
        self.baudrate = 9600
        self._running = False
        self._plc_thread = None
        
        # Select Protocol
        if protocol.lower() == "modbus":
            interface = ModbusProtocol()
        elif protocol.lower() == "ascii":
            interface = AsciiProtocol()
        else:
            interface = SimulationProtocol()
            
        self.conn_mgr = ConnectionManager(interface)
        
    def start(self):
        """Starts the PLC background thread."""
        self._running = True
        self._plc_thread = threading.Thread(target=self._plc_loop, name="PLC-LoopThread", daemon=True)
        self._plc_thread.start()
        logger.info("Soft PLC started.")
        
    def stop(self):
        """Stops the PLC background thread."""
        logger.info("Stopping Soft PLC...")
        self._running = False
        if self._plc_thread:
            self._plc_thread.join(timeout=2.0)
        self.conn_mgr.disconnect()
        logger.info("Soft PLC fully stopped.")
        
    def set_flow_rate(self, rate: float):
        """Thread-safe external API to set flow rate."""
        try:
            response = self.conn_mgr.execute_command(f"SET_FLOW:{rate}")
            logger.info(f"Command successful: {response}")
        except ConnectionError:
            logger.error("Failed to set flow rate - device is currently disconnected.")

    # ==========================================
    # 4. Hardware Disconnect & Recovery Loop
    # ==========================================
    def _plc_loop(self):
        """Main background polling and recovery loop."""
        # Initial connection
        self._attempt_connection()
        
        while self._running:
            if not self.conn_mgr.interface.is_connected():
                logger.warning("Device offline. Attempting recovery...")
                self._attempt_connection()
                time.sleep(2) # Backoff before next retry
                continue
                
            try:
                # Normal PLC Polling Cycle (e.g., read flow rate)
                response = self.conn_mgr.execute_command("GET_FLOW")
                if response:
                    logger.info(f"Poll Data - {response}")
                    
            except ConnectionError:
                # Handled internally, will trigger recovery on next loop iteration
                pass
                
            time.sleep(1) # Polling interval (1 Hz)
            
    def _attempt_connection(self):
        """Tries to connect to the hardware."""
        success = self.conn_mgr.connect(self.port, self.baudrate)
        if success:
            logger.info(f"Successfully connected to {self.port}")
        else:
            logger.error(f"Failed to connect to {self.port}")

# ==========================================
# 5. Usage Example (Simulation Mode)
# ==========================================
if __name__ == "__main__":
    logger.info("=== Starting Soft-PLC Flow Controller (Simulation Mode) ===")
    
    # Initialize in simulation mode to allow running without physical hardware
    plc = SoftPLC(port="COM3", protocol="simulation")
    
    try:
        plc.start()
        
        # Simulate changing setpoints over time
        time.sleep(2)
        logger.info(">>> User Action: Setting flow to 50.0 SCCM")
        plc.set_flow_rate(50.0)
        
        time.sleep(5)
        logger.info(">>> User Action: Setting flow to 125.5 SCCM")
        plc.set_flow_rate(125.5)
        
        # Let the polling and potential simulated disconnects run
        time.sleep(10)
        
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received.")
    finally:
        plc.stop()
        logger.info("=== Soft-PLC Shut Down Complete ===")
