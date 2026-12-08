# Bank statement to spending report

![cover](assets/cover.png)

Turn bank or credit-card statement CSVs into a private spending report - auto-detects the columns, categorises every transaction (editable rules), finds recurring subscriptions and their yearly cost, top merchants, biggest payments and month-by-month in/out - as an HTML report with charts plus a categorised CSV, then gives concrete ways to save. Runs fully offline. Use when the user shares a bank/card statement, asks where their money goes, wants a budget, or wants to find and cancel subscriptions.

An agent skill in the open **SKILL.md** format. It works with Claude Code, Codex CLI, Cursor, Gemini CLI, VS Code Copilot and other agents that load skills.

## Install

**Claude Code** (personal skills folder):

```bash
git clone https://github.com/HunainDanish/bank-statement-spending-report.git ~/.claude/skills/bank-statement-spending-report
```

Windows (PowerShell):

```powershell
git clone https://github.com/HunainDanish/bank-statement-spending-report.git "$env:USERPROFILE\.claude\skills\bank-statement-spending-report"
```

Other agents: copy this folder into the agent's skills directory. Then just ask your agent for the task; it loads the skill when it fits.

Also on the Agensi marketplace: https://www.agensi.io/creators/hunain-danish

## What's inside

- `SKILL.md` - the instructions your agent follows
- `scripts/spending.py` - categorises statement CSVs, finds recurring subscriptions and writes an HTML report with charts (standard library only, runs offline)

## Example report

![report](assets/report.png)

## Author

Hunain Danish - Full-stack & AI engineer. [LinkedIn](https://www.linkedin.com/in/hunaindanish) · [Portfolio](https://hunain-danish.vercel.app)

## License

MIT
