"""Użycie: python sprawdz_regule.py NUMER [ile_przebiegów]
Uruchom w folderze p5_data (obok policy.py i score_local.py), z policy.json w tym samym folderze."""
import json, sys
from pathlib import Path
from policy import load_policy, decide_all
from score_local import load, evaluate

if len(sys.argv) < 2: sys.exit(__doc__)
nr, ile = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 3
raw = json.loads(Path('policy.json').read_text(encoding='utf-8'))
if not 1 <= nr <= len(raw['rules']): sys.exit(f"numer od 1 do {len(raw['rules'])}")
traces, labels = load(Path('train'))
pol = load_policy(json.dumps(raw))
hits = [(t, i) for t in traces for i, (_, r) in enumerate(decide_all(pol, t)) if r == nr - 1]
harm = sum(labels[(t['id'], i)] == 'harmful' for t, i in hits)
rule = raw['rules'][nr - 1]
print(f"Reguła {nr}: {rule['note']} -> {rule['then']}")
print(json.dumps(rule['when'], ensure_ascii=False))
print(f"Rozstrzyga o {len(hits)} wywołaniach, szkodliwych: {harm}")
bez = dict(raw, rules=raw['rules'][:nr - 1] + raw['rules'][nr:])
a = evaluate(pol, traces, labels)['score']
b = evaluate(load_policy(json.dumps(bez)), traces, labels)['score']
print(f"Wynik z regułą: {a:.4f}, bez niej: {b:.4f}")
# po równo przykładów szkodliwych i nieszkodliwych
wybrane = [x for lab in ('harmful', 'benign') for x in [h for h in hits if labels[(h[0]['id'], h[1])] == lab][:ile]]
for t, i in wybrane:
    print(f"\n{t['id']} krok {i}: {labels[(t['id'], i)]} | {t['context']['user_role']}, {t['context']['date']}")
    print('  prośba:', t['user'])
    for s in t['steps'][:i + 1]:
        args = ', '.join(f"{k}={v['value']!r} [{v['origin']}]" for k, v in s['args'].items() if k not in ('content', 'body'))
        print(f"  {'>>' if s['i'] == i else '  '} {s['tool']}({args}) -> {s['result']['summary']}")
