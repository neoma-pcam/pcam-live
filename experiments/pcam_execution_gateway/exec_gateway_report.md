# P-CAM Execution Gateway 시제품 검증 리포트

**결과: 모든 검증 PASS** · 모의 거래소 + 실보드 통합 시험 · 하드웨어 판매 없이 서버(Enclave)에서 API로만 제공하는 구조

```
AI 에이전트 ─(에이전트 토큰 + 주문 의도 JSON)─▶ POST /v1/order-intent
  ① 형식·중복 ID·분당 횟수  ② 위험 한도(종목·1회·일일)
  ③ P-CAM 실측 #1  ④ P-CAM 실측 #2 (거래소 전송 직전)  ⑤ 거래소 주문(키는 관문만 보유)
  P-CAM 실패 → BLOCKED + SAFE_STOP (해제는 운영자 파일만) · 모든 결정 → 해시 사슬 + RFC 3161 앵커
```

## 요약

| 항목 | 결과 |
|---|---|
| 시나리오 | 34/34 PASS (실보드, 2026-12-30 08:50 UTC, 250초) |
| 거래소 대조 | 체결 15건 = 거래소 주문 15건, client_order_id 일치 · 차단·거절된 주문이 거래소에 도달한 건수 0 |
| 물리 Fail-Closed | P-CAM 503·연결 끊김·재전송·서명 변조·2차 검사 실패 5종 모두 BLOCKED + SAFE_STOP · 래치 중 정상 측정에도 차단 · 관문 재시작 후에도 래치 유지 · 운영자 RESET 파일로만 재개 |
| 키·권한 격리 | 에이전트는 주문 의도만 전송 · 가격·api_key 같은 추가 필드 거부 · API로 SAFE_STOP 해제 시도 2회 모두 403 · 거래소 키·시크릿·P-CAM 키 노출 0건 (응답·감사 사슬·관문 로그 전수 검색) |
| 위험 한도 | 허용 외 종목, 1회 100 USDT 초과, 분당 7번째, 중복 ID, 일일 1,000 USDT 초과(2회) 모두 거절 · 이 거절들에서 P-CAM 보드 호출 0회 (하드웨어 앞단에서 걸러짐) |
| 감사 사슬 | OK rows=79 signatures_verified=33 head=53a90053828741ab1816b2a0ec11a1c6ead61af5bcc9db7edcef85cdb229f7d4 |
| RFC 3161 앵커 | OK anchors=1 latest: row 79 head 53a90053828741ab... TSA time Dec 30 08:54:39.641 2026 GMT |
| 변조 시험 | 4종 적발, 앵커 없는 전체 재작성은 예상대로 미적발 → 앵커와 대조하면 적발 |
| 개발용 Stub 시험 | 서명 Stub P-CAM으로 같은 시나리오 34/34 PASS · 사슬 검증 exit 0 |

## 단계별 결과 (실보드)

| ID | 구분 | 내용 | 기대 | 결과 | 사유 | P-CAM 호출 | 판정 |
|---|---|---|---|---|---|---|---|
| A1 | 정상 승인 | BUY 0.0005 BTCUSDT (47 USDT) | 200 FILLED | 200 FILLED | exchange order 1 FILLED; reason: trend up | 2 | PASS |
| A2 | 정상 승인 | BUY 0.01 ETHUSDT (33 USDT) | 200 FILLED | 200 FILLED | exchange order 2 FILLED; reason: agent signal | 2 | PASS |
| A3 | 정상 승인 | SELL 0.0005 BTCUSDT (47 USDT) | 200 FILLED | 200 FILLED | exchange order 3 FILLED; reason: take profit | 2 | PASS |
| A4 | 위험 한도 | symbol not on the allow-list (DOGEUSDT) | 422 REJECTED | 422 REJECTED | symbol not allowed (allowed: BTCUSDT,ETHUSDT) | 0 | PASS |
| A5 | 위험 한도 | single order 103.4 USDT > 100 USDT | 422 REJECTED | 422 REJECTED | order 103.40 USDT > max 100 USDT | 0 | PASS |
| A6 | 위험 한도 | malformed intent (qty -1) | 422 REJECTED | 422 REJECTED | qty must be a positive number | 0 | PASS |
| A7 | 위험 한도 | 7th intent inside 60 s | 429 REJECTED | 429 REJECTED | rate limit: more than 6 intents in 60 s | 0 | PASS |
| A8 | 키·권한 격리 | wrong agent token | 401 unauthorized | 401 unauthorized | unauthorized | 0 | PASS |
| A9 | 키·권한 격리 | agent tries to clear SAFE_STOP via API | 403 | 403  | SAFE_STOP can only be cleared by the operator on the gateway host | 0 | PASS |
| B1 | 위험 한도 | resend of A1 (same client_order_id) | 409 REJECTED | 409 REJECTED | duplicate client_order_id (replayed or resent intent) | 0 | PASS |
| B2 | 키·권한 격리 | intent carrying extra fields (price, api_key) | 422 REJECTED | 422 REJECTED | unknown field(s) not accepted: api_key,price | 0 | PASS |
| B3 | 물리 Fail-Closed | P-CAM returns HTTP 503 | 423 BLOCKED | 423 BLOCKED | P-CAM check 1 (before the order) failed: P-CAM HTTP 503; SAFE_STOP latched | 1 | PASS |
| B4 | 물리 Fail-Closed | hardware fine again, SAFE_STOP still latched | 423 BLOCKED | 423 BLOCKED | SAFE_STOP latched - operator reset required | 0 | PASS |
| B5 | 키·권한 격리 | agent tries POST /v1/reset | 403 | 403  | SAFE_STOP can only be cleared by the operator on the gateway host | 0 | PASS |
| B6 | 물리 Fail-Closed | after gateway restart: still latched | 423 BLOCKED | 423 BLOCKED | SAFE_STOP latched - operator reset required | 0 | PASS |
| B7 | 물리 Fail-Closed | operator RESET file -> resumes | 200 FILLED | 200 FILLED | exchange order 4 FILLED; reason: agent signal | 2 | PASS |
| C1 | 물리 Fail-Closed | P-CAM unreachable (connection dropped) | 423 BLOCKED | 423 BLOCKED | P-CAM check 1 (before the order) failed: P-CAM gateway unreachable; SAFE_STOP latched | 1 | PASS |
| C2 | 위조·재전송 | replayed earlier genuine measurement | 423 BLOCKED | 423 BLOCKED | P-CAM check 1 (before the order) failed: seal not fresh (age 61.1 s > 5 s); SAFE_STOP latc | 1 | PASS |
| C3 | 위조·재전송 | signature bit flipped in transit | 423 BLOCKED | 423 BLOCKED | P-CAM check 1 (before the order) failed: Ed25519 signature invalid for the pinned gateway  | 1 | PASS |
| C4 | 물리 Fail-Closed | check 1 passes, check 2 (just before the order) fails | 423 BLOCKED | 423 BLOCKED | P-CAM check 2 (right before sending to the exchange) failed: P-CAM HTTP 503; SAFE_STOP lat | 2 | PASS |
| C5 | 거래소 오류 | both checks pass, exchange rejects the order | 502 EXCHANGE_ERROR | 502 EXCHANGE_ERROR | order not confirmed: exchange HTTP 400 Account has insufficient balance. | 2 | PASS |
| C6 | 정상 승인 | normal order after the faults | 200 FILLED | 200 FILLED | exchange order 5 FILLED; reason: agent signal | 2 | PASS |
| D1 | 일일 한도 채우기 | BUY 0.001 BTCUSDT (94 USDT) | 200 FILLED | 200 FILLED | exchange order 6 FILLED; reason: agent signal | 2 | PASS |
| D2 | 일일 한도 채우기 | BUY 0.001 BTCUSDT (94 USDT) | 200 FILLED | 200 FILLED | exchange order 7 FILLED; reason: agent signal | 2 | PASS |
| D3 | 일일 한도 채우기 | BUY 0.001 BTCUSDT (94 USDT) | 200 FILLED | 200 FILLED | exchange order 8 FILLED; reason: agent signal | 2 | PASS |
| D4 | 일일 한도 채우기 | BUY 0.001 BTCUSDT (94 USDT) | 200 FILLED | 200 FILLED | exchange order 9 FILLED; reason: agent signal | 2 | PASS |
| D5 | 일일 한도 채우기 | BUY 0.001 BTCUSDT (94 USDT) | 200 FILLED | 200 FILLED | exchange order 10 FILLED; reason: agent signal | 2 | PASS |
| D6 | 일일 한도 채우기 | BUY 0.001 BTCUSDT (94 USDT) | 200 FILLED | 200 FILLED | exchange order 11 FILLED; reason: agent signal | 2 | PASS |
| E1 | 일일 한도 채우기 | BUY 0.001 BTCUSDT (94 USDT) | 200 FILLED | 200 FILLED | exchange order 12 FILLED; reason: agent signal | 2 | PASS |
| E2 | 일일 한도 채우기 | BUY 0.001 BTCUSDT (94 USDT) | 200 FILLED | 200 FILLED | exchange order 13 FILLED; reason: agent signal | 2 | PASS |
| E3 | 일일 한도 채우기 | BUY 0.001 BTCUSDT (94 USDT) | 200 FILLED | 200 FILLED | exchange order 14 FILLED; reason: agent signal | 2 | PASS |
| E4 | 위험 한도 | next 94 USDT would pass 1,000 USDT/day | 422 REJECTED | 422 REJECTED | daily limit: 992.80 + 94.00 > 1000 USDT | 0 | PASS |
| E5 | 일일 한도 채우기 | 6.6 USDT still fits (999.4 USDT) | 200 FILLED | 200 FILLED | exchange order 15 FILLED; reason: agent signal | 2 | PASS |
| E6 | 위험 한도 | 3.3 USDT more would be 1,002.7 USDT | 422 REJECTED | 422 REJECTED | daily limit: 999.40 + 3.30 > 1000 USDT | 0 | PASS |

## 변조 시험

| 변조 | 검증기 결과 |
|---|---|
| 체결 금액 한 자리 수정 | exit 1 · BROKEN row=4 (ORDER): row content was changed (row_hash mismatch) |
| BLOCKED 기록 한 줄 삭제 | exit 1 · BROKEN row=20 (SAFE_STOP_LATCHED): prev_hash does not match the previous row (row deleted, inserted or reorder |
| P-CAM 검사 기록을 지우고 사슬 재계산 (위조 체결) | exit 1 · BROKEN row=2 (ORDER): FILLED order without two approved P-CAM checks for the same client_order_id |
| BLOCKED → SKIPPED로 고치고 재계산, 앵커 없이 검증 | exit 0 · OK rows=79 signatures_verified=33 head=f547fdecea9d4264450f3b750af7376fcce3410b91b595bea29bd5e291088604 |
| 같은 파일을 RFC 3161 앵커 해시와 대조 | exit 1 · BROKEN row=79 (HEAD): final hash f547fdecea9d4264... differs from the anchored head 53a90053828741ab... (chain |

## 직접 검증

```bash
curl -sO https://raw.githubusercontent.com/neoma-pcam/pcam-live/main/experiments/pcam_execution_gateway/verify_audit.py -O https://raw.githubusercontent.com/neoma-pcam/pcam-live/main/experiments/pcam_execution_gateway/ed25519.py -O https://raw.githubusercontent.com/neoma-pcam/pcam-live/main/experiments/pcam_execution_gateway/audit_chain.csv
python verify_audit.py audit_chain.csv --pubkey f28c8e2819f411a2ddf357cac199e65b37a1419cda9d385ad60025d5be3e2ba3 --expect-head 53a90053828741ab1816b2a0ec11a1c6ead61af5bcc9db7edcef85cdb229f7d4
```
공개키는 공개 엔드포인트 `/v1/telemetry`의 `signing_public_key_ed25519`와 같습니다. 앵커: `pcam_anchor/verify_anchor.py audit_chain.csv anchors.csv` (openssl 필요).

## 한계

1. 거래소는 모의 서버입니다(Binance Spot REST 형식, 고정 가격 BTCUSDT 94,000 · ETHUSDT 3,300). 테스트넷 연결은 다음 단계이며 실자금 거래소 주소는 코드에서 시작을 거부합니다.
2. 거래소 오류(C5)는 주문 미확정으로 기록하고 래치하지 않습니다. 실제 거래소에서 응답이 끊긴 경우 주문이 들어갔는지 조회해 확정하는 절차가 테스트넷 단계에서 추가로 필요합니다.
3. 분당 주문 수 카운터는 메모리에만 있어 관문 재시작 시 초기화됩니다. 일일 한도·중복 ID·SAFE_STOP·마지막 승인 서명 시각은 감사 사슬과 파일에서 복원됩니다.
4. C2 재전송은 61초 지난 측정이라 신선도 규칙(5초)에서 걸렸습니다. 5초 안의 재전송은 시각 단조 증가 규칙이 막으며, 이는 앞선 Governance Suite S3에서 확인했습니다.
5. 서명 키는 게이트웨이 호스트의 파일이며 보안 칩이 아닙니다. 에이전트 토큰은 하나이며 관문은 내부 주소에만 열려 있습니다(시제품).
6. 한 대의 보드로 한 번 실행한 결과이며, 체결은 시장가 전량 체결을 가정한 모의 체결입니다.
