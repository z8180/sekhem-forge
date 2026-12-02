# Playbook: Defensive security (own or written-authorized assets only)

## Understand
A client or asset scope file exists (written authorization, assets, dates). Without it: stop.
Restate the request in two lines. Ask only for what is missing and cannot be found.

## Plan
Numbered steps. Mark each step that has an external effect. Report status "working" with the plan.

## Build
Run assessor and sentinel checks on the scoped assets; write findings with severity and fix steps.

## Test
assessor tests, sword (simulated attacks all caught), data guard, scope refusal test.

## Review
List the acceptance checks with pass or fail and the measured numbers. Status "needs_approval" for any step with an effect.

## Deliver
Client report (never claim "unhackable"; say what was and was not checked).

## Gates (same for every domain)
- Free tools only.
- Tests pass before anything goes to approval.
- Zizo's approval tap before any merge, publish, spend, or message to a third party.
- No client data, secrets or personal data in this public repo.
- No offensive action and no target that is not Zizo's own or written-authorized.
