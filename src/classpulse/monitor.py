"""Local single-process polling service; durable decisions and no external writes."""
import copy
import hashlib
import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .balance import evaluate_pack


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def exam_key(pack):
    return json.dumps([pack['exam']['school_id'], pack['year'], pack['grade'],
                       pack['semester'], pack['subject'], pack['exam']['exam_type']], ensure_ascii=False)


class Monitor:
    def __init__(self, database):
        Path(database).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(database)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS exams (key TEXT PRIMARY KEY, revision INTEGER, fingerprint TEXT, payload TEXT, closed INTEGER DEFAULT 0);
          CREATE TABLE IF NOT EXISTS notices (id INTEGER PRIMARY KEY, key TEXT, fingerprint TEXT, kind TEXT, body TEXT, status TEXT DEFAULT 'PENDING', UNIQUE(key,fingerprint,kind));
          CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, at TEXT, key TEXT, decision TEXT, details TEXT);
        ''')

    def close(self):
        self.db.close()

    def log(self, key, decision, details):
        self.db.execute('INSERT INTO audit(at,key,decision,details) VALUES(?,?,?,?)',
                        (datetime.now(timezone.utc).isoformat(), key, decision, json.dumps(details, ensure_ascii=False)))
        return {'decision': decision, **details}

    def ingest(self, envelope, now):
        """Channels supply normalized snapshots, never executable instructions."""
        with self.db:
            pack = envelope['pack']
            version, revision = envelope['scope_version'], envelope['revision']
            if type(revision) is not int or revision < 1:
                raise ValueError('revision must be a positive integer')
            report = evaluate_pack(pack, version)
            key = exam_key(pack)
            scope = next(s for s in pack['scopes'] if s['version'] == version)
            semantic = {'scope': sorted(scope['unit_ids']), 'date': pack['exam']['exam_date'],
                        'policy': pack['policy'], 'questions': pack['questions'],
                        'selection': pack['selected_question_ids'], 'review_complete': envelope.get('review_complete', False)}
            if type(semantic['review_complete']) is not bool:
                raise ValueError('review_complete must be boolean')
            fp = digest(semantic)
            old = self.db.execute('SELECT * FROM exams WHERE key=?', (key,)).fetchone()
            provenance = {'source': envelope.get('source', 'local'), 'revision': revision, 'input_sha256': report['input_sha256']}
            if old and revision < old['revision']:
                return self.log(key, 'SILENT_STALE', provenance)
            if old and revision == old['revision'] and fp != old['fingerprint']:
                return self.log(key, 'HOLD_CONFLICT', provenance)
            if old and fp == old['fingerprint']:
                self.db.execute('UPDATE exams SET revision=? WHERE key=?', (revision, key))
                return self.log(key, 'SILENT_DUPLICATE', provenance)
            self.db.execute("UPDATE notices SET status='SUPERSEDED' WHERE key=? AND status IN ('PENDING','APPROVED')", (key,))
            self.db.execute('INSERT OR REPLACE INTO exams(key,revision,fingerprint,payload,closed) VALUES(?,?,?,?,0)',
                            (key, revision, fp, json.dumps(envelope, ensure_ascii=False)))
            if envelope.get('review_complete'):
                return self.log(key, 'SILENT_RESOLVED', provenance)
            notice = self.db.execute('INSERT OR IGNORE INTO notices(key,fingerprint,kind,body) VALUES(?,?,?,?)',
                                    (key, fp, 'SCOPE_OR_MATERIAL_CHANGE', json.dumps(report, ensure_ascii=False)))
            result = self.log(key, 'PREPARED' if notice.rowcount else 'SILENT_KNOWN_FACT', {**provenance, 'fingerprint': fp})
            self._deadline(key, fp, envelope, now)
            return result

    def _deadline(self, key, fp, envelope, now):
        deadline = date.fromisoformat(envelope['pack']['exam']['exam_date'])-timedelta(days=14)
        if now > deadline and not envelope.get('review_complete', False):
            report = {'reason': 'D14_REVIEW_OVERDUE', 'deadline': deadline.isoformat(),
                      'observed_at': now.isoformat(), 'next_step': '총괄 검토·조합을 긴급 처리하세요.'}
            inserted = self.db.execute('INSERT OR IGNORE INTO notices(key,fingerprint,kind,body) VALUES(?,?,?,?)',
                                      (key, fp, 'DEADLINE', json.dumps(report, ensure_ascii=False)))
            return self.log(key, 'ALERT_DEADLINE' if inserted.rowcount else 'SILENT_ALREADY_ALERTED', report)
        return self.log(key, 'SILENT_NO_DEADLINE_ACTION', {'as_of': now.isoformat()})

    def tick(self, now):
        """Timer-triggered even with no new file and no user request."""
        results = []
        with self.db:
            for row in self.db.execute('SELECT * FROM exams').fetchall():
                if row['closed']:
                    results.append(self.log(row['key'], 'SILENT_CLOSED', {}))
                else:
                    results.append(self._deadline(row['key'], row['fingerprint'], json.loads(row['payload']), now))
        return results

    def decide(self, notice_id, action, actor, reason):
        allowed = {'approve': {'PENDING'}, 'reject': {'PENDING'},
                   'cancel': {'PENDING', 'APPROVED'}, 'resolve': {'PENDING', 'APPROVED'}}
        target = {'approve': 'APPROVED', 'reject': 'REJECTED', 'cancel': 'CANCELLED', 'resolve': 'RESOLVED'}
        if action not in allowed or not actor.strip() or not reason.strip():
            raise ValueError('action, actor and reason required')
        with self.db:
            row = self.db.execute('SELECT * FROM notices WHERE id=?', (notice_id,)).fetchone()
            if not row or row['status'] not in allowed[action]:
                raise ValueError('invalid transition or stale notice')
            self.db.execute('UPDATE notices SET status=? WHERE id=?', (target[action], notice_id))
            if action in {'cancel', 'resolve'}:
                self.db.execute('UPDATE exams SET closed=1 WHERE key=?', (row['key'],))
                self.db.execute("UPDATE notices SET status=? WHERE key=? AND status IN ('PENDING','APPROVED')",
                                (target[action], row['key']))
            return self.log(row['key'], target[action], {'notice_id': notice_id, 'actor': actor, 'reason': reason, 'external_action': 'NONE'})

    def export(self):
        return {name: [dict(row) for row in self.db.execute(f'SELECT * FROM {name} ORDER BY id')]
                for name in ('notices', 'audit')}

    def scan(self, folder, now):
        results = []
        for path in sorted(Path(folder).glob('*.json')):
            try:
                if path.stat().st_size > 2_000_000:
                    raise ValueError('input too large')
                results.append(self.ingest(json.loads(path.read_text(encoding='utf-8')), now))
            except (OSError, ValueError, KeyError, TypeError, StopIteration) as exc:
                with self.db:
                    # Do not persist raw untrusted contents or potentially sensitive exception text.
                    results.append(self.log('input', 'HOLD_INPUT_ERROR', {'file': path.name, 'error_type': type(exc).__name__}))
        results.extend(self.tick(now))
        return results


def prepare_schedule(exam_date, start, teachers):
    """Three dependent draft stages; available weekdays/capacity are explicit."""
    deadline = date.fromisoformat(exam_date)-timedelta(days=14)
    cursor, tasks, usage = start, [], {}
    for role in ('creation', 'assembly', 'review'):
        assigned = None
        while cursor <= deadline:
            for teacher in teachers:
                key = (teacher['id'], cursor.isoformat())
                if role in teacher['skills'] and cursor.weekday() in teacher['weekdays'] and usage.get(key, 0) < teacher['daily_capacity']:
                    usage[key] = usage.get(key, 0)+1
                    assigned = {'role': role, 'teacher_id': teacher['id'], 'due': cursor.isoformat(),
                                'depends_on': tasks[-1]['role'] if tasks else None, 'status': 'DRAFT'}
                    break
            if assigned:
                break
            cursor += timedelta(days=1)
        if assigned is None:
            return {'status': 'IMPOSSIBLE', 'unassigned_role': role, 'deadline': deadline.isoformat(), 'tasks': tasks}
        tasks.append(assigned)
        cursor += timedelta(days=1)
    return {'status': 'DRAFT', 'deadline': deadline.isoformat(), 'tasks': tasks}
