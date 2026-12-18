"""Build an ARM template for four Ubuntu VMs; no cloud calls or credentials."""

import argparse
import json
from pathlib import Path


# Tạo ARM template gồm mạng, peering và bốn VM của lab.
def template():
    network = "parameters('networks')[copyIndex()]"
    machine = "parameters('machines')[copyIndex()]"
    resources = [
        {
            "type": "Microsoft.Network/networkSecurityGroups",
            "apiVersion": "2024-05-01",
            "name": f"[{network}.nsgName]",
            "location": f"[{network}.location]",
            "tags": "[parameters('tags')]",
            "copy": {"name": "nsgs", "count": "[length(parameters('networks'))]"},
            "properties": {"securityRules": f"[{network}.securityRules]"},
        },
        {
            "type": "Microsoft.Network/virtualNetworks",
            "apiVersion": "2024-05-01",
            "name": f"[{network}.name]",
            "location": f"[{network}.location]",
            "tags": "[parameters('tags')]",
            "copy": {"name": "vnets", "count": "[length(parameters('networks'))]"},
            "dependsOn": [
                f"[resourceId('Microsoft.Network/networkSecurityGroups', {network}.nsgName)]"
            ],
            "properties": {
                "addressSpace": {"addressPrefixes": [f"[{network}.cidr]"]},
                "subnets": [
                    {
                        "name": "lab",
                        "properties": {
                            "addressPrefix": f"[{network}.cidr]",
                            "defaultOutboundAccess": False,
                            "networkSecurityGroup": {
                                "id": f"[resourceId('Microsoft.Network/networkSecurityGroups', {network}.nsgName)]"
                            },
                        },
                    }
                ],
            },
        },
        {
            "type": "Microsoft.Network/publicIPAddresses",
            "apiVersion": "2024-05-01",
            "name": f"[concat({machine}.name, '-egress-ip')]",
            "location": f"[{machine}.location]",
            "tags": "[parameters('tags')]",
            "sku": {"name": "Standard", "tier": "Regional"},
            "copy": {"name": "publicips", "count": "[length(parameters('machines'))]"},
            "properties": {
                "publicIPAllocationMethod": "Static",
                "publicIPAddressVersion": "IPv4",
            },
        },
        {
            "type": "Microsoft.Network/networkInterfaces",
            "apiVersion": "2024-05-01",
            "name": f"[concat({machine}.name, '-nic')]",
            "location": f"[{machine}.location]",
            "tags": "[parameters('tags')]",
            "copy": {"name": "nics", "count": "[length(parameters('machines'))]"},
            "dependsOn": [
                f"[resourceId('Microsoft.Network/virtualNetworks', {machine}.vnet)]",
                f"[resourceId('Microsoft.Network/publicIPAddresses', concat({machine}.name, '-egress-ip'))]",
            ],
            "properties": {
                "ipConfigurations": [
                    {
                        "name": "primary",
                        "properties": {
                            "primary": True,
                            "privateIPAllocationMethod": "Static",
                            "privateIPAddress": f"[{machine}.privateIP]",
                            "subnet": {
                                "id": f"[resourceId('Microsoft.Network/virtualNetworks/subnets', {machine}.vnet, 'lab')]"
                            },
                            "publicIPAddress": {
                                "id": f"[resourceId('Microsoft.Network/publicIPAddresses', concat({machine}.name, '-egress-ip'))]"
                            },
                        },
                    }
                ]
            },
        },
        {
            "type": "Microsoft.Compute/virtualMachines",
            "apiVersion": "2024-07-01",
            "name": f"[{machine}.name]",
            "location": f"[{machine}.location]",
            "tags": "[parameters('tags')]",
            "copy": {"name": "vms", "count": "[length(parameters('machines'))]"},
            "dependsOn": [
                f"[resourceId('Microsoft.Network/networkInterfaces', concat({machine}.name, '-nic'))]"
            ],
            "properties": {
                "hardwareProfile": {"vmSize": f"[{machine}.size]"},
                "storageProfile": {
                    "imageReference": f"[{machine}.image]",
                    "osDisk": {
                        "name": f"[concat({machine}.name, '-osdisk')]",
                        "createOption": "FromImage",
                        "diskSizeGB": 32,
                        "caching": "ReadWrite",
                        "deleteOption": "Delete",
                        "managedDisk": {"storageAccountType": "StandardSSD_LRS"},
                    },
                },
                "osProfile": {
                    "computerName": f"[{machine}.name]",
                    "adminUsername": "[parameters('adminUsername')]",
                    "linuxConfiguration": {
                        "disablePasswordAuthentication": True,
                        "provisionVMAgent": True,
                        "ssh": {
                            "publicKeys": [
                                {
                                    "path": "[concat('/home/', parameters('adminUsername'), '/.ssh/authorized_keys')]",
                                    "keyData": "[parameters('adminPublicKey')]",
                                }
                            ]
                        },
                    },
                },
                "networkProfile": {
                    "networkInterfaces": [
                        {
                            "id": f"[resourceId('Microsoft.Network/networkInterfaces', concat({machine}.name, '-nic'))]",
                            "properties": {"primary": True, "deleteOption": "Delete"},
                        }
                    ]
                },
                "diagnosticsProfile": {"bootDiagnostics": {"enabled": True}},
                "securityProfile": {
                    "securityType": "TrustedLaunch",
                    "uefiSettings": {"secureBootEnabled": True, "vTpmEnabled": True},
                },
            },
        },
    ]
    for source, target in ((0, 1), (1, 0)):
        resources.append(
            {
                "type": "Microsoft.Network/virtualNetworks/virtualNetworkPeerings",
                "apiVersion": "2024-05-01",
                "name": f"[concat(parameters('networks')[{source}].name, '/to-peer')]",
                "dependsOn": [
                    f"[resourceId('Microsoft.Network/virtualNetworks', parameters('networks')[{i}].name)]"
                    for i in (0, 1)
                ],
                "properties": {
                    "remoteVirtualNetwork": {
                        "id": f"[resourceId('Microsoft.Network/virtualNetworks', parameters('networks')[{target}].name)]"
                    },
                    "allowVirtualNetworkAccess": True,
                    "allowForwardedTraffic": False,
                    "allowGatewayTransit": False,
                    "useRemoteGateways": False,
                },
            }
        )
    return {
        "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
        "contentVersion": "1.0.0.0",
        "parameters": {
            "adminUsername": {"type": "string"},
            "adminPublicKey": {"type": "string"},
            "networks": {"type": "array", "minLength": 2, "maxLength": 2},
            "machines": {"type": "array", "minLength": 4, "maxLength": 4},
            "tags": {"type": "object"},
        },
        "resources": resources,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    Path(args.out).write_text(json.dumps(template(), indent=2) + "\n", encoding="utf-8")
