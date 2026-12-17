import csv
import sys
from backend.service import SearchService

if __name__ == '__main__':
    rows = SearchService().report['rows']
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['mask', 'lower', 'lemma', 'stop', 'words', 'ndcg5', 'mrr5', 'recall5'])
    for mask, *scores in rows:
        writer.writerow([mask, *(int(bool(mask & bit)) for bit in (1, 2, 4, 8)), *scores])
    for bit, label in zip((1, 2, 4, 8), ('lower', 'lemma', 'stop', 'words')):
        effect = sum(rows[i + bit][1] - rows[i][1] for i in range(16) if not i & bit) / 8
        print(label, round(effect, 5), file=sys.stderr)
