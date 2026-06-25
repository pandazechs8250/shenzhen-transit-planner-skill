# Routing Rules

Use these defaults unless the user gives a different preference.

## Ranking

1. Shortest total estimated time
2. Fewer transfers
3. Less walking
4. Prefer metro over bus when times are similar because travel time is usually more predictable

## Defaults

- Walking speed: 1.25 m/s
- Transfer penalty: 5 minutes
- Metro reliability bonus: subtract 2 minutes from ranking cost only, not displayed travel time
- Bus uncertainty penalty: add 3 minutes to ranking cost for each bus leg when no live data is available
- Nearby stop walking transfer limit: 800 meters unless the database provides explicit transfers

## Output

For each candidate, show:

- Estimated total time
- Boarding line/route and stop
- Transfer stop and next line/route
- Alighting stop
- Walking time or distance when available
- Data freshness caveat when applicable
