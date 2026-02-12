#!/usr/bin/env python3
"""
바이낸스 선물 급등주 모니터링 프로그램
- 바이낸스 USDT-M 선물 전체 코인 대상
- 24시간 기준 40% 이상 상승한 코인 탐지
- 30분 간격으로 자동 모니터링
- 급등 코인 발견 시 카카오톡 나에게 메시지 전송
"""

import requests
import time
import json
import os
from datetime import datetime


# ─────────────────────────────────────────────
# 설정값
# ─────────────────────────────────────────────
THRESHOLD_PERCENT = 40.0   # 급등 기준 (%)
CHECK_INTERVAL = 1800      # 체크 주기 (초) = 30분
BASE_URL = "https://fapi.binance.com"

# 파일 경로
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE = os.path.join(SCRIPT_DIR, "kakao_token.json")
ENV_FILE = os.path.join(SCRIPT_DIR, ".env")

# ANSI 색상 코드
RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


# ─────────────────────────────────────────────
# 카카오톡 알림
# ─────────────────────────────────────────────
def load_env():
    """환경변수 파일(.env) 로드"""
    env_data = {}
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, "r") as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    key, value = line.split("=", 1)
                    env_data[key.strip()] = value.strip()
    return env_data


def load_kakao_token():
    """카카오 토큰 파일 로드"""
    if not os.path.exists(TOKEN_FILE):
        return None
    try:
        with open(TOKEN_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return None


def save_kakao_token(token_data):
    """카카오 토큰 파일 저장"""
    with open(TOKEN_FILE, "w") as f:
        json.dump(token_data, f, indent=2, ensure_ascii=False)


def refresh_kakao_token():
    """카카오 액세스 토큰 갱신 (만료 시 자동 갱신)"""
    env = load_env()
    token = load_kakao_token()

    if not token or not env.get("KAKAO_REST_API_KEY"):
        return None

    refresh_token = token.get("refresh_token")
    if not refresh_token:
        return None

    url = "https://kauth.kakao.com/oauth/token"
    data = {
        "grant_type": "refresh_token",
        "client_id": env["KAKAO_REST_API_KEY"],
        "refresh_token": refresh_token,
    }

    try:
        response = requests.post(url, data=data, timeout=10)
        new_token = response.json()

        if "access_token" in new_token:
            # refresh_token은 만료 1개월 전부터만 새로 발급됨
            if "refresh_token" not in new_token:
                new_token["refresh_token"] = refresh_token
            save_kakao_token(new_token)
            print(f"  {GREEN}[카카오] 토큰이 갱신되었습니다.{RESET}")
            return new_token
    except Exception as e:
        print(f"  {RED}[카카오] 토큰 갱신 실패: {e}{RESET}")

    return None


def send_kakao_message(surging_coins):
    """카카오톡 나에게 급등 코인 알림 메시지 전송"""
    token = load_kakao_token()
    if not token or "access_token" not in token:
        print(f"  {YELLOW}[카카오] 토큰이 없습니다. kakao_setup.py를 먼저 실행하세요.{RESET}")
        return False

    # 메시지 본문 구성
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [f"[급등 코인 알림] {now}", f"기준: 24h {THRESHOLD_PERCENT}% 이상 상승", ""]

    for i, coin in enumerate(surging_coins, 1):
        symbol = coin["symbol"].replace("USDT", "")
        price = float(coin["last_price"])
        change = coin["change_percent"]

        if price >= 1000:
            price_str = f"${price:,.2f}"
        elif price >= 1:
            price_str = f"${price:.4f}"
        else:
            price_str = f"${price:.6f}"

        lines.append(f"{i}. {symbol} | {price_str} | +{change:.2f}%")

    lines.append("")
    lines.append(f"총 {len(surging_coins)}개 급등 코인 발견")

    message_text = "\n".join(lines)

    # 카카오톡 나에게 보내기 API
    url = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
    headers = {"Authorization": f"Bearer {token['access_token']}"}
    data = {
        "template_object": json.dumps({
            "object_type": "text",
            "text": message_text,
            "link": {
                "web_url": "https://www.binance.com/en/futures",
                "mobile_web_url": "https://www.binance.com/en/futures",
            },
            "button_title": "바이낸스 선물 열기",
        })
    }

    try:
        response = requests.post(url, headers=headers, data=data, timeout=10)

        if response.status_code == 200:
            print(f"  {GREEN}[카카오] 카카오톡 알림 전송 완료!{RESET}")
            return True
        elif response.status_code == 401:
            # 토큰 만료 → 갱신 시도
            print(f"  {YELLOW}[카카오] 토큰 만료. 갱신 시도 중...{RESET}")
            new_token = refresh_kakao_token()
            if new_token:
                # 갱신된 토큰으로 재시도
                headers["Authorization"] = f"Bearer {new_token['access_token']}"
                retry = requests.post(url, headers=headers, data=data, timeout=10)
                if retry.status_code == 200:
                    print(f"  {GREEN}[카카오] 카카오톡 알림 전송 완료! (토큰 갱신 후){RESET}")
                    return True
                else:
                    print(f"  {RED}[카카오] 재시도 실패: {retry.text}{RESET}")
            else:
                print(f"  {RED}[카카오] 토큰 갱신 실패. kakao_setup.py를 다시 실행하세요.{RESET}")
            return False
        else:
            print(f"  {RED}[카카오] 전송 실패 ({response.status_code}): {response.text}{RESET}")
            return False

    except Exception as e:
        print(f"  {RED}[카카오] 전송 오류: {e}{RESET}")
        return False


def is_kakao_configured():
    """카카오톡 알림 설정 여부 확인"""
    return os.path.exists(TOKEN_FILE) and load_kakao_token() is not None


# ─────────────────────────────────────────────
# 바이낸스 API
# ─────────────────────────────────────────────
def check_response_valid(response):
    """API 응답이 유효한 JSON인지 확인 (네트워크 차단 감지)"""
    content_type = response.headers.get("Content-Type", "")
    if "text/html" in content_type or response.text.strip().startswith("<!DOCTYPE"):
        print(f"{RED}[오류] 바이낸스 API 접속이 차단되었습니다.{RESET}")
        print(f"{YELLOW}  현재 네트워크에서 바이낸스 접속이 제한되고 있습니다.{RESET}")
        print(f"{YELLOW}  다음 방법을 시도해보세요:{RESET}")
        print(f"{YELLOW}    1. VPN을 사용하여 접속{RESET}")
        print(f"{YELLOW}    2. 모바일 핫스팟 등 다른 네트워크 사용{RESET}")
        print(f"{YELLOW}    3. 집 네트워크에서 실행{RESET}")
        return False
    return True


def get_futures_symbols():
    """바이낸스 USDT-M 선물 거래 가능한 심볼 목록 조회"""
    url = f"{BASE_URL}/fapi/v1/exchangeInfo"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        if not check_response_valid(response):
            return set()

        data = response.json()

        symbols = set()
        for s in data.get("symbols", []):
            if s.get("status") == "TRADING" and s.get("quoteAsset") == "USDT":
                symbols.add(s["symbol"])

        return symbols
    except requests.RequestException as e:
        print(f"{RED}[오류] 거래소 정보 조회 실패: {e}{RESET}")
        return set()


def get_24hr_tickers():
    """모든 선물 코인의 24시간 가격 변동 데이터 조회"""
    url = f"{BASE_URL}/fapi/v1/ticker/24hr"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        if not check_response_valid(response):
            return []

        return response.json()
    except requests.RequestException as e:
        print(f"{RED}[오류] 24시간 시세 조회 실패: {e}{RESET}")
        return []


def get_delist_symbols():
    """상장폐지 예정 심볼 목록 조회

    바이낸스 /fapi/v1/dlistSchedule 엔드포인트 사용.
    응답이 없거나 오류 시에는 빈 set 반환 (안전하게 통과).
    """
    url = f"{BASE_URL}/fapi/v1/dlistSchedule"
    try:
        response = requests.get(url, timeout=10)

        if not check_response_valid(response):
            return set()

        if response.status_code != 200:
            return set()

        data = response.json()
        delist_symbols = set()
        for item in data:
            for symbol in item.get("symbols", []):
                delist_symbols.add(symbol)

        return delist_symbols
    except (requests.RequestException, ValueError):
        return set()


def get_daily_candle(symbol, limit=2):
    """전일 일봉 데이터 조회 (UTC 00:00 기준)

    바이낸스 kline 응답 형식:
    [open_time, open, high, low, close, volume, close_time, ...]
    """
    url = f"{BASE_URL}/fapi/v1/klines"
    params = {
        "symbol": symbol,
        "interval": "1d",
        "limit": limit,   # 2개: [전일 일봉, 오늘 일봉(진행중)]
    }
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()

        if not check_response_valid(response):
            return None

        return response.json()
    except requests.RequestException:
        return None


def analyze_candles(symbol):
    """일봉 데이터 종합 분석

    100개 일봉을 가져와서 다음을 분석:
    1. 전일 양봉 여부
    2. 이동평균선 배열 (7일, 25일, 99일)로 우하향 판단

    이동평균선 역배열 (7MA < 25MA < 99MA) = 하락 추세
    """
    candles = get_daily_candle(symbol, limit=100)

    if not candles or len(candles) < 100:
        return None

    # 종가 리스트 추출 (오늘 진행중 일봉 제외)
    closes = [float(c[4]) for c in candles[:-1]]

    # ── 전일 양봉 분석 ──
    prev_candle = candles[-2]
    prev_open = float(prev_candle[1])
    prev_close = float(prev_candle[4])

    # ── 이동평균선 계산 (최근 종가 기준) ──
    ma7 = sum(closes[-7:]) / 7
    ma25 = sum(closes[-25:]) / 25
    ma99 = sum(closes[-99:]) / 99

    # 역배열 여부: 7MA < 25MA < 99MA = 하락 추세
    is_downtrend = ma7 < ma25 < ma99

    return {
        # 전일 양봉
        "prev_bullish": prev_close > prev_open,
        "prev_open": prev_open,
        "prev_close": prev_close,
        "prev_change_pct": ((prev_close - prev_open) / prev_open) * 100,
        # 이동평균선
        "ma7": ma7,
        "ma25": ma25,
        "ma99": ma99,
        "is_downtrend": is_downtrend,
        # 시그널 타입
        "signal": "A" if is_downtrend else "B",
    }


# ─────────────────────────────────────────────
# 급등 코인 분석
# ─────────────────────────────────────────────
def find_surging_coins(tickers, futures_symbols, delist_symbols):
    """급등 코인 필터링

    조건:
    1. 24시간 변동률 >= THRESHOLD_PERCENT (40%)
    2. 상장폐지 예정 코인 제외
    3. 전일 일봉 양봉 마감 (종가 > 시가, UTC 00:00 기준)

    시그널 분류:
    A: 원래 우하향(MA 역배열)이던 코인이 급등 → 되돌림 숏 유력
    B: 우하향은 아니지만 급등 + 전일 양봉 → 고점 후 하락 전환 모니터링
    """
    candidates = []

    # 1차 필터: 24시간 변동률 기준
    for ticker in tickers:
        symbol = ticker.get("symbol", "")

        if symbol not in futures_symbols:
            continue

        try:
            change_percent = float(ticker.get("priceChangePercent", 0))
        except (ValueError, TypeError):
            continue

        if change_percent >= THRESHOLD_PERCENT:
            candidates.append({
                "symbol": symbol,
                "last_price": ticker.get("lastPrice", "0"),
                "change_percent": change_percent,
                "high_price": ticker.get("highPrice", "0"),
                "low_price": ticker.get("lowPrice", "0"),
                "volume": ticker.get("quoteVolume", "0"),
            })

    if not candidates:
        return []

    print(f"  {CYAN}1차 필터 통과 (24h {THRESHOLD_PERCENT}%↑): {len(candidates)}개{RESET}")

    # 2차 필터: 상장폐지 예정 코인 제외
    safe_candidates = []
    for coin in candidates:
        if coin["symbol"] in delist_symbols:
            print(f"  {RED}  ✗ {coin['symbol']}: 상장폐지 예정 → 제외{RESET}")
        else:
            safe_candidates.append(coin)

    if not safe_candidates:
        print(f"  {YELLOW}2차 필터 후 남은 코인 없음 (전부 상장폐지 예정){RESET}")
        return []

    print(f"  {CYAN}2차 필터 통과 (상장폐지 제외): {len(safe_candidates)}개{RESET}")

    # 3차 필터: 전일 양봉 + 이동평균선 분석
    print(f"  {CYAN}3차 필터: 일봉 분석 중 (전일 양봉 + MA 배열)...{RESET}")
    surging = []

    for coin in safe_candidates:
        symbol = coin["symbol"]
        analysis = analyze_candles(symbol)

        if not analysis:
            print(f"  {YELLOW}  ✗ {symbol}: 일봉 데이터 부족 → 제외{RESET}")
            time.sleep(0.1)
            continue

        if not analysis["prev_bullish"]:
            print(f"  {YELLOW}  ✗ {symbol}: 전일 음봉 → 제외{RESET}")
            time.sleep(0.1)
            continue

        # 전일 양봉 통과 → 시그널 분류
        coin["prev_open"] = analysis["prev_open"]
        coin["prev_close"] = analysis["prev_close"]
        coin["prev_change_pct"] = analysis["prev_change_pct"]
        coin["ma7"] = analysis["ma7"]
        coin["ma25"] = analysis["ma25"]
        coin["ma99"] = analysis["ma99"]
        coin["is_downtrend"] = analysis["is_downtrend"]
        coin["signal"] = analysis["signal"]

        if analysis["is_downtrend"]:
            print(f"  {GREEN}  ✓ {symbol}: 시그널 A (우하향 + 급등 = 되돌림 숏 유력){RESET}")
        else:
            print(f"  {GREEN}  ✓ {symbol}: 시그널 B (급등 + 양봉 = 하락 전환 모니터링){RESET}")

        surging.append(coin)
        time.sleep(0.1)

    # 시그널 A 우선, 그 안에서 변동률 내림차순
    surging.sort(key=lambda x: (x["signal"] != "A", -x["change_percent"]))
    print(f"  {GREEN}3차 필터 통과: {len(surging)}개 (A: {sum(1 for s in surging if s['signal'] == 'A')}개, B: {sum(1 for s in surging if s['signal'] == 'B')}개){RESET}")
    return surging


# ─────────────────────────────────────────────
# 터미널 출력
# ─────────────────────────────────────────────
def print_header():
    """헤더 출력"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print()
    print(f"{BOLD}{CYAN}{'=' * 55}{RESET}")
    print(f"{BOLD}{CYAN}  바이낸스 선물 급등주 모니터링{RESET}")
    print(f"{BOLD}{CYAN}  {now}{RESET}")
    print(f"{BOLD}{CYAN}  기준: 24시간 동안 {THRESHOLD_PERCENT}% 이상 상승{RESET}")
    print(f"{BOLD}{CYAN}{'=' * 55}{RESET}")


def print_surging_coins(surging_coins):
    """급등 코인 결과 출력"""
    if not surging_coins:
        print(f"\n  {YELLOW}급등 코인이 없습니다.{RESET}")
        print(f"  {YELLOW}(24시간 동안 {THRESHOLD_PERCENT}% 이상 상승한 코인 없음){RESET}")
        return

    signal_a_coins = [c for c in surging_coins if c.get("signal") == "A"]
    signal_b_coins = [c for c in surging_coins if c.get("signal") == "B"]
    count = len(surging_coins)

    print(f"\n  {RED}{BOLD}급등 코인 발견! ({count}개){RESET}")

    # ── 시그널 A 출력 ──
    if signal_a_coins:
        print()
        print(f"  {RED}{BOLD}{'=' * 60}{RESET}")
        print(f"  {RED}{BOLD}  [시그널 A] 숏 진입 강력 추천 - {len(signal_a_coins)}개{RESET}")
        print(f"  {RED}{BOLD}{'=' * 60}{RESET}")
        print(f"  {RED}  이 코인은 이미 장기 하락 추세(MA 역배열)에 있습니다.{RESET}")
        print(f"  {RED}  일시적인 급등일 가능성이 매우 높으며,{RESET}")
        print(f"  {RED}  급등분이 빠지면서 다시 하락 추세로 복귀할 확률이 높습니다.{RESET}")
        print(f"  {RED}  → 숏 포지션 적극 고려 대상{RESET}")
        print(f"  {'─' * 60}")
        print(f"  {BOLD}{'#':>3} | {'코인':<14} | {'현재가':>12} | {'24h 변동률':>10}{RESET}")
        print(f"  {'─' * 60}")

        for i, coin in enumerate(signal_a_coins, 1):
            price = float(coin["last_price"])
            change = coin["change_percent"]
            price_str = _format_price(price)
            print(f"  {GREEN}{i:>3} | {coin['symbol']:<14} | {price_str:>12} | {RED}{BOLD}+{change:.2f}%{RESET}")

        print(f"  {'─' * 60}")

        # 시그널 A 상세 정보
        print(f"\n  {BOLD}[시그널 A 상세 정보]{RESET}")
        for coin in signal_a_coins:
            _print_coin_detail(coin)

    # ── 시그널 B 출력 ──
    if signal_b_coins:
        print()
        print(f"  {YELLOW}{BOLD}{'=' * 60}{RESET}")
        print(f"  {YELLOW}{BOLD}  [시그널 B] 관심 종목 - 추이 관찰 필요 - {len(signal_b_coins)}개{RESET}")
        print(f"  {YELLOW}{BOLD}{'=' * 60}{RESET}")
        print(f"  {YELLOW}  아직 장기 하락 추세는 아니지만, 급등이 발생한 코인입니다.{RESET}")
        print(f"  {YELLOW}  급등 후 거래량이 줄고 고점이 낮아지기 시작하면{RESET}")
        print(f"  {YELLOW}  하락 전환 신호일 수 있습니다.{RESET}")
        print(f"  {YELLOW}  → 아직 숏 진입은 이르며, 추이를 유의깊게 지켜봐야 합니다.{RESET}")
        print(f"  {'─' * 60}")
        print(f"  {BOLD}{'#':>3} | {'코인':<14} | {'현재가':>12} | {'24h 변동률':>10}{RESET}")
        print(f"  {'─' * 60}")

        for i, coin in enumerate(signal_b_coins, 1):
            price = float(coin["last_price"])
            change = coin["change_percent"]
            price_str = _format_price(price)
            print(f"  {GREEN}{i:>3} | {coin['symbol']:<14} | {price_str:>12} | {YELLOW}{BOLD}+{change:.2f}%{RESET}")

        print(f"  {'─' * 60}")

        # 시그널 B 상세 정보
        print(f"\n  {BOLD}[시그널 B 상세 정보]{RESET}")
        for coin in signal_b_coins:
            _print_coin_detail(coin)


def _format_price(price):
    """가격 포맷팅 (소수점 자릿수 자동 조정)"""
    if price >= 1000:
        return f"${price:,.2f}"
    elif price >= 1:
        return f"${price:.4f}"
    else:
        return f"${price:.6f}"


def _print_coin_detail(coin):
    """개별 코인 상세 정보 출력"""
    symbol = coin["symbol"]
    signal = coin.get("signal", "?")
    high = float(coin["high_price"])
    low = float(coin["low_price"])
    vol = float(coin["volume"])

    if signal == "A":
        print(f"  {RED}{BOLD}{symbol}{RESET}")
    else:
        print(f"  {YELLOW}{BOLD}{symbol}{RESET}")

    print(f"    고가: ${high:,.6f} | 저가: ${low:,.6f}")
    print(f"    거래대금: ${vol:,.0f} USDT")

    # 전일 일봉 정보
    if "prev_open" in coin:
        prev_open = coin["prev_open"]
        prev_close = coin["prev_close"]
        prev_pct = coin["prev_change_pct"]
        print(f"    {GREEN}전일 양봉: 시가 ${prev_open:,.6f} → 종가 ${prev_close:,.6f} (+{prev_pct:.2f}%){RESET}")

    # 이동평균선 정보
    if "ma7" in coin:
        ma7, ma25, ma99 = coin["ma7"], coin["ma25"], coin["ma99"]
        if coin.get("is_downtrend"):
            print(f"    {RED}MA 역배열 (하락추세 확인): 7일({ma7:.4f}) < 25일({ma25:.4f}) < 99일({ma99:.4f}){RESET}")
            print(f"    {RED}→ 장기 하락 흐름 속 일시적 급등. 되돌림 가능성 매우 높음{RESET}")
        else:
            print(f"    MA: 7일({ma7:.4f}) | 25일({ma25:.4f}) | 99일({ma99:.4f})")
            print(f"    {YELLOW}→ 하락 추세 미확인. 고점/거래량 변화를 지켜볼 것{RESET}")

    print()


def print_footer():
    """다음 체크 안내 출력"""
    minutes = CHECK_INTERVAL // 60
    print(f"  {YELLOW}다음 체크: {minutes}분 후...{RESET}")
    print(f"  {YELLOW}(종료: Ctrl+C){RESET}")
    print()


# ─────────────────────────────────────────────
# 메인 실행
# ─────────────────────────────────────────────
def run_monitor():
    """메인 모니터링 루프"""
    print(f"\n{BOLD}{GREEN}바이낸스 선물 급등주 모니터링을 시작합니다!{RESET}")
    print(f"{GREEN}모니터링 주기: {CHECK_INTERVAL // 60}분{RESET}")
    print(f"{GREEN}급등 기준: 24시간 {THRESHOLD_PERCENT}% 이상 상승{RESET}")

    # 카카오톡 알림 상태 확인
    kakao_enabled = is_kakao_configured()
    if kakao_enabled:
        print(f"{GREEN}카카오톡 알림: ON{RESET}")
    else:
        print(f"{YELLOW}카카오톡 알림: OFF (kakao_setup.py를 실행하면 활성화됩니다){RESET}")

    # 최초 선물 심볼 목록 조회
    print(f"\n{CYAN}선물 거래 가능 심볼 목록 조회 중...{RESET}")
    futures_symbols = get_futures_symbols()

    if not futures_symbols:
        print(f"{RED}선물 심볼 목록을 가져올 수 없습니다. 프로그램을 종료합니다.{RESET}")
        return

    print(f"{GREEN}총 {len(futures_symbols)}개 USDT-M 선물 심볼 로드 완료{RESET}")

    while True:
        try:
            # 상장폐지 예정 심볼 조회
            delist_symbols = get_delist_symbols()
            if delist_symbols:
                print(f"{YELLOW}상장폐지 예정: {', '.join(delist_symbols)}{RESET}")

            # 24시간 시세 데이터 조회
            tickers = get_24hr_tickers()

            if not tickers:
                print(f"{RED}시세 데이터를 가져올 수 없습니다. 다음 주기에 재시도합니다.{RESET}")
            else:
                # 급등 코인 탐지
                surging = find_surging_coins(tickers, futures_symbols, delist_symbols)

                # 터미널 출력
                print_header()
                print_surging_coins(surging)
                print_footer()

                # 카카오톡 알림 (급등 코인이 있을 때만)
                if surging and is_kakao_configured():
                    send_kakao_message(surging)

            # 다음 체크까지 대기
            time.sleep(CHECK_INTERVAL)

        except KeyboardInterrupt:
            print(f"\n\n{YELLOW}{BOLD}모니터링을 종료합니다. 안녕히 가세요!{RESET}\n")
            break
        except Exception as e:
            print(f"{RED}[예상치 못한 오류] {e}{RESET}")
            print(f"{YELLOW}60초 후 재시도합니다...{RESET}")
            time.sleep(60)


if __name__ == "__main__":
    run_monitor()
