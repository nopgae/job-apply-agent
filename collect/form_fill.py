#!/usr/bin/env python3
"""회사 채용 페이지 지원서를 Aside로 채운다. 기본은 채우고 확인만 한다. --submit일 때만 확인이 모두 맞으면 제출한다.

  python3 collect/form_fill.py out/forms/<공고>.json            # 채우고 확인 (제출 안 함)
  python3 collect/form_fill.py out/forms/<공고>.json --submit   # 리더 APPROVED 뒤에만

명세(JSON): {"url": ..., "title": ..., "steps": [...], "unchecked": [css...], "submit": css}
  {"fill": css, "value": "..."}       값 "@phone"은 지원서_작성_템플릿.md의 번호로 바꾼다
  {"file": css, "path": "/abs.pdf"}   Aside는 세션 폴더 밖 경로를 막으므로 파일 내용을 스크립트에 넣는다
  {"label": "라벨 글자"}               라디오·체크박스를 라벨로 누른다 (Aside는 getByLabel을 지원하지 않음)
  {"check": css}
  {"combo": "칸 라벨 글자", "text": "고를 항목"}   role=combobox 드롭다운
"""
from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PHONE_SRC = Path.home() / "work/resume/지원서_작성_템플릿.md"
J = lambda v: json.dumps(v, ensure_ascii=False)


def phone() -> str:
    m = re.search(r"010-\d{4}-\d{4}", PHONE_SRC.read_text(encoding="utf-8"))
    assert m, "지원서_작성_템플릿.md에 전화번호 없음"
    return m.group(0)


def build(spec: dict, submit: bool, ph: str) -> str:
    js = [f"const pg = await openTab({J(spec['url'])});", "await pg.waitForTimeout(3000);", "const R = {};"]
    for i, s in enumerate(spec["steps"]):
        if "fill" in s:
            v = ph if s["value"] == "@phone" else s["value"]
            js += [f"await pg.locator({J(s['fill'])}).fill({J(v)});",
                   f"R[{i}] = (await pg.evaluate(s => document.querySelector(s).value, {J(s['fill'])})) === {J(v)};"]
        elif "file" in s:  # Aside setInputFiles는 배열만 받음(객체 하나면 dn.map 오류, 12/15)
            p = Path(s["path"])
            b64 = base64.b64encode(p.read_bytes()).decode()
            js += [f"await pg.locator({J(s['file'])}).setInputFiles([{{ name: {J(p.name)}, mimeType: 'application/pdf', buffer: Buffer.from('{b64}', 'base64') }}]);",
                   f"R[{i}] = (await pg.evaluate(s => document.querySelector(s).files[0]?.name, {J(s['file'])})) === {J(p.name)};"]
        elif "label" in s:
            js += [f"await pg.evaluate(t => {{ const n = [...document.querySelectorAll('label')].find(e => e.textContent.trim() === t); if (n) n.setAttribute('data-ff', 'lab{i}'); }}, {J(s['label'])});",
                   f"await pg.locator('[data-ff=\"lab{i}\"]').click();",
                   f"R[{i}] = await pg.evaluate(() => {{ const l = document.querySelector('[data-ff=\"lab{i}\"]'); const e = l.control || document.getElementById(l.htmlFor); return !!e && e.checked; }});"]
        elif "check" in s:
            js += [f"await pg.locator({J(s['check'])}).first().check();",
                   f"R[{i}] = await pg.evaluate(s => document.querySelector(s).checked, {J(s['check'])});"]
        elif "combo" in s:
            js += [f"await pg.evaluate(t => {{ const l = [...document.querySelectorAll('label')].find(e => e.textContent.trim() === t); document.getElementById(l.htmlFor).setAttribute('data-ff', 'combo{i}'); }}, {J(s['combo'])});",
                   f"await pg.locator('[data-ff=\"combo{i}\"]').click();", "await pg.waitForTimeout(500);",
                   f"await pg.evaluate(t => {{ const o = [...document.querySelectorAll('[role=option]')].find(e => e.textContent.trim() === t); if (o) o.setAttribute('data-ff', 'opt'); }}, {J(s['text'])});",
                   "await pg.locator('[data-ff=\"opt\"]').click();", "await pg.evaluate(() => document.querySelector('[data-ff=\"opt\"]')?.removeAttribute('data-ff'));",
                   f"R[{i}] = (await pg.evaluate(() => document.querySelector('[data-ff=\"combo{i}\"]').innerText.trim())) === {J(s['text'])};"]
        else:
            raise ValueError(f"모르는 단계: {s}")
    js += ["await pg.waitForTimeout(800);",
           f"R.unchecked = await pg.evaluate(a => a.every(s => {{ const e = document.querySelector(s); return !!e && !e.checked; }}), {J(spec.get('unchecked', []))});",
           # 실제 사례(채용 사이트 B): 제출 버튼은 필수 칸이 다 차야 켜짐 — 꺼져 있으면 클릭이 "not found"로 끝났음. 켜졌는지 확인하고, 아니면 빈 필수 칸 이름만(값 없이) 출력
           # 칸을 벗어난 것처럼 알려 검증 문구가 뜨게 함(React onBlur = focusout)
           "await pg.evaluate(() => document.querySelectorAll('input,textarea').forEach(e => e.dispatchEvent(new FocusEvent('focusout', { bubbles: true }))));",
           # 첨부는 올리기가 끝나야 버튼이 켜질 수 있어 15초까지 기다림(실제 사례(채용 사이트 B): 칸은 다 맞는데 버튼만 꺼짐)
           # 제출 버튼: submit_text가 있으면 그 글자의 버튼(실제 사례(채용 사이트 B): 칸이 다 차면 type이 submit→button으로 바뀌고 켜짐), 없으면 CSS
           f"R.submit = false; for (let t = 0; t < 30 && !R.submit; t++) {{ R.submit = await pg.evaluate(([s, txt]) => {{ document.querySelector('[data-ff=submit]')?.removeAttribute('data-ff'); const b = txt ? [...document.querySelectorAll('button')].filter(e => e.innerText.trim() === txt).pop() : document.querySelector(s); if (!b) return false; b.setAttribute('data-ff', 'submit'); return !b.disabled && b.getAttribute('aria-disabled') !== 'true'; }}, [{J(spec['submit'])}, {J(spec.get('submit_text', ''))}]); if (!R.submit) await pg.waitForTimeout(500); }}",
           "if (!R.submit) console.log('ALERTS', JSON.stringify(await pg.evaluate(() => [...document.querySelectorAll('[role=alert],[aria-live],[class*=rror],[class*=nvalid],[class*=helper]')].map(e => e.innerText.trim()).filter(t => t && t.length < 80).slice(0, 12))), 'FILES', JSON.stringify(await pg.evaluate(() => [...document.querySelectorAll('input[type=file]')].map(e => e.files.length))));",
           "if (!R.submit) console.log('FORMTEXT', (await pg.evaluate(() => (document.querySelector('form') || document.body).innerText.replace(/\\s+/g, ' ').slice(0, 1500))));",
           "if (!R.submit) console.log('INVALID', JSON.stringify(await pg.evaluate(() => [...document.querySelectorAll('input,textarea,select,[role=combobox]')].filter(e => e.matches(':invalid') || e.getAttribute('aria-invalid') === 'true' || (e.required && !e.value && e.type !== 'file')).map(e => e.id || e.name || e.getAttribute('placeholder') || e.type))));",
           "const ok = Object.values(R).every(Boolean);", "console.log('RESULT', JSON.stringify(R));", "console.log('CHECK', ok);"]
    if submit:
        js += ["if (ok) {", "  await pg.locator('[data-ff=submit]').click();", "  await pg.waitForTimeout(6000);",
               "  console.log('AFTER', pg.url(), '|', (await pg.evaluate(() => document.body.innerText)).replace(/\\s+/g, ' ').slice(0, 300));",
               "} else console.log('NOT SUBMITTED: 확인 실패');"]
    else:
        js.append("console.log('NOT SUBMITTED: 채우기만 함');")
    return "\n".join(js)


def main(path: str, submit: bool) -> int:
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    ph = phone()
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(build(spec, submit, ph))
    try:  # 스크립트에 전화번호·파일이 들어 있어 실행 뒤 바로 지운다
        r = subprocess.run(["aside", "repl", "--agent", "claude-code", "--title", spec.get("title", "지원서 작성"), "--file", f.name],
                           capture_output=True, text=True)
    finally:
        Path(f.name).unlink()
    print((r.stdout + r.stderr).replace(ph, ph[:4] + "****" + ph[-5:]))
    return 0 if "CHECK true" in r.stdout else 1


def selftest() -> None:
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(b"%PDF-1.4 test")
    spec = {"url": "https://example.com/apply", "submit": "button[type=submit]", "unchecked": ["#opt"],
            "steps": [{"fill": "input[name=phone]", "value": "@phone"}, {"file": "input[name=resume]", "path": f.name},
                      {"label": "신입 (경력 없음)"}, {"check": "#agree"}, {"combo": "경로", "text": "채용 플랫폼"}]}
    dry, wet = build(spec, False, "010-0000-1234"), build(spec, True, "010-0000-1234")
    t = build({**spec, "submit_text": "제출하기"}, True, "010-0000-1234")
    Path(f.name).unlink()
    assert "010-0000-1234" in dry and "@phone" not in dry
    assert f.name not in dry and "Buffer.from(" in dry, "파일은 경로가 아니라 내용으로"
    assert '.click()' in wet and 'locator("button[type=submit]").click()' not in dry and "if (ok) {" in wet, "제출은 --submit + 확인 통과일 때만"
    assert "R.submit" in dry and "INVALID" in dry, "제출 버튼이 켜졌는지 확인(꺼진 버튼 클릭은 not found)"
    assert "[data-ff=submit]').click()" not in dry and "[data-ff=submit]').click()" in wet
    assert '"제출하기"' in t and "type=submit→button" not in t, "submit_text는 글자로 버튼을 찾음"
    assert "getByLabel" not in dry and dry.count("R[") == 5
    assert "setInputFiles([{" in dry, "Aside setInputFiles는 배열"
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif len(sys.argv) >= 2 and set(sys.argv[2:]) <= {"--submit"}:
        sys.exit(main(sys.argv[1], "--submit" in sys.argv[2:]))
    else:
        sys.exit(__doc__)
