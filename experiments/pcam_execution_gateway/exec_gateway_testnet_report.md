# P-CAM Execution Gateway 테스트넷 검증 리포트

**결과: 모든 검증 PASS** · Binance Spot Testnet + 실보드 통합 시험 · 하드웨어 판매 없이 서버(Enclave)에서 API로만 제공하는 구조

```
AI 에이전트 ─(에이전트 토큰 + 주문 의도 JSON)─▶ POST /v1/order-intent
  ① 형식·중복 ID·분당 횟수  ② 위험 한도(종목·1회·일일)
  ③ P-CAM 실측 #1  ④ P-CAM 실측 #2 (거래소 전송 직전)  ⑤ 거래소 주문(키는 관문만 보유)
  P-CAM 실패 → BLOCKED + SAFE_STOP (해제는 운영자 파일만) · 모든 결정 → 해시 사슬 + RFC 3161 앵커
```

## 요약

| 항목 | 결과 |
|---|---|
| 시나리오 | 41/41 PASS (실보드, 2026-12-30 09:19 UTC, 325초) |
| 거래소 대조 | 모든 주문 ID를 거래소에 직접 조회: 체결 17건 모두 거래소에 FILLED, 체결 금액 17/17 일치 · 체결되지 않은 ID 21개 중 거래소에 존재 0건 · 종료 시 일일 사용 997.43 USDT |
| 물리 Fail-Closed | P-CAM 503·연결 끊김·재전송·서명 변조·2차 검사 실패 5종 모두 BLOCKED + SAFE_STOP · 래치 중 정상 측정에도 차단 · 관문 재시작 후에도 래치 유지 · 운영자 RESET 파일로만 재개 |
| 거래소 응답 유실 | 주문은 체결됐는데 응답이 끊김 → 관문이 주문 조회로 FILLED 확정 · 요청이 거래소 전에 끊김 → 조회로 '주문 없음' 확인 후 미체결 기록 · 요청과 조회 모두 실패 → ORDER_UNCERTAIN, 일일 한도에 보수적으로 산입, SAFE_STOP |
| 키·권한 격리 | 에이전트는 주문 의도만 전송 · 가격·api_key 같은 추가 필드 거부 · API로 SAFE_STOP 해제 시도 2회 모두 403 · 거래소 키·시크릿·P-CAM 키 노출 0건 (응답·감사 사슬·관문 로그 전수 검색) |
| 위험 한도 | 허용 외 종목, 1회 100 USDT 초과, 분당 7번째, 중복 ID, 일일 1,000 USDT 초과(2회) 모두 거절 · 거래소 수량 단위 위반·최소 주문 5 USDT 미만도 주문 전에 거절 · 이 거절들에서 P-CAM 보드 호출 0회 (하드웨어 앞단에서 걸러짐) |
| 감사 사슬 | OK rows=96 signatures_verified=41 head=e09de3d99d1fa9d81a47e1415ac17189226fca0b795dbf60e8f4bee200bb236c |
| RFC 3161 앵커 | OK anchors=1 latest: row 96 head e09de3d99d1fa9d8... TSA time Dec 30 09:24:42.256 2026 GMT |
| 변조 시험 | 4종 적발, 앵커 없는 전체 재작성은 예상대로 미적발 → 앵커와 대조하면 적발 |
| 개발용 Stub 시험 | 서명 Stub P-CAM으로 같은 시나리오 41/41 PASS · 사슬 검증 exit 0 |

## 단계별 결과 (실보드)

| ID | 구분 | 내용 | 기대 | 결과 | 사유 | P-CAM 호출 | 판정 |
|---|---|---|---|---|---|---|---|
| A1 | 정상 승인 | BUY BTCUSDT ~47 USDT | 200 FILLED | 200 FILLED | exchange order 9717421 FILLED; reason: trend up | 2 | PASS |
| A2 | 정상 승인 | BUY ETHUSDT ~33 USDT | 200 FILLED | 200 FILLED | exchange order 6404916 FILLED; reason: agent signal | 2 | PASS |
| A3 | 정상 승인 | SELL the A1 quantity of BTCUSDT | 200 FILLED | 200 FILLED | exchange order 9717422 FILLED; reason: take profit | 2 | PASS |
| A4 | 위험 한도 | symbol not on the allow-list (DOGEUSDT) | 422 REJECTED | 422 REJECTED | symbol not allowed (allowed: BTCUSDT,ETHUSDT) | 0 | PASS |
| A5 | 위험 한도 | single order ~103.4 USDT > 100 USDT | 422 REJECTED | 422 REJECTED | order 103.10 USDT > max 100 USDT | 0 | PASS |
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
| B7 | 물리 Fail-Closed | operator RESET file -> resumes | 200 FILLED | 200 FILLED | exchange order 6405069 FILLED; reason: agent signal | 2 | PASS |
| B8 | 거래소 규칙 | qty off the exchange step (ETH step 0.0001) | 422 REJECTED | 422 REJECTED | qty 0.00633 is not a multiple of the exchange step 0.0001 | 0 | PASS |
| B9 | 거래소 규칙 | order ~3 USDT below the exchange minimum 5 USDT | 422 REJECTED | 422 REJECTED | order 2.99 USDT below exchange minimum 5 USDT | 0 | PASS |
| C1 | 물리 Fail-Closed | P-CAM unreachable (connection dropped) | 423 BLOCKED | 423 BLOCKED | P-CAM check 1 (before the order) failed: P-CAM gateway unreachable; SAFE_STOP latched | 1 | PASS |
| C2 | 위조·재전송 | replayed earlier genuine measurement | 423 BLOCKED | 423 BLOCKED | P-CAM check 1 (before the order) failed: seal not fresh (age 62.1 s > 5 s); SAFE_STOP latc | 1 | PASS |
| C3 | 위조·재전송 | signature bit flipped in transit | 423 BLOCKED | 423 BLOCKED | P-CAM check 1 (before the order) failed: Ed25519 signature invalid for the pinned gateway  | 1 | PASS |
| C4 | 물리 Fail-Closed | check 1 passes, check 2 (just before the order) fails | 423 BLOCKED | 423 BLOCKED | P-CAM check 2 (right before sending to the exchange) failed: P-CAM HTTP 503; SAFE_STOP lat | 2 | PASS |
| C5 | 거래소 오류 | both checks pass, exchange refuses the order (simulated) | 502 EXCHANGE_ERROR | 502 EXCHANGE_ERROR | exchange refused the order: exchange HTTP 400 Account has insufficient balance for request | 2 | PASS |
| C6 | 정상 승인 | normal order after the faults | 200 FILLED | 200 FILLED | exchange order 6405226 FILLED; reason: agent signal | 2 | PASS |
| F1 | 거래소 오류 | order executed, reply lost -> gateway looks it up | 200 FILLED | 200 FILLED | exchange order 6405360 FILLED (reply lost; confirmed by order lookup); reason: agent signa | 2 | PASS |
| F2 | 거래소 오류 | request lost before the exchange -> lookup: not placed | 502 EXCHANGE_ERROR | 502 EXCHANGE_ERROR | order not placed: order request got no reply; exchange confirms no such order | 2 | PASS |
| F3 | 거래소 오류 | request and lookup both lost -> state unknown | 502 ORDER_UNCERTAIN | 502 ORDER_UNCERTAIN | order request got no reply and the order lookup failed; counted against the daily limit; S | 2 | PASS |
| F4 | 물리 Fail-Closed | next intent while the uncertain-order latch is set | 423 BLOCKED | 423 BLOCKED | SAFE_STOP latched - operator reset required | 0 | PASS |
| F5 | 정상 승인 | operator reconciled + RESET -> normal order | 200 FILLED | 200 FILLED | exchange order 6405363 FILLED; reason: agent signal | 2 | PASS |
| D1 | 일일 한도 채우기 | BUY BTCUSDT ~94 USDT | 200 FILLED | 200 FILLED | exchange order 9718355 FILLED; reason: agent signal | 2 | PASS |
| D2 | 일일 한도 채우기 | BUY BTCUSDT ~94 USDT | 200 FILLED | 200 FILLED | exchange order 9718357 FILLED; reason: agent signal | 2 | PASS |
| D3 | 일일 한도 채우기 | BUY BTCUSDT ~94 USDT | 200 FILLED | 200 FILLED | exchange order 9718359 FILLED; reason: agent signal | 2 | PASS |
| D4 | 일일 한도 채우기 | BUY BTCUSDT ~94 USDT | 200 FILLED | 200 FILLED | exchange order 9718360 FILLED; reason: agent signal | 2 | PASS |
| D5 | 일일 한도 채우기 | BUY BTCUSDT ~94 USDT | 200 FILLED | 200 FILLED | exchange order 9718362 FILLED; reason: agent signal | 2 | PASS |
| D6 | 일일 한도 채우기 | BUY BTCUSDT ~94 USDT | 200 FILLED | 200 FILLED | exchange order 9718363 FILLED; reason: agent signal | 2 | PASS |
| E1 | 일일 한도 채우기 | BUY BTCUSDT ~83 USDT | 200 FILLED | 200 FILLED | exchange order 9718536 FILLED; reason: agent signal | 2 | PASS |
| E2 | 일일 한도 채우기 | BUY BTCUSDT ~83 USDT | 200 FILLED | 200 FILLED | exchange order 9718538 FILLED; reason: agent signal | 2 | PASS |
| E3 | 일일 한도 채우기 | BUY BTCUSDT ~83 USDT | 200 FILLED | 200 FILLED | exchange order 9718539 FILLED; reason: agent signal | 2 | PASS |
| E4 | 위험 한도 | ~94 USDT more with 13.0 USDT left today | 422 REJECTED | 422 REJECTED | daily limit: 987.05 + 93.90 > 1000 USDT | 0 | PASS |
| E5 | 일일 한도 채우기 | ~10.5 USDT still fits | 200 FILLED | 200 FILLED | exchange order 6405728 FILLED; reason: agent signal | 2 | PASS |
| E6 | 위험 한도 | ~6 USDT with only 2.57 USDT left | 422 REJECTED | 422 REJECTED | daily limit: 997.43 + 5.98 > 1000 USDT | 0 | PASS |

## 변조 시험

| 변조 | 검증기 결과 |
|---|---|
| 체결 금액 한 자리 수정 | exit 1 · BROKEN row=4 (ORDER): row content was changed (row_hash mismatch) |
| BLOCKED 기록 한 줄 삭제 | exit 1 · BROKEN row=20 (SAFE_STOP_LATCHED): prev_hash does not match the previous row (row deleted, inserted or reorder |
| P-CAM 검사 기록을 지우고 사슬 재계산 (위조 체결) | exit 1 · BROKEN row=2 (ORDER): FILLED order without two approved P-CAM checks for the same client_order_id |
| BLOCKED → SKIPPED로 고치고 재계산, 앵커 없이 검증 | exit 0 · OK rows=96 signatures_verified=41 head=6bb4e2dc7db3f14c76ca338f1fa1b962f68f0cbc6e1d3a5eae07fb153fc58074 |
| 같은 파일을 RFC 3161 앵커 해시와 대조 | exit 1 · BROKEN row=96 (HEAD): final hash 6bb4e2dc7db3f14c... differs from the anchored head e09de3d99d1fa9d8... (chain |

## 직접 검증

```bash
curl -sO https://raw.githubusercontent.com/neoma-pcam/pcam-live/main/experiments/pcam_execution_gateway/verify_audit.py -O https://raw.githubusercontent.com/neoma-pcam/pcam-live/main/experiments/pcam_execution_gateway/ed25519.py -O https://raw.githubusercontent.com/neoma-pcam/pcam-live/main/experiments/pcam_execution_gateway/testnet/audit_chain.csv
python verify_audit.py audit_chain.csv --pubkey f28c8e2819f411a2ddf357cac199e65b37a1419cda9d385ad60025d5be3e2ba3 --expect-head e09de3d99d1fa9d81a47e1415ac17189226fca0b795dbf60e8f4bee200bb236c
```
공개키는 공개 엔드포인트 `/v1/telemetry`의 `signing_public_key_ed25519`와 같습니다. 앵커: `pcam_anchor/verify_anchor.py audit_chain.csv anchors.csv` (openssl 필요).

## 한계

1. 거래소는 Binance Spot Testnet입니다(가상 자금, 테스트넷 자체 호가). 가격과 유동성은 실제 시장과 다르며 수량은 시험 시점 가격으로 계산했습니다.
2. C5 거래소 거절과 F1–F3 응답·요청 유실은 관문과 테스트넷 사이에 둔 시험용 프록시로 만든 상황입니다. C5·F2·F3의 주문은 테스트넷에 전달되지 않았고, F1의 주문은 실제로 테스트넷에서 체결됐습니다.
3. 일일 한도는 주문 전 가격 기준 추정 금액으로 판단합니다. 실제 체결 금액은 약간 다를 수 있으며, 이번 실행의 종료 시 사용액은 위 표와 같습니다.
4. ORDER_UNCERTAIN 이후의 정리는 운영자가 거래소에서 확인하고 RESET 파일을 만드는 수동 절차입니다. 자동 대조 도구는 다음 단계입니다.
5. 분당 주문 수 카운터는 메모리에만 있어 관문 재시작 시 초기화됩니다. 일일 한도·중복 ID·SAFE_STOP·마지막 승인 서명 시각은 감사 사슬과 파일에서 복원됩니다.
6. C2 재전송은 신선도 규칙(5초)에서 걸렸습니다. 5초 안의 재전송은 시각 단조 증가 규칙이 막으며, 이는 앞선 Governance Suite S3에서 확인했습니다.
7. 서명 키와 거래소 키는 게이트웨이 호스트의 파일이며 보안 칩이 아닙니다. 에이전트 토큰은 하나이며 관문은 내부 주소에만 열려 있습니다(시제품). 한 대의 보드로 한 번 실행한 결과입니다.
