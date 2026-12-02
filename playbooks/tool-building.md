# Playbook: Tool and software building

## Understand
Spec (see _spec-template.md): goal, inputs, acceptance tests, limits.
Restate the request in two lines. Ask only for what is missing and cannot be found.

## Plan
Numbered steps. Mark each step that has an external effect. Report status "working" with the plan.

## Build
Plan modules, write tests first where practical, then code in a branch.

## Test
lint, unit tests, a clean-control scenario, a failure scenario.

## Review
List the acceptance checks with pass or fail and the measured numbers. Status "needs_approval" for any step with an effect.

## Deliver
Diff summary and test results; merge only on approval.

## Gates (same for every domain)
- Free tools only.
- Tests pass before anything goes to approval.
- Zizo's approval tap before any merge, publish, spend, or message to a third party.
- No client data, secrets or personal data in this public repo.
- No offensive action and no target that is not Zizo's own or written-authorized.
