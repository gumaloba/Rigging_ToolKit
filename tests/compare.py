"""Compare scenario results from two Maya versions. Exit 1 on differences."""
from __future__ import print_function

import io
import json
import sys


def load(path):
    with io.open(path, encoding='utf-8') as handle:
        data = json.load(handle)
    return {k: (v['status'], v['findings']) for k, v in data.items()}


a, b = load(sys.argv[1]), load(sys.argv[2])
diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
print('Parity: %d scenarios, %d differences %s' % (len(set(a) | set(b)),
                                                   len(diff), diff or ''))
sys.exit(1 if diff or not a else 0)
