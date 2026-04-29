Phase 1 — Self-hosted foundation

Build a stable self-hosted RCP release for real-world operators.
Docker-based self-hosted deployment
Raspberry Pi 5 validated as the known-good baseline
Meshtastic USB support for local deployments
live map, rooms, node details, and operator controls
install, update, and troubleshooting documentation
first public self-hosted release

Phase 2 — Local product polish

Make RCP easier and more reliable for day-to-day local use.
Windows installer path for non-Docker users
simpler setup and first-run experience
improved diagnostics and recovery
message delivery state tracking
outbound retry handling when a send fails or is not confirmed
clearer send status across supported fabrics
stronger operator-facing UX polish

Phase 3 — Hosted RCP instances

Offer RCP as a hosted service.
hosted customer instances on OVH
tenant isolation and instance provisioning
billing-linked instance creation
backup and update flows for hosted customers
hosted admin and support tooling

Phase 4 — Hosted radio connector model

Allow hosted users to connect local radios into their hosted instance.
lightweight local connector/agent
secure pairing between connector and hosted instance
Meshtastic USB support for hosted customers
simplified onboarding for local-radio-to-hosted workflows

Phase 5 — Multi-fabric expansion

Grow RCP into a broader mesh operations platform.
deeper Reticulum support
deeper Meshcore support
true multi-fabric directory and inventory views
unified map, rooms, health, and node details across fabrics
better trust and identity visibility across transports

Phase 6 — Platform maturity

Move from a working product to a polished platform.
monitoring and alerting improvements
stronger backup/export/import tooling
better analytics and dashboards
customer administration improvements
public docs, onboarding, and support materials


Near-term priorities:

Self-hosted Docker release cleanup
First post-launch bugfix pass
Windows installer planning
Hosted OVH architecture planning
Local connector design for hosted users
Product vision

RCP is a self-hosted and hosted mesh operations platform that connects local radios, live network telemetry, messaging, and trust-aware node management into one control center.