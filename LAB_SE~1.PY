"""
lab_setup.py — GNS3 / VirtualBox Lab Topology Builder
Author: Sridharachary Malloju

Programmatically provisions a Layer 1/2 network troubleshooting lab:
  - Creates GNS3 project via REST API
  - Deploys nodes (routers, switches, SONET/SDH endpoints)
  - Configures links and interfaces
  - Documents the topology for RCA training exercises

Usage:
    pip install requests
    python lab_setup.py --create     # Build the full lab topology
    python lab_setup.py --status     # Check all node states
    python lab_setup.py --destroy    # Tear down the lab
    python lab_setup.py --demo       # Demo mode (no GNS3 required)
"""

import json
import time
import argparse
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

# ──────────────────────────────────────────────────────────────────────────────
# GNS3 Server Configuration
# ──────────────────────────────────────────────────────────────────────────────

GNS3_HOST    = "http://localhost:3080"
GNS3_API     = f"{GNS3_HOST}/v2"
PROJECT_NAME = "L1-L2-Troubleshooting-Lab"


# ──────────────────────────────────────────────────────────────────────────────
# Lab Topology Definition
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class Node:
    name:        str
    node_type:   str           # "ethernet_switch" | "router" | "cloud" | "vpcs"
    template:    str           # GNS3 template name
    x:           int = 0
    y:           int = 0
    description: str = ""
    interfaces:  list = field(default_factory=list)
    node_id:     Optional[str] = None


@dataclass
class Link:
    node_a:  str
    port_a:  int
    node_b:  str
    port_b:  int
    label:   str = ""
    link_id: Optional[str] = None


# Simulated data center WAN/LAN topology with SONET & Ethernet segments
LAB_NODES = [
    Node("ATL-CORE-RTR",  "router",          "Cisco IOS",         x=100, y=100,
         description="Atlanta core router — simulates SONET OC-3 termination",
         interfaces=["GigabitEthernet0/0", "GigabitEthernet0/1", "Serial0/0"]),
    Node("CHR-CORE-RTR",  "router",          "Cisco IOS",         x=500, y=100,
         description="Charlotte core router — simulates SONET OC-3 far-end",
         interfaces=["GigabitEthernet0/0", "GigabitEthernet0/1", "Serial0/0"]),
    Node("ATL-ACCESS-SW", "ethernet_switch", "Cisco Catalyst",    x=100, y=300,
         description="Atlanta access switch — Layer 2 Ethernet aggregation",
         interfaces=["GigabitEthernet0/1", "GigabitEthernet0/2", "GigabitEthernet0/3"]),
    Node("CHR-ACCESS-SW", "ethernet_switch", "Cisco Catalyst",    x=500, y=300,
         description="Charlotte access switch",
         interfaces=["GigabitEthernet0/1", "GigabitEthernet0/2", "GigabitEthernet0/3"]),
    Node("ATL-HOST-1",    "vpcs",            "VPCS",              x=50,  y=450,
         description="Atlanta simulated host A",
         interfaces=["eth0"]),
    Node("ATL-HOST-2",    "vpcs",            "VPCS",              x=200, y=450,
         description="Atlanta simulated host B",
         interfaces=["eth0"]),
    Node("CHR-HOST-1",    "vpcs",            "VPCS",              x=450, y=450,
         description="Charlotte simulated host",
         interfaces=["eth0"]),
]

LAB_LINKS = [
    Link("ATL-CORE-RTR",  0, "CHR-CORE-RTR",  0, label="WAN: Simulated SONET OC-3 (155 Mbps)"),
    Link("ATL-CORE-RTR",  1, "ATL-ACCESS-SW", 0, label="Uplink: 1G Ethernet"),
    Link("CHR-CORE-RTR",  1, "CHR-ACCESS-SW", 0, label="Uplink: 1G Ethernet"),
    Link("ATL-ACCESS-SW", 1, "ATL-HOST-1",    0, label="Access: 100M"),
    Link("ATL-ACCESS-SW", 2, "ATL-HOST-2",    0, label="Access: 100M"),
    Link("CHR-ACCESS-SW", 1, "CHR-HOST-1",    0, label="Access: 100M"),
]


# ──────────────────────────────────────────────────────────────────────────────
# GNS3 API Client
# ──────────────────────────────────────────────────────────────────────────────

class GNS3Client:
    def __init__(self, api_url: str = GNS3_API):
        self.api_url    = api_url
        self.project_id = None

    def _get(self, path: str) -> dict:
        r = requests.get(f"{self.api_url}{path}")
        r.raise_for_status()
        return r.json()

    def _post(self, path: str, data: dict) -> dict:
        r = requests.post(f"{self.api_url}{path}", json=data)
        r.raise_for_status()
        return r.json()

    def _delete(self, path: str):
        requests.delete(f"{self.api_url}{path}")

    def get_or_create_project(self, name: str) -> str:
        """Get existing project by name or create a new one."""
        projects = self._get("/projects")
        for p in projects:
            if p["name"] == name:
                logger.info(f"Found existing project: {p['project_id']}")
                self.project_id = p["project_id"]
                return self.project_id
        proj = self._post("/projects", {"name": name})
        self.project_id = proj["project_id"]
        logger.info(f"Created project: {self.project_id}")
        return self.project_id

    def add_node(self, node: Node) -> str:
        """Add a node to the GNS3 project."""
        payload = {
            "name":      node.name,
            "node_type": node.node_type,
            "x":         node.x,
            "y":         node.y,
        }
        result = self._post(f"/projects/{self.project_id}/nodes", payload)
        node.node_id = result["node_id"]
        logger.info(f"Added node: {node.name} ({node.node_id})")
        return node.node_id

    def add_link(self, link: Link, nodes_by_name: dict) -> str:
        """Connect two nodes with a link."""
        node_a = nodes_by_name[link.node_a]
        node_b = nodes_by_name[link.node_b]
        payload = {
            "nodes": [
                {"node_id": node_a.node_id, "adapter_number": 0, "port_number": link.port_a},
                {"node_id": node_b.node_id, "adapter_number": 0, "port_number": link.port_b},
            ]
        }
        result = self._post(f"/projects/{self.project_id}/links", payload)
        link.link_id = result["link_id"]
        logger.info(f"Linked: {link.node_a} [{link.port_a}] ↔ {link.node_b} [{link.port_b}]")
        return link.link_id

    def start_all_nodes(self):
        """Power on all nodes in the project."""
        self._post(f"/projects/{self.project_id}/nodes/start", {})
        logger.info("All nodes started.")

    def get_node_status(self) -> list:
        return self._get(f"/projects/{self.project_id}/nodes")

    def destroy_project(self):
        if self.project_id:
            self._delete(f"/projects/{self.project_id}")
            logger.info(f"Project {self.project_id} deleted.")


# ──────────────────────────────────────────────────────────────────────────────
# Lab Builder
# ──────────────────────────────────────────────────────────────────────────────

def build_lab(client: GNS3Client):
    """Build the full lab topology in GNS3."""
    logger.info("=== Building L1/L2 Troubleshooting Lab ===")
    client.get_or_create_project(PROJECT_NAME)

    nodes_by_name = {n.name: n for n in LAB_NODES}

    # Add nodes
    for node in LAB_NODES:
        client.add_node(node)
        time.sleep(0.3)

    # Add links
    for link in LAB_LINKS:
        client.add_link(link, nodes_by_name)
        time.sleep(0.2)

    # Start everything
    client.start_all_nodes()
    logger.info("=== Lab Ready ===")
    print_topology()


def print_topology():
    """Print a human-readable topology summary."""
    print(f"\n{'═' * 65}")
    print(f"  {PROJECT_NAME}")
    print(f"{'═' * 65}")
    print(f"\n  NODES ({len(LAB_NODES)}):")
    for n in LAB_NODES:
        print(f"    {n.name:<20} {n.node_type:<18} {n.description}")
    print(f"\n  LINKS ({len(LAB_LINKS)}):")
    for l in LAB_LINKS:
        print(f"    {l.node_a}[{l.port_a}] ↔ {l.node_b}[{l.port_b}]   {l.label}")
    print(f"\n{'═' * 65}\n")


# ──────────────────────────────────────────────────────────────────────────────
# Demo Mode
# ──────────────────────────────────────────────────────────────────────────────

def demo():
    print("\n[DEMO MODE] GNS3 not required — showing lab topology:\n")
    print_topology()
    print("In production, this script connects to the GNS3 REST API to:")
    print("  1. Create the project and add all nodes")
    print("  2. Wire all links between nodes")
    print("  3. Start all nodes and verify connectivity")
    print("  4. Ready for fault injection tests (see fault_injection.py)\n")


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="GNS3 L1/L2 Lab Topology Builder")
    parser.add_argument("--create",  action="store_true", help="Create and start the lab")
    parser.add_argument("--status",  action="store_true", help="Show node status")
    parser.add_argument("--destroy", action="store_true", help="Delete the lab project")
    parser.add_argument("--demo",    action="store_true", help="Demo mode (no GNS3 needed)")
    args = parser.parse_args()

    if args.demo or not any([args.create, args.status, args.destroy]):
        demo()
        return

    if not REQUESTS_AVAILABLE:
        print("[ERROR] Install requests: pip install requests")
        return

    client = GNS3Client()
    if args.create:
        build_lab(client)
    elif args.status:
        nodes = client.get_node_status()
        for n in nodes:
            print(f"  {n['name']:<20} {n['status']}")
    elif args.destroy:
        client.get_or_create_project(PROJECT_NAME)
        client.destroy_project()


if __name__ == "__main__":
    main()
