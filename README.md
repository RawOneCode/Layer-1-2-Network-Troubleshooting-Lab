# Layer 1/2 Network Troubleshooting Lab

> **Author:** Sridharachary Malloju  
> **Stack:** Python · GNS3 REST API · VirtualBox · Cisco IOS (simulated)  
> **Context:** Hands-on network troubleshooting lab simulating real data center circuit faults — including SONET/Ethernet Layer 1 signal failures and Layer 2 protocol issues — with systematic fault injection testing and professional RCA documentation.

---

## Overview

A network troubleshooting lab built in GNS3 + VirtualBox that simulates common Layer 1 and Layer 2 network faults found in data center and WAN environments. Includes automated fault injection tests with alarm detection measurement and a professional Root Cause Analysis (RCA) template matching industry standards.

### Why This Matters
Real network engineers troubleshoot these exact faults in production:
- A fiber cut on a SONET span raises LOS/LOF alarms — you need to know how to read them and respond
- A duplex mismatch on a server uplink causes mysterious throughput issues
- An STP loop can bring down an entire site in seconds

This lab lets you practice all of these scenarios safely and document them exactly as you would in a real NOC.

---

## Fault Scenarios Covered

| Fault ID | Layer | Severity | Scenario |
|---|---|---|---|
| `LOS-001` | L1 | CRITICAL | Loss of Signal — fiber cut or transceiver failure |
| `LOF-001` | L1 | MAJOR | Loss of Frame — SONET clock mismatch |
| `BER-001` | L1 | MAJOR | Bit Error Rate degradation — dirty fiber / low optical power |
| `STP-001` | L2 | CRITICAL | Spanning Tree loop — broadcast storm |
| `VLAN-001` | L2 | MAJOR | Native VLAN mismatch on trunk port |
| `DPX-001` | L2 | MINOR | Duplex mismatch — late collisions |

---

## Project Structure

```
network-troubleshooting-lab/
├── lab_setup.py          # GNS3 topology builder — creates nodes, links, and starts the lab
├── fault_injection.py    # Fault injection engine — inject, detect, recover, measure
├── rca_template.md       # Professional RCA report template (industry-standard format)
├── requirements.txt
└── README.md
```

---

## Quick Start

### 1. View Lab Topology (no GNS3 needed)

```bash
python lab_setup.py --demo
```

### 2. Run Fault Injection Test Suite (demo mode)

```bash
python fault_injection.py --run-all --demo
```

**Sample output:**
```
══════════════════════════════════════════════════════════
  L1/L2 FAULT INJECTION TEST SUITE
  6 scenarios | Link: ATL-CHR-WAN
══════════════════════════════════════════════════════════

──────────────────────────────────────────────────────────
  FAULT TEST: Loss of Signal (LOS)
  Fault ID : LOS-001  |  Severity: CRITICAL
  Layer    : Layer 1 (Physical)
  Link     : ATL-CHR-WAN
──────────────────────────────────────────────────────────
  [1/4] Injecting fault...
  [2/4] Waiting for NMS alarm detection...
        Alarms detected in 4.3s: LOS, LOF, AIS-L, RDI, GENERIC-LINK-DOWN
  [3/4] Holding fault for 5s...
  [4/4] Restoring link...
  Result: ✅ PASSED
```

### 3. Run a Specific Fault

```bash
python fault_injection.py --fault stp_loop --demo
python fault_injection.py --fault ber_degrade --demo
python fault_injection.py --list    # See all fault IDs
```

### 4. Build the Real Lab (GNS3 required)

```bash
pip install requests

# Start GNS3 GUI, then:
python lab_setup.py --create
python lab_setup.py --status
```

---

## Lab Topology

```
  ATL-HOST-1 ──┐
               ATL-ACCESS-SW ── ATL-CORE-RTR ══[SONET OC-3]══ CHR-CORE-RTR ── CHR-ACCESS-SW ── CHR-HOST-1
  ATL-HOST-2 ──┘
```

- **WAN link:** Simulated SONET OC-3 (155 Mbps) between Atlanta and Charlotte routers
- **LAN segments:** 1G Ethernet uplinks + 100M access ports
- **Platforms:** Cisco IOS routers, Cisco Catalyst switches, VPCS hosts

---

## RCA Template

`rca_template.md` provides a professional Root Cause Analysis report structure including:
- Executive summary (for non-technical leadership)
- Minute-by-minute incident timeline
- Technical diagnostic output
- Layer 1/2 fault classification table
- Corrective & preventive actions (CAPA) with ownership
- Lessons learned section

---

## Skills Demonstrated
- Layer 1 signal troubleshooting (LOS, LOF, BER, optical power analysis)
- Layer 2 protocol troubleshooting (STP, VLAN, duplex)
- GNS3 lab topology design and automation via REST API
- Fault injection methodology and alarm detection measurement
- Professional RCA documentation (NOC/data center industry standard)
- SONET/SDH concepts (OC-3, OC-48, APS, alarm hierarchy)
