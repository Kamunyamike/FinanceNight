# Project Status: quantlab

Authoritative progress record. Last updated: 2026-12-31 22:38 (+03:00).

**Reporting protocol** (permanent, set by PM directive 2026-12-31)
- Before a task: read this file, confirm the authorized objective, avoid repeating completed work. Then record the task as IN PROGRESS with objective and start time.
- During: record findings, errors, blockers and decisions at meaningful milestones only.
- After: set PASS, FAIL or BLOCKED; record files changed, tests, results, open issues and next action. If interrupted, record what was done, the blocker and the safest recovery step. Never mark incomplete work as successful.
- Style: at most 4 bullets per milestone, edit only relevant sections, no logs. Never erase a finding without recording why. Before reporting in chat, update this file and rewrite the CURRENT PROGRESS REPORT section of `prd.txt`; never change the requirements above it (this replaced the earlier "do not modify `prd.txt`" rule on 2026-12-31).

## Active Task

**Full-year 2026 M15 conversion: IN PROGRESS** (started 22:38)
- Objective: convert both validated 2026 files to M15 bid candles with the existing `ticks.py`, then verify them.
- Output goes to `data/2026/`, leaving the January candles in place. BTCUSD and USTEC run as separate processes.
- Estimated time: 7 minutes for BTCUSD, 40 for USTEC. No candle files appear until a conversion ends.
- Recovery if interrupted: rerun the affected instrument; source files are only read.

## Project Overview

- Python research framework for two Exness instruments: BTCUSD and a Nasdaq-100 CFD (symbol `USTEC` in the data).
- Holds market configuration, validated CSV loaders and a tick-to-M15 converter. No strategies, backtesting or broker connectivity.

## Current Development Phase

Full-year 2026 M15 conversion. Data validation passed (GO).

## Completed Milestones

**Configuration** (`configs/markets.toml`, `config.py`)
- NAS100 CFD and BTCUSD configured independently, with Exness as broker.
- Symbols, contract size, spread, leverage, commission, swaps and sessions are configurable; all unset.

**CSV and MT5 loaders** (`data.py`)
- The first invalid record stops the load; nothing is repaired. All times are normalized to UTC.
- Timestamps without an offset are rejected; MT5 exports need an explicit source timezone.

**Version control**
- Local Git repository, one commit (`a0b18da`), no remote. An earlier status report is kept in that commit's `prd.txt`.

**Tick-to-M15 converter** (`ticks.py`, not committed)
- Streams quotes into bid OHLC candles with quote count and average spread. Invalid quotes are skipped and counted.
- Gaps are reported separately; no candles are fabricated.

## Data Validation Results

### January 2026 files: COMPLETE

| | BTCUSD | USTEC |
|---|---|---|
| Quotes accepted / rejected | 2,336,767 / 0 | 4,275,536 / 0 |
| Quotes repeating the previous timestamp (accepted) | 4,177 | 58,005 |
| M15 candles | 2,976 | 1,916 |
| First to last candle (UTC) | 01-01 00:00 to 01-31 23:45 | 01-01 23:00 to 01-30 21:45 |
| Gaps (missing candles) | 0 | 20 (864) |
| Average spread per candle | 12.60 in every candle | 1.34 to 1.82 |

- A separate implementation matched every candle. Source checksums were unchanged after conversion.
- The January source files have since been replaced in the workspace by the full-year files; the candles remain in `data/`.

### Full-year 2026 files: COMPLETE, verdict GO for M15 conversion

Every row was read by a single-process, read-only scan (22:22 to 22:36, exit code 0).

| | BTCUSD | USTEC |
|---|---|---|
| Total quotes | 43,871,856 | 234,786,993 |
| First quote (UTC) | 2026-01-01 00:00:05 | 2026-01-01 23:00:02 |
| Last quote (UTC) | 2026-12-30 23:59:59 | 2026-12-30 23:59:59 |
| Missing months | None | None |
| Malformed, wrong symbol, bad timestamp or bad price | 0 | 0 |
| Out of order | 0 | 0 |
| Quotes repeating the previous timestamp | 85,269 | 15,265,568 |
| of which identical rows | 84,537 | 211,165 |
| Silences of 15 minutes or more | 2 | 259 |

- 31 December is absent from both files. January totals match the earlier January files exactly.
- BTCUSD silences (UTC): 14 June 06:01 to 06:27 and 12 December 08:22 to 08:39.
- USTEC silences are mostly about 1 hour (201) or weekend length; all are unverified against Exness trading sessions.

## Test Results

- 62 of 62 passed on the last full run (2026-12-31, about 21:55). Project code and tests have not changed since.
- Tests use synthetic data; the converter was also run on the real January files.

## Known Issues and Research Risks

- **Coverage:** one year only (2026), against a goal of multiple years.
- **Costs:** commission, swaps and contract sizes are unknown. BTCUSD's constant 12.60 January spread needs checking against the intended account type; the last 2026 quotes show about 4.48.
- **Gaps:** USTEC gaps look like session closures but are unverified. Silences shorter than a candle are not reported (January BTCUSD had five of 2 to 4 minutes).
- **Identical rows:** they do not affect OHLC, but slightly affect quote count and average spread. Kept, not removed.
- **Uneven quote density:** USTEC monthly quotes range from 4.3 million (January) to 80.8 million (November), so quote count is not comparable across months.
- **Workspace:** `ticks.py` and its tests are not committed. Drive C: is 97% full (8.1 GB free). An earlier inspection stalled; the cause was never confirmed.

## Pending Decisions

- Instrument naming: the data uses `USTEC`; the config lists only `NAS100` and `US100`.
- Which Exness account type to research, with its contract specifications and trading sessions.
- Whether to obtain earlier years, and where to store them.
- When to commit the converter.

## Next Authorized Task

Record the scan results and verdict. Only if validation passes, convert BTCUSD and then USTEC to M15 with `ticks.py` and verify the candles.

- Estimated conversion time, from the January run: about 7 minutes for BTCUSD and 40 for USTEC.

## Progress History

All entries 2026-12-31.

- Configured NAS100 and BTCUSD, then set Exness as broker.
- Built the CSV loader. It first read timestamps without an offset as UTC; changed to reject them because that was ambiguous.
- Added MT5 export support with a mandatory source timezone.
- 21:34: Initialized Git and made the first commit.
- 21:55: Built the tick converter and converted January 2026 for both instruments.
- Full-year files arrived. A first inspection stalled and was stopped. Bounded samples then found no structural faults. An initial suspicion of a stretch with no line breaks was dropped because the same reads later completed normally.
- A parallel full scan was stopped by directive before producing results. A single-process scan replaced it and is running.
- 22:27: Created this document.
- 22:30: PASS. Adopted the permanent reporting protocol and added the Active Task section. Files changed: `PROJECT_STATUS.md`. No tests needed.
- 22:33: PASS. Separated the expected scan finish from the enforced timeout and stopped interim polling. Files changed: `PROJECT_STATUS.md`.
- 22:35: Directive received to finish validation, then convert if it passes. Scan still running, so conversion was not started. Added the progress-report section to `prd.txt`.
- 22:38: PASS. Full-year validation finished with no data errors; verdict GO. M15 conversion started.
