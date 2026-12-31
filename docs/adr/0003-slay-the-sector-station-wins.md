# Slay the Sector's station wins, with no shared id

Both mods must stay standalone but share one station when installed together. Ghost Core Arena uses
Slay the Sector's `sts_hub` when it exists, and creates its own `gca_arena` otherwise. The check runs
on every load, so installing or removing Slay the Sector in the middle of a campaign moves the Arena.

## Considered options

- A neutral id both mods create and adopt: breaks the `gca_` prefix rule, needs a migration of
  existing Slay the Sector saves, and its removal tool would delete a station still in use.
- Ghost Core Arena creating `sts_hub` itself: works with today's Slay the Sector, but one mod would
  own content under the other's prefix, with the same removal problem.

## Consequences

- Nothing may keep a lasting reference to the station; look it up each time.
- Ghost Core Arena owns the common menu, so Slay the Sector must hand over the station dialog when
  both are enabled. Versions that do not are never shared with: they keep a separate station.
- Ghost Core Arena depends on the name of Slay the Sector's `HubDialog` class.
