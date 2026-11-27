# Residual risks

| Risk | Current control | Boundary or next proof |
|---|---|---|
| Executable or plugin impersonates a trusted tool | User-selected absolute path outside target, fixed engine names and argument arrays | No binary attestation or OS sandbox. Only use trusted installations. |
| Concurrent path replacement, mounted filesystems, cloud sync | Local stationary source required. Refuse selected links and hardlinked files. Windows checks local drive type/reparse flags. | No hostile filesystem support. Native junctions and drive redirection pending Windows tests. |
| Scanner reads personal data | Only supported source and manifest names, directory exclusions, no raw stdout/stderr in reports | Source can itself contain private data. Temporary scanner file is local and removed on orderly exit. Abrupt termination may leave a temporary directory. Relative filenames remain visible. |
| Resource exhaustion | 30k entries, 1,500 selected files, 1 MiB each, 32 MiB total, 1 MiB per engine output stream, bounded findings, serial workers, 8 sec per child and 180 sec checked between files | Per-process RAM/job-object limits and forced descendant cleanup unverified. An active file may overrun the overall budget. No arbitrary target processes. |
| False eligibility | Per-profile requirements, evidence errors and skips incomplete, positive failures block, no blanket waivers | Static digest excludes unsupported files and third-party state. Verify full revision and trusted evidence before explicit release review. Receipts are owner assertions, not signatures. |
| Interrupted history / storage | Completed rows stored transactionally, bounded record count. Source never used for the DB | No partial-run recovery. No encryption or hard byte quota. Protect the OS user account. |
| Future tool changes | Store observed versions, bounded parses, fixture tests | Verify new versions on good and bad fixtures. Rules and diagnostics may change. |
| Windows / GUI | Offline smoke script, CLI fallback, side-by-side ZIP | Unsigned, Python-dependent. Windows installer, Tk GUI accessibility, process cleanup and upgrades unverified. |
