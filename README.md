<p align="center">
  <img src="assets/banner.png" alt="Bakery skills by marql: five till lines for one cinnamon bun become one product, 273 sold" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licence: MIT" src="https://img.shields.io/badge/licence-MIT-87e000?labelColor=010d1f"></a>
  <img alt="Python 3, standard library only" src="https://img.shields.io/badge/python-3%20·%20stdlib%20only-87e000?labelColor=010d1f">
  <img alt="No network calls" src="https://img.shields.io/badge/network-none-87e000?labelColor=010d1f">
  <img alt="Agent Skills" src="https://img.shields.io/badge/format-Agent%20Skills-87e000?labelColor=010d1f">
</p>

# Bakery skills

Agent Skills for independent bakeries and bakery chains. Each one works on files a bakery already has, like till exports and order sheets, and runs on your own computer.

## Skills

| Skill | Status | What it does |
|---|---|---|
| **[`till-tidy`](till-tidy/)** | ready | Folds the eat-in / take-out and hot / cold copies of each product that UK VAT rules create on the till. Gives true sales per product, per shop, per day and per hour. |
| `order-vs-till` | next | Checks each shop's standing order against what the till actually sold. |

## What till-tidy does

A UK till often holds the same bun four or five times. Here is one week from the [sample export](till-tidy/examples/square-items-detail-sample.csv):

| On the till | Sold |
|---|---:|
| Cinnamon Bun (Take Out)(Cold) | 142 |
| Cinnamon Bun (Eat In)(Cold) | 53 |
| Cinnamon Bun (Eat In)(Hot) | 39 |
| Cinnamon Bun (Take Out)(Hot) | 37 |
| Cinnamon Bun (Take Out)(Cold) Copy | 2 |
| **After till-tidy: Cinnamon Bun** | **273** |

Across the whole sample, 26 till items become 10 products. Real variations such as Whole and Half loaves stay separate. Look-alike names such as "Pain Au Chocolate" and "Pain au Chocolat" are flagged for you to confirm, never merged on a guess.

## Quick start

```bash
git clone https://github.com/marql-one/bakery-skills.git
cd bakery-skills/till-tidy
python3 scripts/till_tidy.py examples/square-items-detail-sample.csv --out tidy
```

Or give the skill to your agent and ask: *"Here is last month's Square export. How many of each product did we really sell per shop?"*

## Install

<details>
<summary><b>Claude (claude.ai or desktop app)</b></summary>

Zip a skill's folder (for example `till-tidy`) and upload it in Settings → Capabilities → Skills. Code execution must be on.
</details>

<details>
<summary><b>Claude Code and other agents that read SKILL.md</b></summary>

Copy the skill's folder into your skills directory:

```bash
cp -r till-tidy ~/.claude/skills/till-tidy
```
</details>

<details>
<summary><b>No agent</b></summary>

Every skill's script runs on its own with Python 3. See the skill's README.
</details>

## Your data

The scripts use the Python standard library only. They read and write local files and make no network calls. The examples are made-up data from two fictional shops.

## Licence

MIT. Made by [marql](https://marql.one), the AI operator for multi-location retail chains.
