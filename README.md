# Bakery skills

Agent Skills for independent bakeries and bakery chains. Each skill works on the files a bakery already has (till exports, order sheets) and runs on your own computer.

| Skill | What it does |
|---|---|
| [till-tidy](till-tidy/) | Folds the eat-in / take-out and hot / cold copies of each product that UK VAT rules create on the till, and gives true sales per product, per shop, per day and per hour. |

More skills are on the way, starting with a check of each shop's standing order against what the till actually sold.

## Install

- **Claude (claude.ai or desktop):** zip a skill's folder (for example `till-tidy`) and upload it in Settings, Capabilities, Skills. Code execution must be on.
- **Claude Code and other agents that read SKILL.md:** copy the skill's folder into your skills directory, for example `~/.claude/skills/till-tidy`.
- **No agent:** every skill's script also runs on its own with Python 3. See the skill's README.

## Your data

The scripts use the Python standard library only. They read and write local files and make no network calls. The examples are made-up data from fictional shops.

## Licence

MIT. Made by [marql](https://marql.one).
