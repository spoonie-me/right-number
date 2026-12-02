# Right Number

You checked the paper. Did you check the number?

A local model reads a health document and says which table cell each number in the text is about. Plain code does the comparing and the arithmetic, and writes the report.

**A demo, not a fact checker or medical product. Made-up data only.**

## Install on Windows (Dell Pro Max 16 Plus)

> Status, 2 December 2026: on a Dell Pro Max 16 Plus (Windows) the tests pass. A run in Portable Computer with PPLX 27B has not been confirmed yet.

1. In the Perplexity app, sign in, then in Settings > Local Inference download PPLX 27B. When the card shows Ready, pick PPLX 27B under Local in the model menu. Local tools are used only in Local mode.
2. Install Python 3 from python.org, or with `winget install -e --id Python.Python.3.13`. Open a new PowerShell window afterwards.
3. Get this repo (Git, or GitHub's Download ZIP), open PowerShell in its folder and run the tests:

```powershell
python -m unittest discover -s tests
```

4. Find the full path to Python (the app needs a full path, it does not search PATH):

```powershell
python -c "import sys; print(sys.executable)"
```

5. Menu > Settings > MCP servers > Add server > Local (stdio). Name: `right-number`. Command: the path from step 4. Argument: the full path to `server.py`. Press Test, then Add.
6. Skills: Perplexity's help pages do not describe adding a `SKILL.md`. If your app has a Skills page, upload `skill/right-number/SKILL.md`. Without it, check that the model gives the tool's verdicts unchanged.
7. If you change the code, stop the old server process (`tasklist /v /fi "imagename eq python.exe"` shows its id, then `Stop-Process -Id <id>`) so Portable Computer starts a new one.

## Install on a Dell GB10 (Linux)

> Status, 2 December 2026: not tested on the GB10. On the author's GB10 (Ubuntu 26.04.1) the app said on-device models were unavailable because GPU memory capacity could not be determined, so no local model ran there. The steps below follow Perplexity's help pages.

1. Install Portable Computer:

```bash
sudo curl -fsSL https://packages.perplexity.ai/perplexity.gpg -o /usr/share/keyrings/perplexity.gpg
echo "deb [signed-by=/usr/share/keyrings/perplexity.gpg] https://packages.perplexity.ai/deb stable main" | sudo tee /etc/apt/sources.list.d/perplexity.list
sudo apt-get update
sudo apt-get install perplexity
```

2. Open Perplexity, sign in, then in Settings > Local Inference download PPLX 27B or Qwen 27B. Select it under Local in the model menu.
3. Get this repo and run the tests. Tested with Python 3.9 and 3.14. No packages to install.

```bash
git clone https://github.com/spoonie-me/right-number.git
cd right-number
python3 -m unittest discover -s tests
```

4. Settings > MCP servers > Add server > Local (stdio). Name: `right-number`. Command: `/usr/bin/python3`. Argument: the full path to `server.py`. To use your own folder, set `RIGHT_NUMBER_DIR` to its full path.
5. Skill: upload `skill/right-number/SKILL.md` if your app has a Skills page (Perplexity's help pages do not describe one).

## Try it without Portable Computer

On Windows use `python` in place of `python3`.

```bash
python3 tools/smoke_test.py
```

The sample is made up, with two planted mistakes. With the links typed in the script you should see 1 `SAME AS THE CELL`, 2 `DIFFERENT FROM THE CELL` (the planted ones), 2 `CHECK BY HAND` (a sentence with two numbers) and 1 `NOT LINKED` (a year).

## Run

Ask: `Use only the Right Number tools to check the numbers in sample-report.md. Report each result exactly as the tool returns it. Do not search the web and do not change or upgrade any result.`

What a model links differs between runs and models.

## How it works

- Code reads plain digit numbers in the running text and in Markdown tables. Lines with digits it could not fully read are listed in the report. A number the model skips shows as `NOT SUBMITTED`.
- The model sends only an operation and cell ids.
- `SAME AS THE CELL` or `DIFFERENT FROM THE CELL` is given only when the sentence is made of the row name and the column name, each written exactly and in order, the unit from the column header right after the number, and a few filler words (the, a, an, in, of, for, at, was, were, is, are, group). It must sit on one line, the cell must be one plain number, and no other table row may have the same name.
- Everything else with a valid link is `CHECK BY HAND`, with the cell shown next to the sentence. Calculations are always `CHECK BY HAND`.
- On real documents, expect mostly `CHECK BY HAND`. The value is that each number sits next to the cell it may come from.

## What it cannot do

- It does not know if the table is right, or if a claim is true.
- `DIFFERENT FROM THE CELL` can mean the model or the word check picked the wrong cell, or the sentence means something else (another time point, subgroup or unit). `SAME AS THE CELL` can be wrong for the same reasons. Read every row.
- It does not understand the sentence. It also ignores the lines around it: a heading or the next sentence can change the meaning ("This is false.", "Women only").
- Numbers written as words are listed, not checked. So are numbers read as part of a table name, such as "week 12".
- Numbers inside tables are not checked against each other.
- Markdown tables only. No PDF, images or charts. Files up to 200 KB. Up to 60 numbers per file.
- Numbers joined to letters or by `/` (B12, 40mg, 5/10) are not checked. In a range such as 5-10, only the first number may be read. Tables need outer pipes.

## What leaves the machine

The tool makes no network calls. It does not control what Portable Computer itself sends. Keep the local model selected and decline cloud steps. Local MCP servers run outside Portable Computer's sandbox. This one reads `.txt` and `.md` files directly inside its folder, and writes only to `out/` there.

Built with AI coding help. Apache 2.0.
