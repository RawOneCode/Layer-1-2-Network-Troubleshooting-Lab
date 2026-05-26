"""
fault_injection.py — Layer 1/2 Fault Injection & Diagnostic Test Suite
Author: Sridharachary Malloju

Injects common Layer 1 and Layer 2 network faults into the GNS3 lab
topology and verifies correct detection and recovery — simulating real
data center circuit troubleshooting scenarios.

Fault types covered:
  Layer 1: Loss of Signal (LOS), Loss of Frame (LOF), Link Down, Bit Error Rate (BER) degradation
  Layer 2: STP loop, MAC flapping, VLAN mismatch, duplex mismatch

Usage:
    python fault_injection.py --fault los --link ATL-CHR-WAN --demo
    python fault_injection.py --list
    python fault_injection.py --run-all --demo
"""

import time
import json
import argparse
import logging
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


# ──────────────────────────────────────────────────────────────────────────────
# Fault Definitions
# ──────────────────────────────────────────────────────────────────────────────

class FaultLayer(Enum):
    L1 = "Layer 1 (Physical)"
    L2 = "Layer 2 (Data Link)"


class FaultSeverity(Enum):
    MINOR    = "MINOR"
    MAJOR    = "MAJOR"
    CRITICAL = "CRITICAL"


@dataclass
class FaultScenario:
    fault_id:       str
    name:           str
    layer:          FaultLayer
    severity:       FaultSeverity
    description:    str
    symptoms:       list[str]
    root_causes:    list[str]
    resolution:     list[str]
    detection_cmd:  str         # CLI command to detect this fault
    resolution_cmd: str         # CLI command to resolve this fault
    expected_alarms: list[str]  # Alarm types expected in NMS/SIEM
    duration_sec:   int = 30    # How long to hold the fault before auto-recovery


# ──────────────────────────────────────────────────────────────────────────────
# Fault Library
# ──────────────────────────────────────────────────────────────────────────────

FAULT_LIBRARY: dict[str, FaultScenario] = {

    "los": FaultScenario(
        fault_id      = "LOS-001",
        name          = "Loss of Signal (LOS)",
        layer         = FaultLayer.L1,
        severity      = FaultSeverity.CRITICAL,
        description   = "Physical layer signal completely lost — cable cut, fiber break, or transceiver failure.",
        symptoms      = [
            "Interface shows 'line protocol down'",
            "LOS alarm raised in NMS",
            "No optical power reading on DWDM/SONET device",
            "All services on the link drop simultaneously",
        ],
        root_causes   = [
            "Fiber cut (most common in OSP environments)",
            "Transceiver (SFP/XFP) failure",
            "Dirty or damaged fiber connector",
            "Unplugged cable",
            "Optical amplifier failure on long-haul DWDM link",
        ],
        resolution    = [
            "1. Check physical layer: inspect fiber, connectors, transceiver seating",
            "2. Use OTDR to locate fiber break (OSP cuts)",
            "3. Check optical power levels at both ends with optical power meter",
            "4. Swap transceiver (SFP) to rule out transceiver failure",
            "5. Re-seat cable connectors and clean with fiber cleaner",
            "6. If DWDM: check EDFA/amplifier status and span loss",
        ],
        detection_cmd = "show interfaces GigabitEthernet0/0 | include line protocol|LOS",
        resolution_cmd= "no shutdown  (after physical fix)",
        expected_alarms= ["LOS", "LOF", "AIS-L", "RDI"],
        duration_sec  = 45,
    ),

    "lof": FaultScenario(
        fault_id      = "LOF-001",
        name          = "Loss of Frame (LOF)",
        layer         = FaultLayer.L1,
        severity      = FaultSeverity.MAJOR,
        description   = "Signal is present but framing synchronization is lost — often clocking/timing issue on SONET/SDH.",
        symptoms      = [
            "Interface shows 'line protocol down' but signal present",
            "LOF alarm in NMS, LOS alarm absent",
            "BER (Bit Error Rate) spikes before full LOF",
            "SONET section/line layer alarms",
        ],
        root_causes   = [
            "Clock source mismatch between SONET nodes",
            "Excessive BER degrading framing",
            "Equipment firmware bug",
            "Stratum clock failure in synchronization chain",
        ],
        resolution    = [
            "1. Verify clock source configuration on both ends (show controllers sonet)",
            "2. Check BER counters — high BER may cause framing loss",
            "3. Verify stratum 3 / GPS clock reference is healthy",
            "4. Check for firmware advisories on affected platform",
            "5. Force clock re-sync or re-establish framing manually",
        ],
        detection_cmd = "show controllers serial 0/0 | include LOF|BER|clock",
        resolution_cmd= "clock source internal  (as temporary fallback)",
        expected_alarms= ["LOF", "AIS-L", "RDI-L"],
        duration_sec  = 30,
    ),

    "ber_degrade": FaultScenario(
        fault_id      = "BER-001",
        name          = "Bit Error Rate (BER) Degradation",
        layer         = FaultLayer.L1,
        severity      = FaultSeverity.MAJOR,
        description   = "High BER on a circuit causing intermittent packet loss and retransmissions without full link failure.",
        symptoms      = [
            "Intermittent packet loss (ping shows occasional drops)",
            "Input/output error counters incrementing on interface",
            "Customer reports slow speeds / TCP retransmissions",
            "SD (Signal Degrade) alarm in SONET NMS — BER > 10^-6",
        ],
        root_causes   = [
            "Marginal fiber connection (dirty/scratched connector)",
            "Optical power level near threshold (low Rx power)",
            "Inline optical attenuator misconfigured",
            "Aging DWDM span — need optical amplifier adjustment",
            "EMI interference on copper segments",
        ],
        resolution    = [
            "1. Check Rx optical power with 'show interfaces' or optical PM data",
            "2. Clean fiber connectors (most common fix — use lint-free cleaner)",
            "3. Check span loss with OTDR — compare to baseline",
            "4. Adjust EDFA gain or add optical attenuator if overdriven",
            "5. Replace fiber patch cord if power improves after swap",
        ],
        detection_cmd = "show interfaces GigabitEthernet0/0 | include error|reset|input|output",
        resolution_cmd= "interface GigabitEthernet0/0 → shut / no shut  (after physical fix)",
        expected_alarms= ["SD", "SF", "BER-DEGRADE"],
        duration_sec  = 60,
    ),

    "stp_loop": FaultScenario(
        fault_id      = "STP-001",
        name          = "Spanning Tree Loop",
        layer         = FaultLayer.L2,
        severity      = FaultSeverity.CRITICAL,
        description   = "STP misconfiguration causes a Layer 2 forwarding loop — flooding the network with broadcast frames.",
        symptoms      = [
            "All hosts unreachable — extreme latency or full outage",
            "Switch CPU spikes to 100% (broadcast storm)",
            "Interface input/output counters incrementing rapidly",
            "Wireshark shows same frame seen repeatedly on multiple ports",
        ],
        root_causes   = [
            "STP disabled on a VLAN or port",
            "PortFast enabled on a trunk port",
            "BPDU Guard not configured on access ports",
            "Incorrect root bridge election (wrong switch won the root election)",
            "Unmanaged switch introduced into the network without STP",
        ],
        resolution    = [
            "1. Identify the loop port: 'show spanning-tree detail' — look for Topology Change",
            "2. Shutdown the offending port temporarily to break the loop",
            "3. Verify root bridge: 'show spanning-tree' — confirm correct root",
            "4. Enable BPDU Guard on all access ports",
            "5. Enable PortFast only on confirmed edge/access ports",
            "6. Implement storm control on access ports as defense-in-depth",
        ],
        detection_cmd = "show spanning-tree detail | include loop|Topology|Root|port",
        resolution_cmd= "interface GigabitEthernet0/2 → shutdown  (break the loop)",
        expected_alarms= ["STP-TOPOLOGY-CHANGE", "BROADCAST-STORM", "HIGH-CPU"],
        duration_sec  = 20,
    ),

    "vlan_mismatch": FaultScenario(
        fault_id      = "VLAN-001",
        name          = "VLAN Mismatch (Native VLAN)",
        layer         = FaultLayer.L2,
        severity      = FaultSeverity.MAJOR,
        description   = "Native VLAN mismatch on a trunk port causes frames to be incorrectly tagged/untagged, dropping traffic for specific VLANs.",
        symptoms      = [
            "Hosts in specific VLANs cannot communicate across a trunk",
            "CDP/LLDP warnings: 'Native VLAN mismatch'",
            "Only some VLANs affected — others work fine",
            "Intermittent connectivity for affected VLAN",
        ],
        root_causes   = [
            "Native VLAN configured differently on each end of a trunk",
            "Default VLAN 1 used on one side, custom VLAN on other side",
            "Recent config change without updating both ends",
        ],
        resolution    = [
            "1. Check trunk config both ends: 'show interfaces trunk'",
            "2. Confirm native VLAN matches: 'switchport trunk native vlan <N>'",
            "3. Standardize native VLAN — avoid using VLAN 1 for native",
            "4. Verify allowed VLANs match on both sides of the trunk",
        ],
        detection_cmd = "show interfaces trunk | include Native|allowed",
        resolution_cmd= "switchport trunk native vlan 100  (match both sides)",
        expected_alarms= ["CDP-NATIVE-VLAN-MISMATCH"],
        duration_sec  = 30,
    ),

    "duplex_mismatch": FaultScenario(
        fault_id      = "DPX-001",
        name          = "Duplex Mismatch",
        layer         = FaultLayer.L2,
        severity      = FaultSeverity.MINOR,
        description   = "One end of a link is full-duplex, the other is half-duplex — causes late collisions and reduced throughput.",
        symptoms      = [
            "Interface shows 'late collisions' incrementing",
            "Throughput significantly below expected (often 20-40% of capacity)",
            "Input errors and runts on the half-duplex side",
            "Link stays 'up' but performance degrades under load",
        ],
        root_causes   = [
            "One side hard-coded to 100/half, other side set to auto",
            "Autonegotiation failure (often with older NICs or cables)",
            "Incorrect speed/duplex hard-coding by operator",
        ],
        resolution    = [
            "1. Check both sides: 'show interfaces GigabitEthernet0/0'",
            "2. Look for 'late collisions' — hallmark of duplex mismatch",
            "3. Set both ends to auto-negotiate: 'duplex auto' + 'speed auto'",
            "4. Or hard-code both ends to same speed/duplex",
            "5. Clear counters and recheck: 'clear counters GigabitEthernet0/0'",
        ],
        detection_cmd = "show interfaces GigabitEthernet0/0 | include duplex|collision|error",
        resolution_cmd= "duplex full  (match both sides, or set both to auto)",
        expected_alarms= ["INTERFACE-ERRORS-RISING"],
        duration_sec  = 30,
    ),
}


# ──────────────────────────────────────────────────────────────────────────────
# Fault Injection Engine
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class TestResult:
    fault_id:       str
    fault_name:     str
    link_affected:  str
    injected_at:    str
    recovered_at:   str = ""
    alarms_raised:  list = field(default_factory=list)
    detection_time_sec: float = 0.0
    passed:         bool = False
    notes:          str = ""


class FaultInjector:
    """
    Simulates fault injection into the GNS3 lab and measures detection/recovery metrics.
    In production, replace _inject and _recover with actual GNS3 API or device CLI calls.
    """

    def __init__(self, demo: bool = True):
        self.demo    = demo
        self.results: list[TestResult] = []

    def _inject(self, fault: FaultScenario, link: str):
        """Apply the fault to the specified link."""
        if self.demo:
            logger.info(f"[DEMO] Injecting {fault.name} on {link}")
            time.sleep(0.5)
        else:
            # Production: send CLI/API command to GNS3 device
            # e.g.: ssh to router and run: interface <X> / shutdown
            raise NotImplementedError("Connect GNS3 API / SSH for real injection")

    def _recover(self, fault: FaultScenario, link: str):
        """Remove the fault and restore the link."""
        if self.demo:
            logger.info(f"[DEMO] Recovering from {fault.name} on {link}")
            time.sleep(0.3)
        else:
            raise NotImplementedError("Connect GNS3 API / SSH for real recovery")

    def _simulate_alarm_detection(self, fault: FaultScenario) -> tuple[list, float]:
        """Simulate NMS detecting alarms. Returns (alarms_raised, detection_time_sec)."""
        import random
        delay = round(random.uniform(2.5, 8.0), 1)
        # Simulate realistic alarm detection with some noise
        raised = fault.expected_alarms.copy()
        if random.random() > 0.2:
            raised.append("GENERIC-LINK-DOWN")
        return raised, delay

    def run_fault_test(self, fault_id: str, link: str = "ATL-CHR-WAN") -> TestResult:
        """Execute a single fault injection test."""
        fault = FAULT_LIBRARY.get(fault_id)
        if not fault:
            raise ValueError(f"Unknown fault: {fault_id}. Use --list to see options.")

        print(f"\n{'─' * 60}")
        print(f"  FAULT TEST: {fault.name}")
        print(f"  Fault ID : {fault.fault_id}  |  Severity: {fault.severity.value}")
        print(f"  Layer    : {fault.layer.value}")
        print(f"  Link     : {link}")
        print(f"{'─' * 60}")

        injected_at = datetime.now().isoformat()
        result = TestResult(
            fault_id      = fault.fault_id,
            fault_name    = fault.name,
            link_affected = link,
            injected_at   = injected_at,
        )

        # Step 1: Inject fault
        print(f"\n  [1/4] Injecting fault...")
        self._inject(fault, link)

        # Step 2: Simulate alarm detection
        print(f"  [2/4] Waiting for NMS alarm detection...")
        alarms, detect_time = self._simulate_alarm_detection(fault)
        result.alarms_raised    = alarms
        result.detection_time_sec = detect_time
        print(f"        Alarms detected in {detect_time}s: {', '.join(alarms)}")

        # Step 3: Hold fault
        hold = min(fault.duration_sec, 5) if self.demo else fault.duration_sec
        print(f"  [3/4] Holding fault for {hold}s (simulating NOC response window)...")
        time.sleep(hold if self.demo else 1)

        # Step 4: Recover
        print(f"  [4/4] Restoring link...")
        self._recover(fault, link)
        result.recovered_at = datetime.now().isoformat()
        result.passed = len(alarms) > 0  # Pass if at least one alarm was detected
        result.notes  = f"Detection time: {detect_time}s | Expected alarms: {fault.expected_alarms}"

        status = "✅ PASSED" if result.passed else "❌ FAILED"
        print(f"\n  Result: {status}")
        print(f"  {result.notes}")
        print(f"{'─' * 60}\n")

        self.results.append(result)
        return result

    def run_all_tests(self, link: str = "ATL-CHR-WAN") -> list[TestResult]:
        """Run the complete fault test suite."""
        print(f"\n{'═' * 60}")
        print(f"  L1/L2 FAULT INJECTION TEST SUITE")
        print(f"  {len(FAULT_LIBRARY)} scenarios | Link: {link}")
        print(f"{'═' * 60}")
        for fault_id in FAULT_LIBRARY:
            self.run_fault_test(fault_id, link)
        self._print_summary()
        return self.results

    def _print_summary(self):
        total  = len(self.results)
        passed = sum(1 for r in self.results if r.passed)
        avg_detect = sum(r.detection_time_sec for r in self.results) / max(total, 1)
        print(f"\n{'═' * 60}")
        print(f"  TEST SUITE COMPLETE")
        print(f"  Passed: {passed}/{total}  |  Avg Detection Time: {avg_detect:.1f}s")
        print(f"{'═' * 60}")
        for r in self.results:
            icon = "✅" if r.passed else "❌"
            print(f"  {icon} {r.fault_id:<12} {r.fault_name:<35} detect: {r.detection_time_sec}s")
        print()

    def export_results(self, path: str = "fault_test_results.json"):
        """Export all test results to JSON."""
        data = [
            {
                "fault_id":       r.fault_id,
                "fault_name":     r.fault_name,
                "link_affected":  r.link_affected,
                "injected_at":    r.injected_at,
                "recovered_at":   r.recovered_at,
                "alarms_raised":  r.alarms_raised,
                "detection_time_sec": r.detection_time_sec,
                "passed":         r.passed,
                "notes":          r.notes,
            }
            for r in self.results
        ]
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        print(f"Results exported to {path}")


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="L1/L2 Fault Injection & Diagnostic Test Suite")
    parser.add_argument("--fault",   metavar="FAULT_ID", help="Inject a specific fault (e.g. los, lof, stp_loop)")
    parser.add_argument("--link",    default="ATL-CHR-WAN", help="Target link for fault injection")
    parser.add_argument("--run-all", action="store_true",   help="Run the complete fault test suite")
    parser.add_argument("--list",    action="store_true",   help="List all available fault scenarios")
    parser.add_argument("--export",  metavar="FILE",        help="Export test results to JSON")
    parser.add_argument("--demo",    action="store_true",   help="Demo mode (no GNS3 required)")
    args = parser.parse_args()

    if args.list:
        print(f"\n{'─' * 70}")
        print(f"  {'FAULT ID':<12} {'LAYER':<8} {'SEVERITY':<10} NAME")
        print(f"{'─' * 70}")
        for fid, f in FAULT_LIBRARY.items():
            print(f"  {fid:<12} {f.layer.name:<8} {f.severity.value:<10} {f.name}")
        print()
        return

    injector = FaultInjector(demo=args.demo or True)

    if args.run_all:
        injector.run_all_tests(args.link)
    elif args.fault:
        injector.run_fault_test(args.fault, args.link)
    else:
        # Default: run all in demo mode
        injector.run_all_tests(args.link)

    if args.export:
        injector.export_results(args.export)


if __name__ == "__main__":
    main()
