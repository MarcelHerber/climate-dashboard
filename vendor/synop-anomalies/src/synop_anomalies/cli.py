from __future__ import annotations
import argparse
import json
import logging
import sys
from datetime import date
from pathlib import Path
from .config import Config
from .pipeline import Monitor

def _write(monitor: Monitor, anomalies, out: str | None, fmt: str, only: bool) -> None:
    if fmt == 'csv':
        df = anomalies[anomalies['is_anomaly']] if only else anomalies
        if out:
            df.to_csv(out, index=False)
        else:
            df.to_csv(sys.stdout, index=False)
        return
    payload = json.dumps(monitor.to_records(anomalies, only_anomalies=only), ensure_ascii=False, indent=2)
    if out:
        Path(out).write_text(payload, encoding='utf-8')
    else:
        print(payload)

def main(argv: list[str] | None=None) -> int:
    parser = argparse.ArgumentParser(prog='synop-anomalies')
    parser.add_argument('--config', help='TOML config file')
    parser.add_argument('--data-dir', help='overrides data_dir')
    parser.add_argument('-v', '--verbose', action='store_true')
    sub = parser.add_subparsers(dest='command', required=True)
    p_ingest = sub.add_parser('ingest', help='fetch and store new DWD SYNOP files')
    p_ingest.add_argument('--max-files', type=int)
    for name in ('anomalies', 'run'):
        p = sub.add_parser(name)
        p.add_argument('--start', type=date.fromisoformat)
        p.add_argument('--end', type=date.fromisoformat)
        p.add_argument('--only-anomalies', action='store_true')
        p.add_argument('--format', choices=('json', 'csv'), default='json')
        p.add_argument('--out')
    p_base = sub.add_parser('baseline', help='precompute baselines for WMO stations')
    p_base.add_argument('wmo', nargs='+')
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    config = Config.from_toml(args.config) if args.config else Config()
    if args.data_dir:
        config.data_dir = Path(args.data_dir)
    monitor = Monitor(config)
    try:
        if args.command == 'ingest':
            res = monitor.ingest(max_files=args.max_files)
            print(json.dumps(res.__dict__, default=str, indent=2))
            return 1 if res.errors and (not res.files_processed) else 0
        if args.command in ('anomalies', 'run'):
            if args.command == 'run':
                monitor.ingest()
            _daily, anomalies, missing = monitor.anomalies(start=args.start, end=args.end)
            if missing:
                logging.info('%d stations without usable baseline', len(missing))
            _write(monitor, anomalies, args.out, args.format, args.only_anomalies)
            return 0
        if args.command == 'baseline':
            baselines, ids, missing = monitor.baselines_for(args.wmo)
            for wmo in args.wmo:
                status = f'ok ({ids[wmo]})' if wmo in baselines else 'no baseline'
                print(f'{wmo}: {status}')
            return 0 if baselines else 1
    finally:
        monitor.close()
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
