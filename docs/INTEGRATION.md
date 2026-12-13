# Integrated audit: preparation and acceptance

The integration branch is `integration/full-audit`, based on `origin/main` and
containing all four member branches. It is a candidate for cloud validation;
merging source and passing offline tests are not evidence that a cloud cluster
is compliant. Do not merge it into `main` until review and cloud acceptance.

## Scope and architecture

The controller runs the CLI, Ansible and reports. The Cassandra driver runs in a
Python 3.10 venv on each node. A shared SSH transport uses inventory or explicitly
pinned SSH aliases, sends credentials over stdin, caches observations and never
disables host-key or certificate verification. Audit never invokes provisioning,
changes a role/password, restarts a service, or enables logging/TLS.

The baseline remains Cassandra **4.0.19**, Temurin **8u472-b08**, Ubuntu **22.04**
on Cassandra nodes. The intended controller baseline is Python **3.14** and
ansible-core **2.21.5**. Test interpreter versions are recorded separately.

| Scope | Controls | Execution |
| --- | --- | --- |
| Node | 1.1–1.6, 2.1, 2.2, 3.1, 3.2, 3.4, 3.5, 4.1, 4.2, 5.2 | Once per selected node |
| Cluster | 3.3, 3.6, 3.7, 3.8, 5.1 | One aggregated conclusion across selected nodes |

An audit of three selected nodes produces **50 records representing 20 unique
controls**, not 50 controls. The most severe node outcome prevents a cluster
PASS. Cluster role checks require matching observations and common cluster
membership. `--limit` narrows the evidence scope: include every cluster node for
final acceptance. Manual CIS labels stay Manual even when software collects data.

## Prepare the lab before audit

1. Use a private cloud network. Permit Cassandra traffic only inside the lab;
   never expose 7000/9042 to `0.0.0.0/0`. Establish the approved administration path
   to the controller and verify SSH host keys.
2. Provision the pinned platform with the TV1 Ansible role after reviewing its
   explicit opt-in variables. The two old shell installers are retired because
   they could install a different Java patch. `bootstrap/live-platform.yml` is a
   **single-node loopback smoke test**, not a three-node cluster provisioner.
3. Configure and verify the real cluster topology under a reviewed provisioning
   plan. For 3.6 use a newly built lab with at least two Cassandra DCs, consistent
   `system_auth` replication, and a policy-approved non-superuser allowed in one
   DC and denied in the other. One DC cannot prove datacenter isolation.
4. Prepare `/opt/cis-lab/venv` on every node with `cassandra-driver==3.29.2` and
   `PyYAML==6.0.3`. The explicit preparation playbook is
   [audit-runtime.yml](../ansible/audit-runtime.yml). It requires
   `audit_runtime_install_confirmed=true`; audit itself never installs packages.
5. For full audit use `--become` and a reviewed noninteractive sudo arrangement.
   The current probe executes node-local Python as root to read process/config
   identity. This is a privileged lab audit account, not a least-privilege
   production collector. Interactive sudo remains available for platform-only
   preflight, not full audit.

On the Linux controller, from the repository root:

```bash
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-ansible.txt
```

Store operational input outside Git, for example in `$HOME/.config/cis-lab/`:

* `inventory.yml`: actual node addresses, SSH user/key, `cluster_name`, and optional
  `cql_port`, `storage_port`, `tls_server_name`, `audit_python` per node. The
  repository inventory is a development template, not a declaration of deployed IPs.
* `ssh_config`: verified host aliases and host keys matching inventory aliases.
  With this option SSH config controls routing; use the same aliases for all modules.
* `policy.yml`: a lab-specific reviewed copy of [lab.yml](../policies/lab.yml).
  Record a real approver/date/review deadline. The repository template stays
  unapproved. Set the Python minimum and per-control update reviews based on
  evidence, not to make the installed versions pass. A matching pinned Java or
  Cassandra version alone does not establish that it is current.
* `credentials.json`: mode **0600**, nonempty `username`/`password`, and optional
  `datacenter_probe`, `tls`, `internode_tls`. Never pass passwords in argv.

Credential structure (all values below are placeholders):

```json
{
  "username": "lab_dba",
  "password": "<private value supplied outside Git>",
  "datacenter_probe": {
    "username": "app_reader",
    "password": "<private probe value>"
  },
  "tls": {
    "ca_file": "/etc/cassandra/tls/ca.crt",
    "cert_file": "/etc/cassandra/tls/probe.crt",
    "key_file": "/etc/cassandra/tls/probe.key"
  },
  "internode_tls": {
    "ca_file": "/etc/cassandra/tls/ca.crt",
    "cert_file": "/etc/cassandra/tls/node.crt",
    "key_file": "/etc/cassandra/tls/node.key"
  }
}
```

TLS paths above are **on each node**, not the controller. Keep each node's own
private material outside Git. Certificates must have appropriate DNS/IP SANs.
The offline certificate script prepares PEM/PKCS12 material only; it does not
install a Java truststore or activate TLS. For a non-TLS initial audit omit TLS
material; TLS controls should fail or need review, never be forced to PASS.

Security-update review shape for 1.2/1.4 under `platform.update_review`:
`baseline_version`, official `source_url`, UTC `reviewed_at`, UTC `expires_at`,
real `approved_by`, and `current`. Leave it absent when not reviewed; the result
is NEEDS_REVIEW. There is no automatic version upgrade.

## Run the unified audit

```bash
python -m cis_lab preflight \
  --inventory "$HOME/.config/cis-lab/inventory.yml" \
  --policy "$HOME/.config/cis-lab/policy.yml" \
  --ssh-config "$HOME/.config/cis-lab/ssh_config" --become

AUDIT_OUT="artifacts/run-$(date -u +%Y%m%dT%H%M%SZ)"
python -m cis_lab audit \
  --inventory "$HOME/.config/cis-lab/inventory.yml" \
  --policy "$HOME/.config/cis-lab/policy.yml" \
  --ssh-config "$HOME/.config/cis-lab/ssh_config" \
  --credentials-file "$HOME/.config/cis-lab/credentials.json" \
  --become --out "$AUDIT_OUT"
```

Use a new output directory for every run. Output includes `results.json`,
`run.json` with provenance hashes and selected nodes, `summary.json`,
`report.html`, and sanitized successful node observations in `evidence/`.
Exit codes: **0** all PASS, **1** FAIL, **2** ERROR, **3** incomplete/review.
Unapproved policy prevents PASS; connection errors remain ERROR.

Export a printable report or a review-only plan from that same run:

```bash
python -m cis_lab report --input "$AUDIT_OUT/results.json" --out "$AUDIT_OUT/report.pdf"
python -m cis_lab plan --input "$AUDIT_OUT/results.json" --out "$AUDIT_OUT/plan.json"
```

The general `cis_lab apply` remains deliberately disabled because there is no
approved generic backend. Its dry run only validates review input and never
changes nodes. TV3's narrowly scoped, signed table-grant revocation remains
available via `python -m checks.access` and requires a **standalone TV3 live
audit** with its own provenance; see [TV3 instructions](../checks/access/README.md).
Do not pass an integrated generic plan to the TV3 backend. Dictionary-export
roles now prepare candidates only; they do not silently change live YAML,
passwords, logging or services.

## Functional evidence and limitations

* 2.1/2.2 check the configuration tied to the running process. 3.1 examines
  effective superusers and a separate approved login administrator. 3.2 first
  proves a successful independent authenticated connection; only a genuine
  authentication rejection establishes rejection of the default credential.
* 4.1 reads live logger levels and persistent Logback XML. 4.2 issues a uniquely
  marked read-only `LIST ROLES` and checks for that event with `auditlogviewer`.
  Filters or asynchronous log publication can require review. Audit queries and
  attempted logins naturally generate new logs; no DDL/DML is issued.
* 5.1 requires `all`, nonoptional encryption, configured protocol restrictions
  and verified peer handshakes from every selected node, including Cassandra's
  `require_endpoint_verification` when required by policy. 5.2 requires a verified
  TLS CQL login and a separate plaintext native OPTIONS rejection test. A
  successful TLS 1.2 handshake alone cannot prove old protocols are disabled.
* A current approved policy, a working multi-DC lab, CA/client material and a
  real cloud run cannot be manufactured by code or offline fixtures.
* Historical evidence under `bootstrap/evidence/`, `checks/access/evidence/`
  and `KetQuaKiemTraNhom/` remains historical. Never combine different runs into
  one compliance result or treat those files as this integration's live acceptance.

## Acceptance before merging to main

Run offline regression tests, review the changes, then audit the same cloud lab
with all modules. Record controlled compliant/noncompliant cases, missing/expired
policy, a failed node connection, TLS trust failure, and a two-DC allow/deny case.
Any deliberate sensitive change must have its own reviewed plan and approval.
Keep before/after runs separate. Confirm no secrets are in Git or reports.

Tests:

```bash
python -m pip install -r requirements-test.txt
python -m pytest -q bootstrap/tests tests checks/access/tests
ansible-playbook -i inventories/dev.yml ansible/site.yml --syntax-check
ansible-playbook -i inventories/dev.yml ansible/audit-runtime.yml --syntax-check
```

Run the collector suite on Linux/WSL; native Windows lacks `grp`/`fcntl`.

Implementation details were checked against the pinned upstream sources:
[AuditLogOptions](https://github.com/apache/cassandra/blob/cassandra-4.0.19/src/java/org/apache/cassandra/audit/AuditLogOptions.java)
and [EncryptionOptions](https://github.com/apache/cassandra/blob/cassandra-4.0.19/src/java/org/apache/cassandra/config/EncryptionOptions.java).
An explicit non-generic `protocol` can add to `accepted_protocols`; the checker
evaluates both fields rather than assuming that the list overrides the scalar.
