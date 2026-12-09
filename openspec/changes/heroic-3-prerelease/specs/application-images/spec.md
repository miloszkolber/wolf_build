## ADDED Requirements

### Requirement: Explicit Heroic prerelease adoption

The application resolver SHALL allow the explicitly reviewed `v3.0.0-beta.2` Heroic asset only by its exact release and SHA-256 identity. Stable resolution remains the baseline outside the explicit prerelease selection.

#### Scenario: Explicitly selected Heroic prerelease

- **WHEN** the approved Heroic prerelease candidate is assembled
- **THEN** acquisition rejects a different release, asset or checksum
- **AND** candidate checks do not use production profiles or saves
- **AND** publication and deployment do not precede review of the profile migration and rollback boundary
