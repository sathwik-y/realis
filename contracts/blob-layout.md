# Blob store key layout

One bucket (`S3_BUCKET`, default `vic-artifacts`). MinIO locally, S3 in prod — same keys.
All keys are deterministic so either plane can locate an object from DB ids alone.

```
documents/{vendor_id}/{run_id}/{document_id}.html        raw rendered HTML (provenance)
documents/{vendor_id}/{run_id}/{document_id}.png         full-page screenshot
cassettes/{run_id}/{probe_result_id}.json                sanitized replay cassette (novel)
artifacts/{run_id}/python_sdk/...                         generated Python SDK tree
artifacts/{run_id}/typescript_sdk/...                     generated TypeScript SDK tree
artifacts/{run_id}/java_sdk/...                           generated Java SDK tree
artifacts/{run_id}/mcp_server/...                         generated MCP server
artifacts/{run_id}/tests/...                              generated pytest suite + CI workflow
artifacts/{run_id}/findings.md                            human report
artifacts/{run_id}/openapi.yaml                           final verified spec
artifacts/{run_id}/bundle.zip                             everything, zipped
attestations/{finding_id}.zip                             signed, replayable proof bundle (novel)
```

DB columns hold the exact key (e.g. `documents.s3_key_html`, `probe_results.cassette_s3_key`,
`generated_artifacts.s3_key`, `findings.attestation_s3_key`). Large probe response bodies that
exceed the inline JSONB cap are offloaded under `cassettes/` and referenced.
