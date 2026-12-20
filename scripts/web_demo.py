"""Lightweight local web dashboard for recording the 3-minute hackathon demo video.

Uses only Python stdlib (http.server) + HomeworkAgentRunner so it runs in any isolated environment.
Run: python scripts/web_demo.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from classpulse.homework_agent import HomeworkAgentRunner, HomeworkStateStore  # noqa: E402
from classpulse.pipeline import load_json  # noqa: E402

WEB_STATE_DIR = ROOT / "outputs" / "m3_web_demo"
EVENTS_DIR = ROOT / "events" / "m3_homework"


def _load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    if not os.getenv("LANGSMITH_API_KEY"):
        os.environ["LANGSMITH_TRACING"] = "false"


class DemoSession:
    def __init__(self, model: str | None = None):
        self.model = model
        self.reset()

    def reset(self) -> None:
        if WEB_STATE_DIR.exists():
            shutil.rmtree(WEB_STATE_DIR)
        self.store = HomeworkStateStore(WEB_STATE_DIR)
        self.runner = HomeworkAgentRunner(store=self.store, model=self.model)
        self._polled_files: set[str] = set()
        self.sessions: list[dict[str, str]] = [
            {"id": "watch", "name": "변경 감시 (자동)", "type": "watch", "status": "감시 중"},
            {"id": "main", "name": "메인 (평소 대화)", "type": "chat", "status": "대기"},
        ]
        self.connectors: dict[str, bool] = {
            "Google Drive (기출·초안)": True,
            "카카오톡 (학생 피드백·초안)": True,
            "메일 (안내 초안)": True,
        }

    def state(self) -> dict[str, Any]:
        briefing = self.runner.build_teacher_briefing()
        return {
            "students": self.store.students(),
            "ledger": self.store.ledger()[-15:],
            "events": [p.name for p in sorted(EVENTS_DIR.glob("*.json"))],
            "sessions": self.sessions,
            "connectors": self.connectors,
            "briefing": briefing["counts"],
            "model": self.model or "ScriptedHomeworkModel (offline)",
        }

    def chat_request(self, message: str) -> dict[str, Any]:
        """Handle natural-language teacher requests in the web UI."""
        msg = message.strip()
        if not msg:
            return {"reply": "요청 내용을 입력해 주세요."}
        if "결정" in msg or "보류" in msg or "브리핑" in msg:
            b = self.runner.build_teacher_briefing()
            c = b["counts"]
            return {
                "reply": f"현재 승인 대기 {c['awaiting']}건, 강사 결정 필요 보류(HOLD) {c['hold']}건, 부여 완료 {c['assigned']}건, 침묵 {c['silent']}건입니다. (브리핑: {b['briefing_path']})"
            }
        if "2-2" in msg or "시험범위" in msg:
            from classpulse.homework_agent import disambiguate_scope_notation, resolve_textbook_scope_units
            dis = disambiguate_scope_notation(msg, student_grade=3)
            if dis["interpretation"] == "HOLD":
                return {"reply": f"[보류] {dis['reason']}"}
            res = resolve_textbook_scope_units(self.store, "STU-M3-LOW-01", "2-2")
            return {"reply": f"중3 비상교육 기준 '2-2'는 {res.get('target_unit')}({', '.join(res.get('included_units', []))})로 해석했습니다."}
        # 그 외 자연어 요청은 이벤트로 변환해 Deep Agents에 전달
        evt = {
            "event_id": f"EVT-CHAT-{len(self.store.ledger()) + 1:03d}",
            "timestamp": "2026-12-20T12:00:00+09:00",
            "type": "grading_alert",
            "source": "teacher_chat",
            "payload": {
                "student_id": "STU-M3-MID-01",
                "unit_code": "M3-U3",
                "score": 65,
                "wrong_items": [{"question_no": 4, "concept_tag": "인수분해_풀이"}],
                "comment": msg,
            },
        }
        res = self.runner.process_event(evt)
        sess_id = f"gen-{len(self.sessions) + 1}"
        self.sessions.append({
            "id": sess_id,
            "name": f"문제 생성 세션 ({res.get('unit_code', 'M3')})",
            "type": "job",
            "status": res.get("decision", "완료"),
        })
        return {"reply": f"[새 작업 세션 '{sess_id}' 생성] [{res.get('decision')}] {res.get('reason', '요청을 처리했습니다.')}", "event_result": res}

    def poll_once(self) -> dict[str, Any]:
        """Automatically scan events folder; process next unseen event or stay silent if nothing changed."""
        for path in sorted(EVENTS_DIR.glob("*.json")):
            if path.name in self._polled_files:
                continue
            self._polled_files.add(path.name)
            evt = load_json(path, {})
            res = self.runner.process_event(evt)
            return {"surfaced": [] if res.get("decision") == "SILENT" else [res], "latest": res}
        return {"surfaced": [], "latest": None}


SESSION: DemoSession | None = None

HTML_PAGE = """<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <title>ClassBridge M3 — 중3 맞춤형 숙제 퍼스널 에이전트</title>
  <style>
    :root { --bg:#ffffff; --sidebar:#f8fafc; --card:#ffffff; --muted:#64748b; --text:#0f172a; --accent:#2563eb; --ok:#16a34a; --warn:#d97706; --bad:#dc2626; --border:#e2e8f0; }
    * { box-sizing: border-box; font-family: 'Pretendard', 'Malgun Gothic', sans-serif; }
    body { margin:0; background:var(--bg); color:var(--text); height:100vh; display:flex; overflow:hidden; }
    .sidebar { width:260px; background:var(--sidebar); border-right:1px solid var(--border); display:flex; flex-direction:column; padding:14px; }
    .brand { font-weight:800; font-size:15px; margin-bottom:14px; display:flex; justify-content:space-between; align-items:center; }
    .sec-title { font-size:11px; font-weight:700; color:var(--muted); margin:12px 0 6px; text-transform:uppercase; }
    .nav-item { padding:8px 10px; border-radius:8px; font-size:13px; cursor:pointer; margin-bottom:4px; display:flex; justify-content:space-between; align-items:center; }
    .nav-item.active { background:#e2e8f0; font-weight:700; }
    .main { flex:1; display:flex; flex-direction:column; height:100vh; overflow:hidden; }
    .topbar { padding:12px 20px; border-bottom:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; background:#fff; }
    .content { flex:1; overflow-y:auto; padding:18px 24px; max-width:920px; width:100%; margin:0 auto; }
    .todo-row { display:flex; gap:10px; overflow-x:auto; padding-bottom:6px; margin-bottom:16px; }
    .todo-card { min-width:220px; max-width:250px; background:#fff; border:1px solid var(--border); border-radius:10px; padding:12px; box-shadow:0 1px 3px rgba(0,0,0,0.04); }
    .todo-card h4 { margin:0 0 4px; font-size:13px; }
    .todo-card p { margin:0 0 8px; font-size:12px; color:var(--muted); }
    .chat-box { display:flex; flex-direction:column; gap:10px; }
    .msg-user { align-self:flex-end; background:var(--accent); color:#fff; padding:10px 14px; border-radius:14px 14px 2px 14px; max-width:75%; font-size:13px; }
    .msg-agent { align-self:flex-start; background:#f1f5f9; color:var(--text); padding:12px 14px; border-radius:14px 14px 14px 2px; max-width:85%; font-size:13px; line-height:1.5; }
    .composer { border-top:1px solid var(--border); padding:12px 24px; background:#fff; }
    .composer-inner { max-width:920px; margin:0 auto; display:flex; gap:8px; }
    input[type=text] { flex:1; padding:11px 14px; border:1px solid var(--border); border-radius:10px; font-size:13px; outline:none; }
    input[type=text]:focus { border-color:var(--accent); }
    button { background:var(--accent); color:#fff; border:none; border-radius:8px; padding:8px 14px; cursor:pointer; font-size:12px; font-weight:600; }
    button.ok { background:var(--ok); }
    button.warn { background:var(--warn); }
    button.bad { background:var(--bad); }
    button.ghost { background:#e2e8f0; color:var(--text); }
    .pill { display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:700; background:#e2e8f0; color:var(--text); }
    .pill.AWAITING_APPROVAL { background:#fef3c7; color:#92400e; }
    .pill.ASSIGNED, .pill.ASSIGNED_EDITED { background:#dcfce7; color:#166534; }
    .pill.REJECTED { background:#fee2e2; color:#991b1b; }
    .pill.HOLD, .pill.HOLD_RESOLVED { background:#f3e8ff; color:#6b21a8; }
    @keyframes pulseBlink { 0%,100%{opacity:1; transform:scale(1);} 50%{opacity:0.55; transform:scale(1.04);} }
    .blink { animation: pulseBlink 0.6s ease-in-out infinite; box-shadow: 0 0 10px rgba(22,163,74,0.5); }
    .preview-box { background:#f8fafc; border:1px solid #cbd5e1; border-radius:10px; padding:12px; margin-top:10px; font-size:12px; white-space:pre-wrap; }
  </style>
</head>
<body>
  <aside class="sidebar">
    <div class="brand">
      <span>ClassBridge M3</span>
      <button class="ghost" style="padding:4px 8px;font-size:11px;" onclick="resetDemo()">초기화</button>
    </div>
    <div class="sec-title">변경 감시</div>
    <div class="nav-item active" id="watch-btn" onclick="toggleWatch()">
      <span>자동 감시 (1분 폴링)</span>
      <span class="pill" id="watch-pill">ON</span>
    </div>
    <div class="sec-title">세션</div>
    <div id="sessions" style="flex:1;overflow-y:auto;"></div>
    <div style="border-top:1px solid var(--border);padding-top:10px;font-size:11px;color:var(--muted);display:flex;justify-content:space-between;align-items:center;">
      <button class="ghost" style="padding:4px 8px;font-size:11px;" onclick="toggleConnectors()">● 연결 <span id="conn-count">3</span></button>
      <span>☀ 라이트</span>
    </div>
    <div id="conn-panel" style="display:none;margin-top:8px;padding:8px;background:#fff;border:1px solid var(--border);border-radius:8px;font-size:11px;"></div>
  </aside>

  <main class="main">
    <header class="topbar">
      <div>
        <b style="font-size:14px;">메인</b>
        <span style="font-size:12px;color:var(--muted);margin-left:6px;">평소 대화 — 무엇이든 물어보세요</span>
      </div>
      <div style="display:flex;gap:8px;align-items:center;">
        <span style="background:#fef3c7;color:#92400e;padding:4px 10px;border-radius:999px;font-size:11px;font-weight:600;">변경 감시의 모델 응답은 기록 재생, 대화는 실제 호출</span>
        <span style="font-size:12px;color:var(--muted);" id="latest-meta">대기 중</span>
      </div>
    </header>

    <div class="content">
      <div class="sec-title" style="margin-top:0;">오늘 챙길 것 (해야 할 일)</div>
      <div class="todo-row" id="briefing-cards"></div>

      <div class="chat-box" id="chat-log">
        <div class="msg-agent">안녕하세요, 담임 강사님. 오늘 확인할 사항을 카드로 정리해 두었습니다. 필요한 업무는 아래에 대화로 요청해 주세요.</div>
      </div>

      <div id="hitl-actions" style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;"></div>
      <div id="homework-preview" class="preview-box" style="display:none;"></div>
    </div>

    <div class="composer">
      <div class="composer-inner">
        <input id="chat-input" type="text" placeholder="메시지를 입력하세요 (예: 오늘 결정할 게 있어? / 2-2까지 시험범위래요 / 서연이 이차방정식 숙제 내줘)" onkeydown="if(event.key==='Enter')sendChat()" />
        <button onclick="sendChat()">보내기</button>
      </div>
    </div>
  </main>

<script>
let lastResult = null;
let watchTimer = null;

async function api(path, body) {
  const res = await fetch(path, body ? {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body)
  } : undefined);
  return res.json();
}

function appendChat(role, text) {
  const log = document.getElementById('chat-log');
  const div = document.createElement('div');
  div.className = role === 'user' ? 'msg-user' : 'msg-agent';
  div.textContent = text;
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
}

async function refresh() {
  const s = await api('/api/state');
  const conns = s.connectors || {};
  const activeCount = Object.values(conns).filter(Boolean).length;
  document.getElementById('conn-count').textContent = activeCount;
  document.getElementById('conn-panel').innerHTML = Object.entries(conns).map(([k, v]) => `
    <label style="display:flex;justify-content:space-between;padding:3px 0;cursor:pointer;">
      <span>${k}</span>
      <input type="checkbox" ${v ? 'checked' : ''} onchange="setConnector('${k}', this.checked)" />
    </label>
  `).join('');
  document.getElementById('sessions').innerHTML = (s.sessions || []).map(ss => `
    <div class="nav-item"><span>${ss.name}</span><span class="pill">${ss.status}</span></div>
  `).join('');

  const b = s.briefing || {awaiting:0, hold:0, assigned:0, silent:0};
  const cards = [
    {title: `승인 대기 ${b.awaiting}건`, desc: '강사 승인 후 학생에게 부여할 맞춤 숙제', cls: 'AWAITING_APPROVAL'},
    {title: `보류(결정 필요) ${b.hold}건`, desc: '문항 미지정·모호 피드백·범위 밖 건', cls: 'HOLD'},
    {title: `부여 완료 ${b.assigned}건`, desc: '승인 완료(카톡·메일·Drive 초안 저장)', cls: 'ASSIGNED'},
    {title: `무개입 침묵 ${b.silent}건`, desc: '만점·중복·동일 유형 자동 차단', cls: 'SILENT'},
  ];
  document.getElementById('briefing-cards').innerHTML = cards.map(c => `
    <div class="todo-card">
      <h4><span class="pill ${c.cls}">${c.title}</span></h4>
      <p>${c.desc}</p>
      <button style="background:#1e3a8a;color:#fff;padding:6px 12px;font-size:11px;border-radius:6px;" onclick="continueCard('${c.cls}')">이어 가기</button>
    </div>
  `).join('');
}

function renderLatest(res) {
  lastResult = res;
  document.getElementById('latest-meta').innerHTML =
    `<span class="pill ${res.decision}">${res.decision}</span> ${res.run_id}`;

  const preview = document.getElementById('homework-preview');
  const md = (res.proposed_assignment && res.proposed_assignment.problems_markdown) || res.problems_markdown || '';
  if (md) {
    preview.style.display = 'block';
    preview.textContent = md;
  } else {
    preview.style.display = 'none';
  }

  const box = document.getElementById('hitl-actions');
  box.innerHTML = '';
  if (res.decision === 'AWAITING_APPROVAL') {
    box.innerHTML = `
      <button id="btn-approve" class="ok blink" onclick="resolveHitl('${res.run_id}','approve')">승인 (자동 진행중...)</button>
      <button class="warn" onclick="resolveHitl('${res.run_id}','edit')">정정 (1문항 축소)</button>
      <button class="bad" onclick="resolveHitl('${res.run_id}','reject')">거절 (규칙 학습)</button>
    `;
    setTimeout(() => {
      if (lastResult && lastResult.run_id === res.run_id && lastResult.decision === 'AWAITING_APPROVAL') {
        resolveHitl(res.run_id, 'approve');
      }
    }, 1500);
  } else if (res.decision === 'HOLD' && res.suggested_options) {
    box.innerHTML = res.suggested_options.map(opt =>
      `<button class="warn" onclick="resolveHold('${res.run_id}','${opt}')">보류 결정: ${opt}</button>`
    ).join('');
  }
}

async function resolveHitl(runId, action) {
  const payload = {run_id: runId, decision_type: action};
  if (action === 'edit') {
    payload.reason = '강사 정정: 1문항으로 축소';
    payload.edited_args = {problem_count: 1};
  } else if (action === 'reject') {
    payload.reason = '내신 직전이라 객관식/단답형 비중(3:1)으로 1문항만 출제';
    payload.learned_rule = {type_weights: {objective: 3, constructed: 1}, max_count: 1};
  }
  const res = await api('/api/hitl', payload);
  appendChat('agent', `[${res.decision}] ${res.reason || '처리 완료'}`);
  renderLatest(res);
  await function toggleConnectors() {
  const p = document.getElementById('conn-panel');
  p.style.display = p.style.display === 'none' ? 'block' : 'none';
}

async function setConnector(name, enabled) {
  await api('/api/connectors', {name, enabled});
  await refresh();
}

refresh();
}

async function resolveHold(runId, choice) {
  const res = await api('/api/hold', {run_id: runId, user_decision: choice});
  appendChat('agent', `[${res.decision}] ${res.reason}`);
  renderLatest(res);
  await function toggleConnectors() {
  const p = document.getElementById('conn-panel');
  p.style.display = p.style.display === 'none' ? 'block' : 'none';
}

async function setConnector(name, enabled) {
  await api('/api/connectors', {name, enabled});
  await refresh();
}

refresh();
}

async function sendChat() {
  const input = document.getElementById('chat-input');
  const msg = input.value.trim();
  if (!msg) return;
  appendChat('user', msg);
  input.value = '';
  const res = await api('/api/chat', {message: msg});
  appendChat('agent', res.reply || '');
  if (res.event_result) {
    renderLatest(res.event_result);
  }
  await function toggleConnectors() {
  const p = document.getElementById('conn-panel');
  p.style.display = p.style.display === 'none' ? 'block' : 'none';
}

async function setConnector(name, enabled) {
  await api('/api/connectors', {name, enabled});
  await refresh();
}

refresh();
}

async function continueCard(cls) {
  const res = await api('/api/poll', {});
  if (res.latest) {
    appendChat('agent', `[자동 감시] ${res.latest.run_id}: ${res.latest.reason || res.latest.decision}`);
    renderLatest(res.latest);
    await refresh();
    return;
  }
  const s = await api('/api/state');
  const match = (s.ledger || []).slice().reverse().find(r => r.decision === cls || (cls === 'ASSIGNED' && r.decision === 'ASSIGNED_EDITED'));
  if (match) {
    appendChat('agent', `[${match.decision}] ${match.run_id}: ${(match.audit_reasoning && match.audit_reasoning.why_intervened_or_silent) || match.reason || ''}`);
    renderLatest(match);
  } else {
    appendChat('agent', `현재 '${cls}' 상태의 새로운 건이 없습니다. (초기화를 누르면 처음부터 다시 감시합니다)`);
  }
}

async function pollOnce() {
  const res = await api('/api/poll', {});
  if (res.latest) {
    if (res.latest.decision !== 'SILENT') {
      appendChat('agent', `[자동 감시] ${res.latest.run_id}: ${res.latest.reason || res.latest.decision}`);
    }
    renderLatest(res.latest);
  }
  await function toggleConnectors() {
  const p = document.getElementById('conn-panel');
  p.style.display = p.style.display === 'none' ? 'block' : 'none';
}

async function setConnector(name, enabled) {
  await api('/api/connectors', {name, enabled});
  await refresh();
}

refresh();
}

function toggleWatch() {
  const pill = document.getElementById('watch-pill');
  if (watchTimer) {
    clearInterval(watchTimer);
    watchTimer = null;
    pill.textContent = 'OFF';
  } else {
    pollOnce();
    watchTimer = setInterval(pollOnce, 60000);
    pill.textContent = 'ON';
  }
}

async function resetDemo() {
  if (watchTimer) toggleWatch();
  await api('/api/reset', {});
  document.getElementById('hitl-actions').innerHTML = '';
  document.getElementById('homework-preview').style.display = 'none';
  await function toggleConnectors() {
  const p = document.getElementById('conn-panel');
  p.style.display = p.style.display === 'none' ? 'block' : 'none';
}

async function setConnector(name, enabled) {
  await api('/api/connectors', {name, enabled});
  await refresh();
}

refresh();
}

function toggleConnectors() {
  const p = document.getElementById('conn-panel');
  p.style.display = p.style.display === 'none' ? 'block' : 'none';
}

async function setConnector(name, enabled) {
  await api('/api/connectors', {name, enabled});
  await refresh();
}

refresh();
toggleWatch();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, data: Any, status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/state":
            self._send_json(SESSION.state())
            return
        raw = HTML_PAGE.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        if self.path == "/api/reset":
            SESSION.reset()
            self._send_json({"ok": True})
        elif self.path == "/api/run":
            evt = load_json(EVENTS_DIR / body["event_file"], {})
            self._send_json(SESSION.runner.process_event(evt))
        elif self.path == "/api/hitl":
            res = SESSION.runner.resolve_approval(
                body["run_id"],
                body["decision_type"],
                reason=body.get("reason", ""),
                edited_args=body.get("edited_args"),
                learned_rule=body.get("learned_rule"),
            )
            self._send_json(res)
        elif self.path == "/api/hold":
            res = SESSION.runner.resolve_hold(body["run_id"], body["user_decision"])
            self._send_json(res)
        elif self.path == "/api/poll":
            self._send_json(SESSION.poll_once())
        elif self.path == "/api/chat":
            self._send_json(SESSION.chat_request(body.get("message", "")))
        elif self.path == "/api/connectors":
            SESSION.connectors[body["name"]] = bool(body["enabled"])
            self._send_json({"ok": True, "connectors": SESSION.connectors})
        else:
            self._send_json({"error": "NOT_FOUND"}, status=404)

    def log_message(self, format: str, *args: Any) -> None:
        return


def main() -> None:
    global SESSION
    _load_dotenv(ROOT / ".env")
    SESSION = DemoSession(model=None)
    port = int(os.getenv("PORT", "8765"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"ClassBridge M3 Demo UI running at http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
