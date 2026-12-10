CREATE TABLE units (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  key_version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);

CREATE TABLE unit_members (
  unit_id TEXT NOT NULL REFERENCES units(id) ON DELETE CASCADE,
  email TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin', 'viewer')),
  PRIMARY KEY (unit_id, email)
);
CREATE INDEX unit_members_email ON unit_members(email);

CREATE TABLE hosts (
  id TEXT PRIMARY KEY,
  unit_id TEXT NOT NULL REFERENCES units(id) ON DELETE CASCADE,
  machine_key TEXT NOT NULL,
  hostname TEXT NOT NULL,
  os_name TEXT,
  os_build TEXT,
  chrome_version TEXT,
  edge_version TEXT,
  last_seen TEXT NOT NULL,
  UNIQUE (unit_id, machine_key)
);

CREATE TABLE scans (
  id TEXT PRIMARY KEY,
  unit_id TEXT NOT NULL REFERENCES units(id) ON DELETE CASCADE,
  host_id TEXT NOT NULL REFERENCES hosts(id) ON DELETE CASCADE,
  pack_code TEXT NOT NULL,
  pack_id TEXT NOT NULL,
  pack_name TEXT NOT NULL,
  doc_version TEXT,
  pack_sha256 TEXT,
  agent_version TEXT,
  scanned_at TEXT NOT NULL,
  received_at TEXT NOT NULL,
  total INTEGER NOT NULL,
  pass INTEGER NOT NULL,
  fail INTEGER NOT NULL,
  error INTEGER NOT NULL,
  manual INTEGER NOT NULL,
  na INTEGER NOT NULL,
  UNIQUE (host_id, pack_code, scanned_at)
);
CREATE INDEX scans_unit ON scans(unit_id, received_at);
CREATE INDEX scans_host ON scans(host_id, pack_code, scanned_at);
CREATE INDEX scans_received ON scans(received_at);

CREATE TABLE scan_results (
  scan_id TEXT PRIMARY KEY REFERENCES scans(id) ON DELETE CASCADE,
  results TEXT NOT NULL
);
