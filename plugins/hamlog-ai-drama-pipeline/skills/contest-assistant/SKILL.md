---
name: contest-assistant
description: 공모전 비서 스킬 — (1) 공모 요강 분석(자격·주제·분량·심사기준·제출서류·마감 추출), (2) 심사기준에 맞춘 기획서 작성, (3) 심사위원 관점 자체 평가(점수표·보완점), (4) 제출 서류 체크리스트와 마감 D-day 관리(contests.json 트래커, 대시보드 HTML, 캘린더 .ics). 사용자가 "공모전", "공모 요강", "응모", "출품", "기획서 써줘", "심사기준", "평가해줘", "몇 점이야", "제출 서류", "마감 언제", "D-day", "마감 관리", "접수"라고 하거나 공모전 공고 URL/PDF/텍스트를 붙이면 반드시 이 스킬을 사용한다. AI 영상·드라마 공모전이면 screenplay-pipeline, ai-character-drama 등 다른 스킬과 연결해서 진행한다.
---

# Contest Assistant — 공모전 비서

공모전 한 건을 **공고 분석 → 기획 → 평가 → 서류·마감 관리** 4단계로 끝까지 챙긴다.
모든 상태는 작업 폴더의 `contests.json` 하나에 기록하고, 조회·갱신은 `scripts/contest_tracker.py`로 한다
(표준 라이브러리만 사용, 손으로 JSON을 고치지 말 것).

기본 원칙
- 날짜·시간은 **요강 원문 그대로** 옮기고 시간대는 KST로 가정한다. "마감일 18:00", "자정(23:59)" 등
  시각이 없으면 `23:59`로 넣되 사용자에게 "시각 미기재 — 확인 필요"라고 반드시 알린다.
- 요강에 없는 내용(상금, 자격, 분량)을 추측해 채우지 않는다. 모르면 `확인 필요`로 둔다.
- 사용자가 자기 결과물을 평가해 달라고 하면 듣기 좋은 말보다 **감점 요인**을 먼저 말한다.

## 1단계. 공고 분석

요강(URL, PDF, 붙여넣은 텍스트)을 읽고 `references/templates.md`의 **요강 분석표** 형식으로 정리한다.
반드시 뽑을 것: 주최/주관, 주제·부문, 응모 자격, 분량·형식(파일 규격, 러닝타임, 해상도),
**심사기준과 배점**, 제출 서류 목록, 접수 방법(이메일/홈페이지/우편), 일정(접수 시작·마감·발표),
저작권·AI 사용 규정, 결격 사유.

분석이 끝나면 트래커에 등록한다.

```bash
python3 scripts/contest_tracker.py add --id kocca26 --name "2026 OO AI 영상 공모전" \
  --deadline "2026-12-20 18:00" --url "https://..." --method "홈페이지 업로드" \
  --criteria "주제 적합성:30,창의성:30,완성도:25,활용 가능성:15" \
  --docs "참가신청서,기획서(PDF 10p 이내),영상 파일(mp4, 3분 이내),개인정보 동의서,AI 사용 내역서" \
  --milestone "기획서 초안:2026-12-10" --milestone "영상 완성:2026-12-17"
```

- `--criteria`는 `항목:배점` 쉼표 구분. `--docs`는 제출 서류 목록(각각 체크리스트가 됨).
- 마일스톤을 안 주면 마감 기준으로 자동 역산(기획 D-14, 제작 완료 D-3, 최종 점검 D-1)한다.

## 2단계. 기획서 작성

`references/templates.md`의 **기획서 템플릿**을 기본 골격으로 쓰되, 공모전이 양식을 주면 그 양식이 우선이다.
- 목차를 **심사기준 순서·배점 비중에 맞춰** 배치한다. 배점 높은 항목에 분량을 더 준다.
- 각 섹션 첫 문장에 해당 심사 항목이 바로 읽히도록 쓴다 (심사위원은 훑어 읽는다).
- 분량 제한(쪽수·글자수)을 넘기지 않는다. 글자수 제한이 있으면 공백 포함/제외를 확인하고 세어서 알려준다.
- 영상·드라마 공모전이면 스토리는 `screenplay-pipeline`, 제작 계획은 `ai-character-drama`와 연결한다.
- 파일로 달라고 하면 DOCX는 `screenplay-pipeline/scripts/make_script_docx.js` 방식 또는 docx 스킬을 쓴다.

## 3단계. 자체 평가 (심사위원 모드)

기획서·작품을 등록된 심사기준으로 채점한다. 형식은 templates.md의 **평가표**.
- 항목별 점수(배점 대비), 근거 한 줄, 감점 요인, 구체적 보완안(무엇을 어디에 몇 줄 추가/삭제)을 쓴다.
- 결격 위험(분량 초과, 형식 위반, 자격 미달, 저작권·AI 규정 위반, 개인정보 노출)은 점수와 별도로 맨 위에 경고한다.
- 결과를 트래커에 남긴다:

```bash
python3 scripts/contest_tracker.py score kocca26 "주제 적합성=24,창의성=26,완성도=18,활용 가능성=11" \
  --note "완성도: 제작 일정표 없음 → 4쪽에 주차별 표 추가"
```

## 4단계. 서류 · 마감 관리

```bash
python3 scripts/contest_tracker.py list                 # 전체 D-day 순 목록 (마감 지난 건 제외, --all로 포함)
python3 scripts/contest_tracker.py show kocca26         # 상세: 서류 체크, 마일스톤, 점수 이력
python3 scripts/contest_tracker.py check kocca26 1 3    # 서류 1·3번 완료 처리 (--undo 로 되돌림)
python3 scripts/contest_tracker.py status kocca26 submitted --receipt "접수번호 A-1234"
python3 scripts/contest_tracker.py due --days 7         # 7일 내 마감/마일스톤 알림 (매일 아침 체크용)
python3 scripts/contest_tracker.py ics --out contests.ics       # 캘린더 가져오기용 (D-7, D-1 알림 포함)
python3 scripts/contest_tracker.py dashboard --out 공모전_대시보드.html
```

상태 값: `planning`(기획중) → `drafting`(작성중) → `reviewing`(검토중) → `submitted`(제출완료) → `result`(결과발표).
`dropped`(포기)도 가능.

제출 직전에는 templates.md의 **제출 직전 최종 점검**을 한 줄씩 사용자와 확인한다.
특히 파일명 규칙, 용량 제한, PDF 변환 후 깨짐, 서명/날인, 접수 완료 메일·화면 캡처 보관.

제출 후에는 `status submitted --receipt`로 접수 증빙을 남기고, 발표일이 있으면 마일스톤으로 추가한다.

## 매일 비서 루틴

사용자가 "오늘 공모전 뭐 해야 돼?", "마감 챙겨줘"라고 하면:
1. `due --days 7` 실행 → 임박 순으로 요약 (D-day, 남은 서류 수, 다음 마일스톤).
2. 마감 3일 이내인데 서류 미완료가 있으면 맨 위에 굵게 경고.
3. 오늘 할 일을 3개 이내로 제안한다.
