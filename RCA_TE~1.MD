# Root Cause Analysis (RCA) Report

---

**RCA Reference:** `RCA-[YYYY-MM-DD]-[NNN]`  
**Incident Ticket:** `INC-XXXXXX`  
**Report Author:** Sridharachary Malloju  
**Report Date:** [Date]  
**Review Status:** Draft / Under Review / Approved  

---

## 1. Executive Summary

> *(2–3 sentences. What happened, what was the impact, and what was the root cause? Write for a non-technical audience.)*

**Example:**  
*On May 25, 2026 at 14:32 UTC, an optical fiber break on the Atlanta–Charlotte WAN circuit caused a 47-minute outage affecting all Layer 2 and Layer 3 services between both sites. The root cause was a severed fiber cable in conduit segment ATL-CHR-OSP-07, caused by third-party construction activity. The circuit was fully restored after emergency fiber splicing was completed by the OSP field team.*

---

## 2. Incident Timeline

| Time (UTC) | Event | Source |
|---|---|---|
| `HH:MM` | First alarm: LOS raised on ATL-CORE-RTR GigabitEthernet0/0 | NMS / Splunk |
| `HH:MM` | NOC receives automated alert via PagerDuty | Monitoring |
| `HH:MM` | Incident ticket created, severity set to P1 | ServiceNow |
| `HH:MM` | On-call engineer engaged, initial triage begins | Engineer |
| `HH:MM` | Fault isolated to OSP fiber segment ATL-CHR-OSP-07 | OTDR trace |
| `HH:MM` | Field technician dispatched to fiber cut location | Field Ops |
| `HH:MM` | Emergency splice completed, signal restored | Field Ops |
| `HH:MM` | Services confirmed restored, all alarms cleared | NOC |
| `HH:MM` | Incident closed, RCA initiated | NOC Lead |

---

## 3. Impact Assessment

| Metric | Value |
|---|---|
| **Outage Duration** | HH:MM (from first alarm to full restoration) |
| **Services Affected** | CKT-1001 (L2VPN), CKT-1002 (IP-VPN) |
| **Sites Affected** | Atlanta ↔ Charlotte |
| **Customers Affected** | [N] enterprise customers |
| **SLA Breach** | Yes / No — [details] |
| **Estimated Business Impact** | [Description or $] |

---

## 4. Technical Details

### 4.1 Fault Observed

- **Alarm Type:** Loss of Signal (LOS) / Loss of Frame (LOF) / BER Degradation / [Other]
- **Affected Interface:** `ATL-CORE-RTR GigabitEthernet0/0`
- **Optical Rx Power at failure:** `-XX.X dBm` (threshold: `-XX.X dBm`)
- **Normal Rx Power (baseline):** `-XX.X dBm`

### 4.2 Diagnostic Commands Run

```
ATL-CORE-RTR# show interfaces GigabitEthernet0/0
  GigabitEthernet0/0 is down, line protocol is down
  Input errors: 0, CRC: 0, Frame: 0, Overrun: 0, Ignored: 0
  Output errors: 0, Collisions: 0, Interface resets: 12

ATL-CORE-RTR# show controllers GigabitEthernet0/0 | include LOS|LOF|BER
  LOS: YES  LOF: YES  BER: N/A (signal absent)

# OTDR trace result:
# Break detected at 14.7km from ATL splice point — matches conduit ATL-CHR-OSP-07
```

### 4.3 Layer 1 / Layer 2 Fault Classification

| Layer | Fault Type | Indicator |
|---|---|---|
| Layer 1 | Loss of Signal (LOS) | Interface line protocol down, no Rx optical power |
| Layer 1 | Loss of Frame (LOF) | Framing sync lost (confirmed by controller output) |
| Layer 2 | N/A (not reached) | N/A — fault resolved at Layer 1 |

---

## 5. Root Cause

**Root Cause:** *(One clear, unambiguous sentence.)*

> Third-party construction crew severed the OSP fiber conduit at mile marker 14.7 on the Atlanta–Charlotte route (conduit ID: ATL-CHR-OSP-07) at approximately 14:25 UTC without a dig permit or advance notification to the fiber owner.

### 5.1 Contributing Factors

- No "Call Before You Dig" ticket filed by the construction contractor
- Fiber route marking stakes were not visible (weather-related)
- No redundant path / protection switching configured on CKT-1001

### 5.2 Why This Was Not Caught Earlier

- Dark fiber route had no physical protection (OPGW, conduit armor) in that segment
- MSA agreement with fiber provider did not include advance notice for third-party work in right-of-way

---

## 6. Resolution

**Immediate Actions Taken:**

1. OSP field team dispatched to fault location identified via OTDR
2. Fiber break spliced using fusion splicing equipment
3. Splice tested — insertion loss: `0.15 dB` (within acceptable range)
4. Signal restored on ATL-CORE-RTR; all alarms cleared
5. All affected circuits confirmed restored via end-to-end ping and service verification

---

## 7. Corrective & Preventive Actions (CAPA)

| Action | Owner | Priority | Due Date | Status |
|---|---|---|---|---|
| Configure 1+1 APS (Automatic Protection Switching) on CKT-1001 | Network Eng | P1 | [Date] | Open |
| Review all circuits without protection switching — add to risk register | Capacity Mgmt | P1 | [Date] | Open |
| File for conduit armoring on high-risk OSP segments | Field Ops | P2 | [Date] | Open |
| Add LOS/LOF threshold alert to PagerDuty (P1 priority) | NOC | P1 | [Date] | Completed |
| Engage fiber provider SLA review — response time exceeded | Vendor Mgmt | P2 | [Date] | Open |
| Implement synthetic monitoring (TWAMP) for proactive BER trending | Monitoring | P2 | [Date] | Open |

---

## 8. Lessons Learned

1. **Protection switching is non-negotiable for P1 circuits.** Any circuit without 1+1 or 1:1 APS in a financial services environment should be treated as a risk item.
2. **OTDR trace baselines should be current.** The OTDR identified the break location accurately because a recent baseline trace was on file.
3. **Fiber route marking must be maintained seasonally** — especially in winter/spring when physical markers can be displaced.

---

## 9. Appendix

- [ ] OTDR trace screenshots attached
- [ ] NMS alarm logs attached (Splunk export)
- [ ] Optical power readings (pre/post restoration)
- [ ] Field technician splice report attached
- [ ] Customer notification log attached

---

*This document is confidential and for internal use only.*  
*RCA reviewed and approved by: _____________________ Date: _____________*
