# Shenzhen Transit Planner Skill

Agent skill for planning Shenzhen public-transit routes from local metro and bus data.

The skill uses a local SQLite transit graph and bundled Python scripts. It is designed for Codex-compatible and Hermes-compatible skill loaders that understand a `SKILL.md` directory layout.

## Contents

- `SKILL.md`: skill trigger metadata and workflow instructions
- `scripts/route_plan.py`: static route planner over the local SQLite graph
- `scripts/import_gtfs.py`: GTFS static importer
- `references/`: routing and data-source notes
- `agents/openai.yaml`: UI metadata for OpenAI/Codex skill listings

## Install

For Codex:

```bash
cp -R shenzhen-transit-planner-skill ~/.codex/skills/shenzhen-transit-planner
```

For Hermes:

```bash
cp -R shenzhen-transit-planner-skill ~/.hermes/skills/shenzhen-transit-planner
```

Restart or refresh the agent runtime after installation so it can rescan skills.

## Data

This repository does not include Shenzhen transit data. Import authorized GTFS-format static data into `assets/data/shenzhen_transit.sqlite`:

```bash
python3 scripts/import_gtfs.py /path/to/gtfs-folder \
  --db assets/data/shenzhen_transit.sqlite \
  --source-name "source label" \
  --data-updated-at "YYYY-MM-DD"
```

Do not redistribute transit datasets unless the source license explicitly permits redistribution.

## Usage

```bash
python3 scripts/route_plan.py --origin "福田站" --destination "深圳湾公园" --depart "08:30"
```

The current planner is static graph-based. `--depart` is accepted for prompt compatibility, but it does not calculate timetable-dependent waiting time.

## License

Apache License 2.0. See `LICENSE`.
