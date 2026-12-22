# star-ready

[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-blue)](https://github.com/Xthzw2563th/star-ready/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![Star-Ready Score](https://img.shields.io/badge/star--ready-100%2F100-brightgreen)](https://github.com/Xthzw2563th/star-ready)

**Make any GitHub repo star-ready in 60 seconds.**

Great code with a weak README gets ignored. `star-ready` audits your repo
folder the way a first-time visitor sees it, scores its launch presentation
from 0 to 100, tells you exactly what to fix first — and generates the
missing community and launch files for you. Zero dependencies, pure
Python 3.10+, works fully offline.

![star-ready audit demo](assets/demo.svg)

## Why developers star repos

People star what they understand in ten seconds and trust in thirty. That
means a clear title and one-line pitch, a demo they can see, an install
command they can copy, tests and CI that prove it works, and a license
that says "yes, you may use this." `star-ready` turns that checklist into
a weighted score with a prioritized fix list, so you spend your next hour
on the change that moves the needle most — not on guesswork.

## Install

```bash
pip install git+https://github.com/Xthzw2563th/star-ready.git
```

Or run it without installing, from a clone:

```bash
git clone https://github.com/Xthzw2563th/star-ready.git
cd star-ready
PYTHONPATH=src python3 -m star_ready audit /path/to/your/repo
```

## Usage

```bash
star-ready audit [path]              # score a repo (default: current folder)
star-ready audit . --json            # machine-readable report
star-ready audit . --min-score 80    # exit 1 below 80 — perfect for CI
star-ready audit . --no-color        # plain output (auto-off when piped)
star-ready fix [path]                # generate missing community/launch files
star-ready fix . --dry-run           # preview first, write nothing
star-ready badge [path]              # shields.io badge snippet with your score
```

### Example output

Real output from auditing a bare-bones repo (two files, five-word README):

```text
⭐ star-ready audit — my-thing
   Score: 18/100  (grade F)   ████░░░░░░░░░░░░░░░░

Category breakdown
  README & pitch     ████████░░░░░░░░░░░░ 14/34 (41%)
  Getting started    ░░░░░░░░░░░░░░░░░░░░ 0/22 (0%)
  Trust & polish     ░░░░░░░░░░░░░░░░░░░░ 0/24 (0%)
  Community          ░░░░░░░░░░░░░░░░░░░░ 0/14 (0%)
  Discoverability    ███████████████░░░░░ 4/6 (75%)

Fix these first (impact ÷ effort)
  1. [+7 pts · low effort] Add an Install section with a copy-pasteable command.
  2. [+7 pts · low effort] Add a Usage or Quickstart section showing the first successful run.
  3. [+6 pts · low effort] Add a LICENSE file (MIT is the default choice for star-friendly projects).
  4. [+6 pts · low effort] Put a one-sentence pitch directly under the title: what it does and for whom.
  5. [+5 pts · low effort] Include at least one fenced code block with a real example.
  6. [+9 pts · medium effort] Add a screenshot, GIF, demo video, or live-demo link near the top of the README.
  ...
```

Then one command fixes the paperwork:

```bash
$ star-ready fix .
  created  CONTRIBUTING.md
  created  CODE_OF_CONDUCT.md
  created  .github/ISSUE_TEMPLATE/bug_report.md
  created  .github/ISSUE_TEMPLATE/feature_request.md
  created  .github/pull_request_template.md
  created  LAUNCH.md
```

`LAUNCH.md` includes a launch checklist plus ready-to-post drafts for X,
Reddit, and Hacker News, filled in from your README title and tagline.
`fix` never overwrites an existing file.

## How the score works

| Category | Points | What is checked |
| --- | ---: | --- |
| README & pitch | 34 | README exists, real substance (3k+ chars), H1 title, one-line tagline, demo media |
| Getting started | 22 | Install instructions, usage/quickstart, code examples, examples folder |
| Trust & polish | 24 | Badges, license, CI workflows, tests, changelog, .gitignore |
| Community | 14 | Contributing guide, code of conduct, issue templates, PR template |
| Discoverability | 6 | Searchable heading keywords, detectable stack for topic suggestions |
| **Total** | **100** | Grades: A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 60, F < 60 |

The report also suggests a repo **description** (from your tagline),
**keywords** (from your headings), and **topics** (from your detected
stack — pyproject, package.json, go.mod, Cargo.toml, and friends), because
discoverability is half the battle.

## Use it in CI

Keep your launch presentation from rotting:

```yaml
- name: Stay star-ready
  run: |
    pip install git+https://github.com/Xthzw2563th/star-ready.git
    star-ready audit . --min-score 85
```

This repo dogfoods itself: CI runs the test suite on Python 3.10–3.12 and
then audits this very folder.

## Limitations

- It audits **presentation**, not code quality, security, or whether the
  idea itself deserves stars. A 100/100 repo can still flop; a brilliant
  tool with a 40/100 README is exactly who this helps.
- Checks are heuristic and local: it cannot see your GitHub repo
  description, topics, or social preview image — it suggests values for
  them instead.
- It never touches the network, never posts anything, and `fix` only
  creates new files; it will not edit your README for you.

## ملخص بالعربية

`star-ready` أداة سطر أوامر بلغة بايثون وبدون أي مكتبات خارجية، تفحص
مجلد مشروعك على GitHub وتعطيه درجة من 100 حسب جاهزيته للانطلاق وجذب
النجوم: جودة ملف README، وضوح العنوان والوصف، وجود صورة أو فيديو
توضيحي، تعليمات التثبيت والاستخدام، الترخيص، الاختبارات، وملفات
المجتمع. كما تقترح وصفًا ووسومًا للمستودع، وأمر `fix` يولّد الملفات
الناقصة مع خطة إطلاق ومنشورات جاهزة، دون الكتابة فوق أي ملف موجود.

## Contributing

Issues and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
Please keep the zero-dependency promise: standard library only.

## License

[MIT](LICENSE) © 2026 Xthzw2563th
