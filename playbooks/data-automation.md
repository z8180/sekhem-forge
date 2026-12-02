# Playbook: Data and automation

## Understand
Data source, format, volume, schedule, privacy limits, expected output.
Restate the request in two lines. Ask only for what is missing and cannot be found.

## Plan
Numbered steps. Mark each step that has an external effect. Report status "working" with the plan.

## Build
Write the script or workflow on sample data, then a scheduled version.

## Test
unit tests on sample data, empty and malformed input cases, idempotent re-run.

## Review
List the acceptance checks with pass or fail and the measured numbers. Status "needs_approval" for any step with an effect.

## Deliver
Script in a branch, run log, output sample.

## Gates (same for every domain)
- Free tools only.
- Tests pass before anything goes to approval.
- Zizo's approval tap before any merge, publish, spend, or message to a third party.
- No client data, secrets or personal data in this public repo.
- No offensive action and no target that is not Zizo's own or written-authorized.
