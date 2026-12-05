# till-tidy

An Agent Skill that turns a bakery's till export into true sales per product.

UK tills often hold each product up to four times (eat in / take out, hot / cold) because of VAT. till-tidy folds those copies, dining options and "Copy" duplicates into one product. It keeps real variations such as Whole / Half and writes clean CSVs per product, per shop, per day and per hour.

On a sample week from two shops, 26 till items became 10 products.

## Install

- **Claude (claude.ai or desktop):** zip the `till-tidy` folder and upload it in Settings, Capabilities, Skills. Code execution must be on.
- **Claude Code and other agents that read SKILL.md:** copy the folder into your skills directory, for example `~/.claude/skills/till-tidy`.
- **Without an agent:**

  ```bash
  python3 scripts/till_tidy.py examples/square-items-detail-sample.csv --out tidy
  ```

The script uses the Python 3 standard library only. It reads and writes local files and makes no network calls.

## Try it

Ask your agent: "Here is last month's Square export. How many of each product did we really sell per shop?" and attach the CSV.

## Files

- `SKILL.md`: instructions for the agent
- `scripts/till_tidy.py`: the script
- `examples/square-items-detail-sample.csv`: made-up data from two fictional shops
- `tests/`: run `python3 -m unittest discover -s tests`

## Limits

- Detecting look-alike names suggests merges but never makes them; you confirm them with a map file.
- Not tax advice. For VAT rules on eat-in and takeaway food see HMRC VAT Notice 709/1.

## Licence

MIT. Made by [marql](https://marql.one).
