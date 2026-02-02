"""
Hardware output abstraction for SAIR.
Provides unified interface for mock (console) and real ESP32 hardware output.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from datetime import datetime
import json
import urllib.request
import urllib.error


class HardwareOutput(ABC):
    """Abstract base class for hardware output."""

    @abstractmethod
    def send_status(self, status: Dict[str, Any]) -> bool:
        """Send status update to hardware.

        Args:
            status: Dictionary containing:
                - accident: bool - whether accident detected
                - lane: int - lane number (1-indexed)
                - confidence: float - detection confidence
                - timestamp: str - ISO format timestamp

        Returns:
            True if successfully sent, False otherwise
        """
        pass

    @abstractmethod
    def send_lane_status(self, lane_statuses: Dict[int, str]) -> bool:
        """Send status for all lanes.

        Args:
            lane_statuses: Dict mapping lane number to status ("normal" or "blocked")

        Returns:
            True if successfully sent, False otherwise
        """
        pass


class MockOutput(HardwareOutput):
    """Mock hardware output that prints to console.
    Use this for development without hardware.
    """

    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self.last_status = None

    def send_status(self, status: Dict[str, Any]) -> bool:
        self.last_status = status
        if self.verbose:
            accident = status.get('accident', False)
            lane = status.get('lane', 0)
            confidence = status.get('confidence', 0)
            timestamp = status.get('timestamp', datetime.now().isoformat())

            if accident:
                print(f"\n{'='*50}")
                print(f"[MOCK ESP32] ACCIDENT DETECTED!")
                print(f"  Lane: {lane}")
                print(f"  Confidence: {confidence:.2f}")
                print(f"  Time: {timestamp}")
                print(f"{'='*50}\n")
            else:
                print(f"[MOCK ESP32] Status: Normal | Lane {lane}")
        return True

    def send_lane_status(self, lane_statuses: Dict[int, str]) -> bool:
        if self.verbose:
            print("\n[MOCK ESP32] Lane Status Update:")
            for lane, status in sorted(lane_statuses.items()):
                indicator = "RED - BLOCKED" if status == "blocked" else "GREEN - OPEN"
                print(f"  Lane {lane}: {indicator}")
            print()
        return True


class ESP32Output(HardwareOutput):
    """Real ESP32 hardware output via HTTP.

    Sends HTTP POST requests to ESP32 controller which handles:
    - OLED display updates (lane status arrows)
    - Traffic light control (LED signals)
    """

    def __init__(self, esp32_ip: str, esp32_port: int = 80, timeout: float = 2.0):
        self.esp32_ip = esp32_ip
        self.esp32_port = esp32_port
        self.timeout = timeout
        self.base_url = f"http://{esp32_ip}:{esp32_port}"

    def _send_request(self, endpoint: str, data: Dict[str, Any]) -> bool:
        """Send HTTP POST request to ESP32."""
        url = f"{self.base_url}/{endpoint}"
        try:
            json_data = json.dumps(data).encode('utf-8')
            req = urllib.request.Request(
                url,
                data=json_data,
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                return response.status == 200
        except urllib.error.URLError as e:
            print(f"[ESP32Output] Connection error: {e}")
            return False
        except Exception as e:
            print(f"[ESP32Output] Error sending to {url}: {e}")
            return False

    def send_status(self, status: Dict[str, Any]) -> bool:
        """Send accident status to ESP32 controller."""
        return self._send_request('status', status)

    def send_lane_status(self, lane_statuses: Dict[int, str]) -> bool:
        """Send lane status updates to ESP32 controller.

        ESP32 will update OLED display and traffic lights accordingly.
        """
        data = {
            'lanes': lane_statuses,
            'timestamp': datetime.now().isoformat()
        }
        return self._send_request('lanes', data)


def create_hardware_output(config: dict) -> HardwareOutput:
    """Factory function to create appropriate hardware output based on config.

    Args:
        config: Hardware configuration dictionary with keys:
            - output_mode: "mock" or "esp32"
            - esp32_controller_ip: str (for esp32)
            - esp32_controller_port: int (for esp32)

    Returns:
        HardwareOutput instance
    """
    output_mode = config.get('output_mode', 'mock')

    if output_mode == 'mock':
        return MockOutput(verbose=config.get('verbose', True))
    elif output_mode == 'esp32':
        return ESP32Output(
            esp32_ip=config.get('esp32_controller_ip', '192.168.1.101'),
            esp32_port=config.get('esp32_controller_port', 80),
            timeout=config.get('timeout', 2.0)
        )
    else:
        raise ValueError(f"Unknown output mode: {output_mode}")
