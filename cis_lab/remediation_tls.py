"""Build verified stores from supplied PEM material; preserve existing trust/access."""

import grp
import hashlib
import json
import re
import socket
import ssl
from pathlib import Path
from cis_lab.remediation_support import require, resolve_secret

TLS_ROOT = Path("/etc/cassandra/tls/cis-remediation")


# Tách dấu vân tay chứng chỉ để so sánh trust trước/sau.
def certificate_hashes(text):
    blocks = re.findall(
        r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", text, re.S
    )
    return {
        hashlib.sha256(ssl.PEM_cert_to_DER_cert(block)).hexdigest() for block in blocks
    }


# Xác minh PEM rồi tạo keystore/truststore trong thư mục mới.
def stores(tx, materials, section):
    ctx = tx.ctx
    paths = {}
    for name in ("certificate", "private_key", "ca_certificate"):
        ref = materials[name]
        path = Path(ref["path"])
        require(
            path.is_file() and not path.is_symlink(),
            "TLS input must be a regular node file",
        )
        require(
            hashlib.sha256(path.read_bytes()).hexdigest() == ref["sha256"],
            "TLS input SHA256 changed",
        )
        paths[name] = path
    key = paths["private_key"]
    require(not key.stat().st_mode & 0o007, "TLS private key is world accessible")
    ca, cert = paths["ca_certificate"], paths["certificate"]
    host = ctx.variables["ansible_host"]
    env = {
        "CIS_STORE_PASSWORD": resolve_secret(
            tx.inputs, materials["store_password_secret"]
        )
    }
    if materials.get("private_key_password_secret"):
        env["CIS_KEY_PASSWORD"] = resolve_secret(
            tx.inputs, materials["private_key_password_secret"]
        )
    tx.run(["openssl", "verify", "-CAfile", str(ca), "-verify_ip", host, str(cert)])
    tx.run(["openssl", "x509", "-in", str(cert), "-checkend", "0", "-noout"])
    cert_public = tx.run(["openssl", "x509", "-in", str(cert), "-pubkey", "-noout"])
    key_args = ["openssl", "pkey", "-in", str(key), "-pubout"]
    if "CIS_KEY_PASSWORD" in env:
        key_args += ["-passin", "env:CIS_KEY_PASSWORD"]
    require(
        cert_public.strip() == tx.run(key_args, env=env).strip(),
        "TLS certificate/private key mismatch",
    )
    # A TLS rollout must keep the CA used by existing operator/member clients valid.
    tls = ctx.request.get("credentials", {}).get("tls", {})
    if tls.get("ca_file"):
        tx.run(
            [
                "openssl",
                "verify",
                "-CAfile",
                tls["ca_file"],
                "-verify_ip",
                host,
                str(cert),
            ]
        )
    elif section == "client_encryption_options":
        raise ValueError(
            "Supply future verified TLS credentials before enabling client TLS"
        )
    current = ctx.config().get(section, {})
    if current.get("truststore") and Path(current["truststore"]).is_file():
        env["CIS_OLD_TRUST_PASSWORD"] = current.get("truststore_password", "")
        old = tx.run(
            [
                "/opt/temurin8/bin/keytool",
                "-list",
                "-rfc",
                "-keystore",
                current["truststore"],
                "-storepass:env",
                "CIS_OLD_TRUST_PASSWORD",
            ],
            env=env,
        )
        require(
            certificate_hashes(old) <= certificate_hashes(ca.read_text()),
            "New trust must include all existing trust anchors",
        )
    plan_id = ctx.request.get("plan_id", tx.identifier)
    require(re.fullmatch(r"[a-f0-9]{32}", plan_id), "Invalid TLS staging identifier")
    folder = TLS_ROOT / plan_id
    group = grp.getgrnam(ctx.group).gr_gid
    tx.mkdir(folder, mode=0o750, gid=group)
    store = folder / "node.keystore"
    trust = folder / "node.truststore"
    marker = folder / "material.json"
    identity = {"materials": materials, "target": host}
    if marker.exists():
        previous = json.loads(marker.read_text())
        require(
            previous["identity"] == identity
            and all(
                hashlib.sha256(Path(p).read_bytes()).hexdigest() == v
                for p, v in previous["files"].items()
            ),
            "Existing TLS staging changed",
        )
    else:
        p12 = tx.folder / "node.p12"
        command = [
            "openssl",
            "pkcs12",
            "-export",
            "-in",
            str(cert),
            "-inkey",
            str(key),
            "-certfile",
            str(ca),
            "-out",
            str(p12),
            "-passout",
            "env:CIS_STORE_PASSWORD",
        ]
        if "CIS_KEY_PASSWORD" in env:
            command += ["-passin", "env:CIS_KEY_PASSWORD"]
        tx.run(command, env=env)
        p12.chmod(0o600)
        staged = tx.folder / "node.keystore"
        tx.run(
            [
                "/opt/temurin8/bin/keytool",
                "-importkeystore",
                "-noprompt",
                "-srckeystore",
                str(p12),
                "-srcstoretype",
                "PKCS12",
                "-srcstorepass:env",
                "CIS_STORE_PASSWORD",
                "-destkeystore",
                str(staged),
                "-deststoretype",
                "JKS",
                "-deststorepass:env",
                "CIS_STORE_PASSWORD",
            ],
            env=env,
        )
        tx.write(store, staged.read_bytes(), mode=0o640, gid=group)
        ca_blocks = re.findall(
            r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----",
            ca.read_text(),
            re.S,
        )
        require(ca_blocks, "No CA certificates supplied")
        staged_trust = tx.folder / "node.truststore"
        for index, block in enumerate(ca_blocks):
            one = tx.folder / ("ca-" + str(index) + ".crt")
            one.write_text(block + "\n")
            one.chmod(0o600)
            tx.run(
                [
                    "/opt/temurin8/bin/keytool",
                    "-importcert",
                    "-noprompt",
                    "-alias",
                    "cis-ca-" + str(index),
                    "-file",
                    str(one),
                    "-keystore",
                    str(staged_trust),
                    "-storetype",
                    "JKS",
                    "-storepass:env",
                    "CIS_STORE_PASSWORD",
                ],
                env=env,
            )
        tx.write(trust, staged_trust.read_bytes(), mode=0o640, gid=group)
        tx.write(
            marker,
            json.dumps(
                {
                    "identity": identity,
                    "files": {
                        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in (store, trust)
                    },
                }
            ).encode(),
            mode=0o640,
            gid=group,
        )
    for path in (store, trust):
        tx.run(
            [
                "/opt/temurin8/bin/keytool",
                "-list",
                "-keystore",
                str(path),
                "-storepass:env",
                "CIS_STORE_PASSWORD",
            ],
            env=env,
        )
    password = env["CIS_STORE_PASSWORD"]
    return {
        "keystore": str(store),
        "keystore_password": password,
        "truststore": str(trust),
        "truststore_password": password,
    }


# Áp dụng pha TLS được duyệt và kiểm handshake/login thực tế.
def apply(tx, operation):
    ctx = tx.ctx
    internode = operation["control_id"] == "5.1"
    if internode:
        section = "server_encryption_options"
    else:
        section = "client_encryption_options"
    values = {
        **ctx.config().get(section, {}),
        **stores(tx, operation["materials"], section),
    }
    if internode:
        phase = ctx.request.get("tls_phase")
        require(
            phase in {"accept", "encrypt", "enforce"},
            "Inter-node TLS requires its coordinated cluster rollout",
        )
        values.update(
            internode_encryption="none" if phase == "accept" else "all",
            optional=phase != "enforce",
            require_endpoint_verification=True,
        )
    else:
        values.update(enabled=True, optional=False)
    tx.stop()
    tx.yaml("TV4", {section: values})
    tx.start()
    if internode and ctx.request["tls_phase"] != "accept":
        ca = operation["materials"]["ca_certificate"]["path"]
        cert = operation["materials"]["certificate"]["path"]
        key = operation["materials"]["private_key"]["path"]
        context = ssl.create_default_context(cafile=ca)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        if operation["materials"].get("private_key_password_secret"):
            password = resolve_secret(
                tx.inputs, operation["materials"]["private_key_password_secret"]
            )
        else:
            password = None
        context.load_cert_chain(cert, key, password=password)
        for peer in ctx.request.get("peer_ips", []):
            if peer == ctx.variables["ansible_host"]:
                continue
            with socket.create_connection(
                (peer, ctx.variables.get("storage_port", 7000)), timeout=15
            ) as raw:
                with context.wrap_socket(raw, server_hostname=peer) as secured:
                    require(
                        secured.version(), "Verified inter-node TLS handshake failed"
                    )
    if not internode:
        from cis_lab.remediation_cql import verify_login
        import time

        deadline = time.monotonic() + 45
        while True:
            try:
                verify_login(
                    ctx, ctx.request["credentials"], [ctx.variables["ansible_host"]]
                )
                break
            except Exception:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(2)
    tx.record(
        "TLS_PHASE_VERIFIED",
        control=operation["control_id"],
        phase=ctx.request.get("tls_phase", "client"),
    )
