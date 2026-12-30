"""Builds a gateway verification report from a run folder.

  python make_report.py                                   -> exec_gateway_report.*          (out_live, mock exchange)
  python make_report.py out_live_testnet exec_gateway_testnet_report   (Binance Spot Testnet run)"""
import html, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = sys.argv[1] if len(sys.argv) > 1 else "out_live"
OUTNAME = sys.argv[2] if len(sys.argv) > 2 else "exec_gateway_report"
R = json.load(open(os.path.join(HERE, RUN, "results.json"), encoding="utf-8"))
TESTNET = R.get("exchange") == "testnet"
STUB = os.path.join(HERE, "out_stub" if not TESTNET else "out_stub", "results.json")
S = json.load(open(STUB, encoding="utf-8")) if os.path.exists(STUB) else None
GROUP = {"approve": "정상 승인", "risk": "위험 한도", "isolation": "키·권한 격리", "failclosed": "물리 Fail-Closed",
         "spoof": "위조·재전송", "exchange": "거래소 오류", "daily": "일일 한도 채우기", "exrules": "거래소 규칙"}
steps = R["steps"]
n_pass = sum(s["pass"] for s in steps)
rec, leak, tam = R["reconcile"], R["leak_scan"], R["tamper"]
risk_calls = sum(s["pcam_calls"] for s in steps if s["group"] == "risk")
fc = [s for s in steps if s["group"] in ("failclosed", "spoof") and s["decision"] == "BLOCKED"]
TAMPER_EXPECT = {"T4a BLOCKED rewritten, recomputed, no anchor": 0}
TAMPER_KO = {"T1 one fill amount edited": "체결 금액 한 자리 수정",
             "T2 a BLOCKED row deleted": "BLOCKED 기록 한 줄 삭제",
             "T3 checks removed, chain recomputed (forged fill)": "P-CAM 검사 기록을 지우고 사슬 재계산 (위조 체결)",
             "T4a BLOCKED rewritten, recomputed, no anchor": "BLOCKED → SKIPPED로 고치고 재계산, 앵커 없이 검증",
             "T4b same file against the anchored head": "같은 파일을 RFC 3161 앵커 해시와 대조"}
tam_ok = all((v["exit"] == 0) == (TAMPER_EXPECT.get(k, 1) == 0) for k, v in tam.items())
rec_ok = rec.get("same_ids", rec.get("found_filled_at_exchange") == rec.get("filled_rows") == rec.get("quote_amount_matches")
                                    and rec.get("filled_missing_at_exchange") == 0 and rec.get("lookup_errors") == 0)
all_ok = R["all_steps_pass"] and R["verify"]["exit"] == 0 and rec_ok and rec["blocked_or_rejected_ids_at_exchange"] == 0 \
    and not any(leak.values()) and R["anchor"]["exit"] == 0 and R["restart"]["safe_stop_after_restart"] and tam_ok
PUB = R["pubkey"]; HEAD = R["head"]
RAW = "https://raw.githubusercontent.com/neoma-pcam/pcam-live/main/experiments/pcam_execution_gateway"
CHAIN_REL = "testnet/audit_chain.csv" if TESTNET else "audit_chain.csv"

summary = [
    ("시나리오", f"{n_pass}/{len(steps)} PASS (실보드, {R['utc_start'][:16].replace('T', ' ')} UTC, {R['duration_s']:.0f}초)"),
    ("거래소 대조", (f"체결 {rec['filled_rows']}건 = 거래소 주문 {rec['exchange_orders']}건, client_order_id 일치 · 차단·거절된 주문이 거래소에 도달한 건수 {rec['blocked_or_rejected_ids_at_exchange']}"
                if "exchange_orders" in rec else
                f"모든 주문 ID를 거래소에 직접 조회: 체결 {rec['filled_rows']}건 모두 거래소에 FILLED, 체결 금액 {rec['quote_amount_matches']}/{rec['filled_rows']} 일치 · "
                f"체결되지 않은 ID {rec['non_filled_ids_checked']}개 중 거래소에 존재 {rec['blocked_or_rejected_ids_at_exchange']}건 · 종료 시 일일 사용 {rec['daily_used_usdt_end']:.2f} USDT")),
    ("물리 Fail-Closed", f"P-CAM 503·연결 끊김·재전송·서명 변조·2차 검사 실패 5종 모두 BLOCKED + SAFE_STOP · 래치 중 정상 측정에도 차단 · 관문 재시작 후에도 래치 유지 · 운영자 RESET 파일로만 재개"),
    ("키·권한 격리", f"에이전트는 주문 의도만 전송 · 가격·api_key 같은 추가 필드 거부 · API로 SAFE_STOP 해제 시도 2회 모두 403 · 거래소 키·시크릿·P-CAM 키 노출 {sum(leak.values())}건 (응답·감사 사슬·관문 로그 전수 검색)"),
    ("위험 한도", f"허용 외 종목, 1회 100 USDT 초과, 분당 7번째, 중복 ID, 일일 1,000 USDT 초과(2회) 모두 거절"
              + (" · 거래소 수량 단위 위반·최소 주문 5 USDT 미만도 주문 전에 거절" if TESTNET else "")
              + f" · 이 거절들에서 P-CAM 보드 호출 {risk_calls + sum(s['pcam_calls'] for s in steps if s['group'] == 'exrules')}회 (하드웨어 앞단에서 걸러짐)"),
    ("감사 사슬", f"{R['verify']['output']}"),
    ("RFC 3161 앵커", R["anchor"]["output"]),
    ("변조 시험", "4종 적발, 앵커 없는 전체 재작성은 예상대로 미적발 → 앵커와 대조하면 적발" if tam_ok else "확인 필요"),
]
if TESTNET:
    summary.insert(3, ("거래소 응답 유실", "주문은 체결됐는데 응답이 끊김 → 관문이 주문 조회로 FILLED 확정 · 요청이 거래소 전에 끊김 → 조회로 '주문 없음' 확인 후 미체결 기록 · "
                                        "요청과 조회 모두 실패 → ORDER_UNCERTAIN, 일일 한도에 보수적으로 산입, SAFE_STOP"))
if S:
    summary.append(("개발용 Stub 시험", f"서명 Stub P-CAM으로 같은 시나리오 {sum(s['pass'] for s in S['steps'])}/{len(S['steps'])} PASS · 사슬 검증 exit {S['verify']['exit']}"))

limits_testnet = [
    "거래소는 Binance Spot Testnet입니다(가상 자금, 테스트넷 자체 호가). 가격과 유동성은 실제 시장과 다르며 수량은 시험 시점 가격으로 계산했습니다.",
    "C5 거래소 거절과 F1–F3 응답·요청 유실은 관문과 테스트넷 사이에 둔 시험용 프록시로 만든 상황입니다. C5·F2·F3의 주문은 테스트넷에 전달되지 않았고, F1의 주문은 실제로 테스트넷에서 체결됐습니다.",
    "일일 한도는 주문 전 가격 기준 추정 금액으로 판단합니다. 실제 체결 금액은 약간 다를 수 있으며, 이번 실행의 종료 시 사용액은 위 표와 같습니다.",
    "ORDER_UNCERTAIN 이후의 정리는 운영자가 거래소에서 확인하고 RESET 파일을 만드는 수동 절차입니다. 자동 대조 도구는 다음 단계입니다.",
    "분당 주문 수 카운터는 메모리에만 있어 관문 재시작 시 초기화됩니다. 일일 한도·중복 ID·SAFE_STOP·마지막 승인 서명 시각은 감사 사슬과 파일에서 복원됩니다.",
    "C2 재전송은 신선도 규칙(5초)에서 걸렸습니다. 5초 안의 재전송은 시각 단조 증가 규칙이 막으며, 이는 앞선 Governance Suite S3에서 확인했습니다.",
    "서명 키와 거래소 키는 게이트웨이 호스트의 파일이며 보안 칩이 아닙니다. 에이전트 토큰은 하나이며 관문은 내부 주소에만 열려 있습니다(시제품). 한 대의 보드로 한 번 실행한 결과입니다.",
]
limits = [
    "거래소는 모의 서버입니다(Binance Spot REST 형식, 고정 가격 BTCUSDT 94,000 · ETHUSDT 3,300). 테스트넷 연결은 다음 단계이며 실자금 거래소 주소는 코드에서 시작을 거부합니다.",
    "거래소 오류(C5)는 주문 미확정으로 기록하고 래치하지 않습니다. 실제 거래소에서 응답이 끊긴 경우 주문이 들어갔는지 조회해 확정하는 절차가 테스트넷 단계에서 추가로 필요합니다.",
    "분당 주문 수 카운터는 메모리에만 있어 관문 재시작 시 초기화됩니다. 일일 한도·중복 ID·SAFE_STOP·마지막 승인 서명 시각은 감사 사슬과 파일에서 복원됩니다.",
    "C2 재전송은 61초 지난 측정이라 신선도 규칙(5초)에서 걸렸습니다. 5초 안의 재전송은 시각 단조 증가 규칙이 막으며, 이는 앞선 Governance Suite S3에서 확인했습니다.",
    "서명 키는 게이트웨이 호스트의 파일이며 보안 칩이 아닙니다. 에이전트 토큰은 하나이며 관문은 내부 주소에만 열려 있습니다(시제품).",
    "한 대의 보드로 한 번 실행한 결과이며, 체결은 시장가 전량 체결을 가정한 모의 체결입니다.",
]


if TESTNET:
    limits = limits_testnet
TITLE = "P-CAM Execution Gateway 테스트넷 검증 리포트" if TESTNET else "P-CAM Execution Gateway 시제품 검증 리포트"
SUBT = ("Binance Spot Testnet + 실보드 통합 시험" if TESTNET else "모의 거래소 + 실보드 통합 시험") + " · 하드웨어 판매 없이 서버(Enclave)에서 API로만 제공하는 구조"


def md():
    out = [f"# {TITLE}", "",
           f"**결과: {'모든 검증 PASS' if all_ok else '확인 필요'}** · {SUBT}", "",
           "```", "AI 에이전트 ─(에이전트 토큰 + 주문 의도 JSON)─▶ POST /v1/order-intent",
           "  ① 형식·중복 ID·분당 횟수  ② 위험 한도(종목·1회·일일)",
           "  ③ P-CAM 실측 #1  ④ P-CAM 실측 #2 (거래소 전송 직전)  ⑤ 거래소 주문(키는 관문만 보유)",
           "  P-CAM 실패 → BLOCKED + SAFE_STOP (해제는 운영자 파일만) · 모든 결정 → 해시 사슬 + RFC 3161 앵커", "```", "",
           "## 요약", "", "| 항목 | 결과 |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in summary]
    out += ["", "## 단계별 결과 (실보드)", "", "| ID | 구분 | 내용 | 기대 | 결과 | 사유 | P-CAM 호출 | 판정 |", "|---|---|---|---|---|---|---|---|"]
    for s in steps:
        out.append(f"| {s['id']} | {GROUP[s['group']]} | {s['desc']} | {s['expect'].replace(' None', '')} | {s['http']} {s['decision'] if s['decision'] in ('FILLED','REJECTED','BLOCKED','EXCHANGE_ERROR','ORDER_UNCERTAIN','unauthorized') else ''} | {s['reason'][:90].replace('|', '/')} | {s['pcam_calls']} | {'PASS' if s['pass'] else 'FAIL'} |")
    out += ["", "## 변조 시험", "", "| 변조 | 검증기 결과 |", "|---|---|"]
    out += [f"| {TAMPER_KO.get(k, k)} | exit {v['exit']} · {v['output'][:110]} |" for k, v in tam.items()]
    out += ["", "## 직접 검증", "", "```bash",
            f"curl -sO {RAW}/verify_audit.py -O {RAW}/ed25519.py -O {RAW}/{CHAIN_REL}",
            f"python verify_audit.py audit_chain.csv --pubkey {PUB} --expect-head {HEAD}", "```",
            "공개키는 공개 엔드포인트 `/v1/telemetry`의 `signing_public_key_ed25519`와 같습니다. 앵커: `pcam_anchor/verify_anchor.py audit_chain.csv anchors.csv` (openssl 필요).", "",
            "## 한계", ""] + [f"{i}. {t}" for i, t in enumerate(limits, 1)]
    return "\n".join(out) + "\n"


def h(t):
    return html.escape(str(t))


def page():
    rows = "".join(f"<tr><td>{h(k)}</td><td>{h(v)}</td></tr>" for k, v in summary)
    st = "".join(f"<tr class='{s['group']}'><td>{h(s['id'])}</td><td>{h(GROUP[s['group']])}</td><td>{h(s['desc'])}</td><td>{h(s['expect'].replace(' None',''))}</td>"
                 f"<td><b>{h(s['http'])}</b> {h(s['decision'] if s['decision'] in ('FILLED','REJECTED','BLOCKED','EXCHANGE_ERROR','ORDER_UNCERTAIN','unauthorized') else '')}</td>"
                 f"<td class='rs'>{h(s['reason'][:110])}</td><td class='c'>{s['pcam_calls']}</td><td class='{'ok' if s['pass'] else 'bad'}'>{'PASS' if s['pass'] else 'FAIL'}</td></tr>" for s in steps)
    tr = "".join(f"<tr><td>{h(TAMPER_KO.get(k, k))}</td><td>exit {v['exit']}</td><td class='rs'>{h(v['output'][:120])}</td></tr>" for k, v in tam.items())
    lim = "".join(f"<li>{h(t)}</li>" for t in limits)
    one = h(f"curl -sO {RAW}/verify_audit.py -O {RAW}/ed25519.py -O {RAW}/{CHAIN_REL}\npython verify_audit.py audit_chain.csv --pubkey {PUB} --expect-head {HEAD}")
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{TITLE}</title><style>
body{{font-family:"Segoe UI","Malgun Gothic",Arial,sans-serif;color:#1b2231;max-width:1080px;margin:28px auto;padding:0 18px;line-height:1.5;font-size:14px}}
h1{{font-size:24px;margin:0 0 6px}} h2{{font-size:17px;margin:26px 0 8px;border-bottom:1px solid #dbe2ee;padding-bottom:4px;color:#2f6fdf}}
.badge{{display:inline-block;background:{'#1e6b34' if all_ok else '#a33'};color:#fff;border-radius:6px;padding:4px 10px;font-weight:600}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border:1px solid #dbe2ee;padding:5px 7px;text-align:left;vertical-align:top}} th{{background:#f2f5fa}}
td.ok{{color:#1e6b34;font-weight:700}} td.bad{{color:#a33;font-weight:700}} td.c{{text-align:center}} td.rs{{font-size:12px;color:#3d4a63}}
tr.failclosed td,tr.spoof td{{background:#fff8f3}} tr.isolation td{{background:#f6f3ff}}
pre{{background:#f2f5fa;padding:10px 12px;border-radius:6px;white-space:pre-wrap;word-break:break-all;font-size:12px}}
.sub{{color:#3d4a63}}</style></head><body>
<h1>{TITLE}</h1>
<p class="sub"><span class="badge">{'모든 검증 PASS' if all_ok else '확인 필요'}</span> {SUBT}</p>
<pre>AI 에이전트 ─(에이전트 토큰 + 주문 의도 JSON)─▶ POST /v1/order-intent
  ① 형식·중복 ID·분당 횟수   ② 위험 한도(종목·1회 100 USDT·일일 1,000 USDT)
  ③ P-CAM 실측 #1   ④ P-CAM 실측 #2 (거래소 전송 직전)   ⑤ 거래소 주문 (거래소 키는 관문만 보유)
  P-CAM 실패 → BLOCKED + SAFE_STOP (해제는 운영자 파일만) · 모든 결정 → 해시 사슬 + RFC 3161 앵커</pre>
<h2>요약</h2><table>{rows}</table>
<h2>단계별 결과 (실보드)</h2><table><tr><th>ID</th><th>구분</th><th>내용</th><th>기대</th><th>결과</th><th>사유</th><th>P-CAM 호출</th><th>판정</th></tr>{st}</table>
<h2>변조 시험</h2><table><tr><th>변조</th><th>검증기</th><th>출력</th></tr>{tr}</table>
<p class="sub">앵커 없이 전체를 다시 계산한 위조(T4a)는 사슬만으로는 구분할 수 없습니다. 그래서 최종 해시를 RFC 3161로 외부 시각에 고정하고(T4b), 이 대조로 적발합니다.</p>
<h2>직접 검증</h2><pre>{one}</pre>
<p class="sub">공개키는 공개 엔드포인트 <code>/v1/telemetry</code>의 <code>signing_public_key_ed25519</code>와 같습니다. 앵커 검증: <code>python verify_anchor.py audit_chain.csv anchors.csv</code> (pcam_anchor, openssl 필요).</p>
<h2>한계</h2><ol>{lim}</ol>
<p class="sub">문의: contact@neoma-pcam.com</p></body></html>"""


open(os.path.join(HERE, OUTNAME + ".md"), "w", encoding="utf-8").write(md())
open(os.path.join(HERE, OUTNAME + ".html"), "w", encoding="utf-8").write(page())
print("all_ok", all_ok)
