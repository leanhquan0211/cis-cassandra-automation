-- REVIEW ONLY: statements have ordering/gating requirements; do not execute as a batch.
-- Secret references are not passwords. Consult docs/HARDENING-PLAN.md.
ALTER KEYSPACE system_auth WITH replication = {'class': 'NetworkTopologyStrategy', 'DC1': 2, 'DC2': 1};
CREATE ROLE lab_dba WITH PASSWORD = '$SECRET:lab_dba_password' AND SUPERUSER = true AND LOGIN = true;
CREATE KEYSPACE IF NOT EXISTS cis_demo WITH replication = {'class': 'NetworkTopologyStrategy', 'DC1': 2, 'DC2': 1};
CREATE TABLE IF NOT EXISTS cis_demo.items (id int PRIMARY KEY, value text);
CREATE ROLE reader_role WITH SUPERUSER = false AND LOGIN = false;
CREATE ROLE writer_role WITH SUPERUSER = false AND LOGIN = false;
CREATE ROLE app_reader WITH PASSWORD = '$SECRET:app_reader_password' AND SUPERUSER = false AND LOGIN = true;
CREATE ROLE app_writer WITH PASSWORD = '$SECRET:app_writer_password' AND SUPERUSER = false AND LOGIN = true;
GRANT reader_role TO app_reader;
GRANT writer_role TO app_writer;
GRANT SELECT ON TABLE cis_demo.items TO reader_role;
GRANT SELECT ON TABLE cis_demo.items TO writer_role;
GRANT MODIFY ON TABLE cis_demo.items TO writer_role;
ALTER ROLE app_reader WITH ACCESS TO DATACENTERS {'DC1'};
REVOKE ALL PERMISSIONS ON ROLE lab_dba FROM cassandra;
ALTER ROLE cassandra WITH PASSWORD = '$SECRET:disabled_vendor_password' AND LOGIN = false AND SUPERUSER = false;
