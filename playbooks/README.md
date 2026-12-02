# Playbooks

One file per domain. The control panel domain chip sets the request's domain; the handler loads the matching playbook,
fills a spec from _spec-template.md, then follows Understand, Plan, Build, Test, Review, Deliver.
Every playbook carries the same gates. tools/test_playbooks.py fails CI if a playbook loses a section or a gate.
