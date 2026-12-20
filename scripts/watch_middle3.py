"""Poll local channel snapshots and persist an internal notification inbox."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
import time
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from classpulse.monitor import Monitor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inbox', type=Path, default=ROOT/'data/inbox')
    parser.add_argument('--database', type=Path, default=ROOT/'outputs/monitor/state.sqlite3')
    parser.add_argument('--interval', type=float, default=10)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    if args.interval < 0.1:
        parser.error('interval must be at least 0.1 seconds')
    args.inbox.mkdir(parents=True, exist_ok=True)
    monitor = Monitor(args.database)
    try:
        while True:
            results = monitor.scan(args.inbox, datetime.now(ZoneInfo('Asia/Seoul')).date())
            for result in results:
                if not result['decision'].startswith('SILENT'):
                    print(json.dumps(result, ensure_ascii=False), flush=True)
            if args.once:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        pass
    finally:
        monitor.close()


if __name__ == '__main__':
    main()
