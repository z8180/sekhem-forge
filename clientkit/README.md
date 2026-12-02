# Client self-check kit

These scripts are run BY THE CLIENT on their own machine and network. Nothing here is run by us against the client.
Each needs an explicit flag stating the user owns or is authorized to test the network. They are non-intrusive:
TCP connect to a handful of ports on the client's own router, or reading the local list of listening sockets.
No exploitation, no password guessing, no traffic to third parties (except the HIBP range lookup, which sends only a 5-character hash prefix).

- router_selfcheck.py --i-own-this-network --label home > router_selfcheck.json
- exposure_selfcheck.py --i-own-this-network --label home > exposure_selfcheck.json
- pwned_password_check.py --label email-main  (asks for the password with hidden input, prints only a count)

The client sends the JSON files back. Passwords are never stored or sent.
