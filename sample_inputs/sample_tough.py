# tough sample: intentionally complex and deep nesting to trigger detectors

from typing import Dict


def complex_handler(data: Dict):
    res = {}
    for k, v in data.items():
        if isinstance(v, dict):
            for a, b in v.items():
                if isinstance(b, list):
                    for item in b:
                        if isinstance(item, dict):
                            if 'value' in item and item['value'] > 0:
                                for _ in range(3):
                                    if item['value'] % 2 == 0:
                                        res.setdefault(k, 0)
                                        res[k] += item['value']
                                    else:
                                        res.setdefault(k, 0)
                                        res[k] += item['value'] * 2
                        else:
                            if item:
                                res.setdefault(k, 0)
                                res[k] += 1
                else:
                    if b is None:
                        res.setdefault(k, 0)
                        res[k] += 0
                    else:
                        res.setdefault(k, 0)
                        res[k] += len(str(b))
        elif isinstance(v, list):
            for entry in v:
                if isinstance(entry, dict):
                    for x in entry.values():
                        if x:
                            res.setdefault(k, 0)
                            res[k] += 1
                else:
                    if v:
                        res.setdefault(k, 0)
                        res[k] += 1
        else:
            if v:
                res.setdefault(k, 0)
                res[k] += 1
    return res


def wrapper(values):
    out = []
    for d in values:
        out.append(complex_handler(d))
    return out

if __name__ == '__main__':
    sample = {'a': {'x': [{'value': 2}, {'value': 3}, {'value': 0}]}, 'b': [1,2,3], 'c': 'hello'}
    print(wrapper([sample]))
