#!/usr/bin/env python3
"""Summarize recorded F09 periodic checks; no assumptions about user populations."""
import argparse
import collections
import re
import statistics
from pathlib import Path

PATTERN = re.compile(
    r'\bperiódica (MATCH|MISMATCH|ERROR)/(MATCH|MISMATCH|ERROR)/'
    r'(MATCH|MISMATCH|ERROR) (\d+)us\b'
)


def summarize(path):
    records = []
    for line in path.read_text(encoding='utf-8').splitlines():
        if ' F09 ' not in line or ' periódica ' not in line:
            continue
        match = PATTERN.search(line)
        if not match:
            raise ValueError('Registro periódico no reconocido: ' + line)
        records.append((*match.group(1, 2, 3), int(match.group(4))))
    if not records:
        raise ValueError('No hay comprobaciones periódicas reconocidas')
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('log', type=Path)
    args = parser.parse_args()
    rows = summarize(args.log)
    print(f'Comprobaciones periódicas: {len(rows)}')
    for index, label in enumerate(('función', 'segmento', 'referencias')):
        counts = collections.Counter(row[index] for row in rows)
        print(f'{label}: MATCH={counts["MATCH"]} MISMATCH={counts["MISMATCH"]} ERROR={counts["ERROR"]}')
    durations = [row[3] for row in rows]
    print(f'Duración conjunta (µs): mínimo={min(durations)} mediana={statistics.median(durations):g} máximo={max(durations)}')
    print('Muestras de una sesión; no estiman una tasa por usuario ni detectan falsos negativos.')


if __name__ == '__main__':
    main()
