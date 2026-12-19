# Backend boundary

Keep eligibility, comparison and credit decisions independent of HySDS imports.
Put Mozart, broker, catalog and telemetry I/O behind adapters. Only the trusted
service can publish a validated parent. The synthetic oracle is test-only.
