# CGNIX hardware profile templates

Copy the appropriate template into its canonical profile directory, replace all placeholder values, and cite the exact source and revision for each hardware fact.

- SoC template -> `targets/soc/<soc-id>.json`
- Board template -> `targets/boards/<board-id>.json`
- Add-on template -> `targets/addons/<addon-id>.json`
- Composed target template -> copy `targets/composed-target-v2.template.json` to `targets/<target-id>.profile.json`

Do not treat placeholder values as valid facts. A template is intentionally incomplete and is not accepted as a composed build target. Before completing a board profile, inspect the exact schematic, connector pinout, module population, jumper topology and relevant quirks. Unknown connector/pin maps must remain marked incomplete rather than being guessed.

Board reservations are only for board-owned fixed wiring or unavailable pins. External add-on GPIO assignments belong in the composed target's add-on connection map.

The current schema files are:
- `targets/profile-model-v1.schema.json`
- `targets/composed-target-v2.schema.json`

A profile's schema validity is not proof of electrical safety, physical measurement, driver support or hardware testing.
