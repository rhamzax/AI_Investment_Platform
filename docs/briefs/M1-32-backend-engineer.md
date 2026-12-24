# M1-32 (I2, I3, I4 file only): the parts of the improving loop

From `docs/design/M1-28.md`: I2 (`improve/diff.py`, exactly one change, change text), I3 (optional `reason` on the Strategist's reply) and the I4 migration file with its tests. Do not run the migration.

Hamza wants the agents to continue by themselves, not only for one run. Extend the tables and job so a user can turn on "Keep improving" for a strategy: rounds repeat until they stop it, the day's spending limit is reached, or several runs in a row find nothing; it carries on the next day by itself. At most one per user. It never changes the user's version: it saves suggestions, and shows the total tried. Survive a server restart without losing or repeating a round. Update the design where this differs.

Run `python -m pytest backend`. Answer under 150 words with the real output.
