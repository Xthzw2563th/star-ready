# Examples

## Audit the repo you are standing in

```bash
star-ready audit
```

## Audit another folder and gate CI on the score

```bash
star-ready audit ~/code/my-project --min-score 80
echo $?   # 0 = star-ready enough, 1 = below the bar
```

## Machine-readable output for scripts and dashboards

```bash
star-ready audit . --json | python3 -c \
  "import json,sys; d=json.load(sys.stdin); print(d['score'], d['grade'])"
```

## Preview, then generate, the missing community files

```bash
star-ready fix . --dry-run   # see what would be created
star-ready fix .             # create them (never overwrites)
star-ready audit .           # watch the score jump
```

## Show off your score

```bash
star-ready badge .   # paste the output at the top of your README
```
