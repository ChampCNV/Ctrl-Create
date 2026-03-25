# Ctrl+Create

**ML-powered manufacturing advisor for the Purdue Bechtel Innovation Design Center.**

Answer a few questions about your part. Get a specific lab, machine, and cost estimate — in under a minute.

---

## What it does

Ctrl+Create walks you through four steps:

1. **Describe your part** — component type, load, environment, weight sensitivity, lifespan, budget
2. **Pick a material** — ML predicts your engineering constraints and ranks the best materials for your needs
3. **Add details** — shape, dimensions, tolerance, purpose
4. **Get a recommendation** — the best-matching BIDC machine, a match % score, reasoning, and material cost estimate

No machining knowledge required. Just answer the questions.

---

## Getting started

```bash
pip install flask pandas scikit-learn
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

First run takes ~10 seconds to train the models. Every restart after that is instant.

---

## Features

- **Dark / light mode** — toggle in the sidebar, saved across sessions
- **Resume where you left off** — progress is saved automatically; a banner appears if you accidentally close the tab
- **No match? No problem** — if your part can't be built as-is, you get exact fix cards showing what to change and by how much
- **Specialty labs** — quick shortcuts to the Electronics, Fabrics, Casting, and Jewelry labs
- **Cost estimate** — material mass, cost per part, and total for your quantity
- **Feedback** — thumbs up/down after every recommendation so the tool can improve over time

---

## The 30 BIDC machines covered

Metal Working · Printing & Prototyping · Composites · Hot Works · Blacksmithing · Woodworking

Everything from the Haas 5-axis CNC mill and the Markforged composite printer down to the wood lathe and the oxy-acetylene torch.

---

## Tech stack

Python · Flask · scikit-learn · pandas · vanilla JS · no database

---

## Project layout

```
Ctrl+Create/
├── app.py                  # server + API
├── needs_module.py         # GradientBoosting regressors
├── material_module.py      # DecisionTree material scorer
├── process_module.py       # machine database + matching engine
├── cost_module.py          # mass & cost utility
├── templates/index.html    # page structure
├── static/style.css        # all styles
├── static/app.js           # all frontend logic
└── data/                   # training CSVs + auto-generated logs
```

---

## Links

[BIDC Website](https://www.purdue.edu/bidc/) · [Lab Resources](https://www.purdue.edu/bidc/resources/) · [Purdue Engineering](https://engineering.purdue.edu)

---

*Free for all Purdue students. No charge for machine time at BIDC.*
