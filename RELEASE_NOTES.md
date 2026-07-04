# Release Notes: v1.0.0

## Core Soft-PLC Architecture & Simulation Mode

This inaugural release establishes the foundational architecture for the high-uptime laboratory automation controller. It replaces legacy software with a robust, object-oriented Python framework designed for continuous industrial operation.

### ✨ Key Features
- **Thread-Safe Connection Manager**: Implemented `threading.Lock()` to prevent race conditions during concurrent polling and manual command injection.
- **Hardware Abstraction Layer**: Standardized `HardwareInterface` class enabling seamless swapping between Modbus and ASCII serial protocols (e.g., Bronkhorst and Alicat).
- **Auto-Recovery Logic**: The background polling loop (`_plc_loop`) now instantly catches hardware disconnects and enters a localized backoff loop until physical connection is restored, ensuring zero software crashes.
- **Simulation Protocol**: Added a fully mocked device class that injects pseudo-random dropouts and sensor noise, allowing developers to test control logic without requiring physical hardware.
