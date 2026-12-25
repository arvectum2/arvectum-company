# Historical portfolio snapshot consistency check

The pure helper compares eight historical portfolio rows with separately supplied
canonical rows and matching commit/blob pins. It does not derive facts from source
files or authenticate those pins. It is intentionally not a project registry.
A matching historical record does not indicate current priorities or a completed
review. Operational project inventories and owner overlays are separate inputs.
No historical records, operational data, approvals or configuration are included.
