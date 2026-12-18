"""Extensible Medical Device Adapter & Simulated Telemetry Generator.

Explicitly separates simulated wearable/device payloads (`is_simulated=True`) from
validated external hardware streams (`is_simulated=False`, `source_type="external_device"`).
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any


class DeviceTelemetryAdapter(ABC):
    """Contract for normalizing raw external medical-device packets into MediGraph telemetry."""

    @abstractmethod
    def normalize_packet(self, raw_packet: dict[str, Any]) -> dict[str, Any]:
        """Convert vendor-specific telemetry dict to standardized MediGraph vital schema."""


class StandardMedicalDeviceAdapter(DeviceTelemetryAdapter):
    """Normalized FHIR/ISO-11073-style JSON adapter for external clinical device gateways."""

    def normalize_packet(self, raw_packet: dict[str, Any]) -> dict[str, Any]:
        return {
            "source_type": "external_device",
            "is_simulated": False,
            "device_id": str(raw_packet.get("device_id", "EXT-GW-01"))[:80],
            "device_model": str(raw_packet.get("device_model", "Validated Clinical Monitor"))[:120],
            "heart_rate": raw_packet.get("hr") or raw_packet.get("heart_rate"),
            "systolic_bp": raw_packet.get("sbp") or raw_packet.get("systolic_bp"),
            "diastolic_bp": raw_packet.get("dbp") or raw_packet.get("diastolic_bp"),
            "oxygen_saturation": raw_packet.get("spo2") or raw_packet.get("oxygen_saturation"),
            "body_temperature": raw_packet.get("temp_c") or raw_packet.get("body_temperature"),
            "blood_glucose": raw_packet.get("glucose_mgdl") or raw_packet.get("blood_glucose"),
            "measured_at": raw_packet.get("measured_at") or datetime.now(timezone.utc),
        }


class SimulatedVitalDeviceAdapter(DeviceTelemetryAdapter):
    """Development/demo simulator generating clearly labeled simulated vital packets."""

    def __init__(self, *, trigger_abnormal: bool = False) -> None:
        self.trigger_abnormal = trigger_abnormal

    def normalize_packet(self, raw_packet: dict[str, Any]) -> dict[str, Any]:
        base_hr = float(raw_packet.get("heart_rate") or 76.0)
        base_sbp = float(raw_packet.get("systolic_bp") or 124.0)
        base_dbp = float(raw_packet.get("diastolic_bp") or 78.0)
        base_spo2 = float(raw_packet.get("oxygen_saturation") or 98.0)
        base_temp = float(raw_packet.get("body_temperature") or 36.8)
        base_glu = float(raw_packet.get("blood_glucose") or 106.0)

        if self.trigger_abnormal:
            hr = round(max(122.0, base_hr + random.uniform(35, 50)), 1)
            sbp = round(max(172.0, base_sbp + random.uniform(25, 45)), 1)
            spo2 = round(min(89.0, base_spo2 - random.uniform(6, 10)), 1)
            glu = round(max(245.0, base_glu + random.uniform(90, 140)), 1)
        else:
            hr = round(base_hr + random.uniform(-4, 5), 1)
            sbp = round(base_sbp + random.uniform(-5, 6), 1)
            spo2 = round(min(100.0, max(94.0, base_spo2 + random.uniform(-1, 1))), 1)
            glu = round(base_glu + random.uniform(-8, 8), 1)

        return {
            "source_type": "simulated_device",
            "is_simulated": True,
            "device_id": str(raw_packet.get("device_id") or "SIM-WEARABLE-01"),
            "device_model": "MediGraph Simulated Telemetry Generator (Non-Clinical)",
            "heart_rate": hr,
            "systolic_bp": sbp,
            "diastolic_bp": round(min(sbp - 20.0, base_dbp + random.uniform(-3, 4)), 1),
            "oxygen_saturation": spo2,
            "body_temperature": round(base_temp + random.uniform(-0.2, 0.2), 1),
            "blood_glucose": glu,
            "measured_at": datetime.now(timezone.utc),
        }
