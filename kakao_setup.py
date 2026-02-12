#!/usr/bin/env python3
"""
카카오톡 API 토큰 발급 도우미
- 카카오 개발자 앱의 REST API 키를 입력하면
- 인증 URL 생성 → 인가 코드 입력 → 토큰 발급 → .env 파일 저장
- 한 번만 실행하면 됩니다.
"""

import requests
import json
import os

REDIRECT_URI = "https://example.com/oauth"
ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
TOKEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kakao_token.json")

# ANSI 색상
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"


def save_env(rest_api_key):
    """REST API 키를 .env 파일에 저장"""
    env_data = {}

    # 기존 .env 파일이 있으면 읽기
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, "r") as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    key, value = line.split("=", 1)
                    env_data[key.strip()] = value.strip()

    env_data["KAKAO_REST_API_KEY"] = rest_api_key

    with open(ENV_FILE, "w") as f:
        for key, value in env_data.items():
            f.write(f"{key}={value}\n")


def save_token(token_data):
    """토큰 정보를 kakao_token.json에 저장"""
    with open(TOKEN_FILE, "w") as f:
        json.dump(token_data, f, indent=2, ensure_ascii=False)


def get_access_token(rest_api_key, auth_code):
    """인가 코드로 액세스 토큰 발급"""
    url = "https://kauth.kakao.com/oauth/token"
    data = {
        "grant_type": "authorization_code",
        "client_id": rest_api_key,
        "redirect_uri": REDIRECT_URI,
        "code": auth_code,
    }
    response = requests.post(url, data=data)
    return response.json()


def refresh_access_token(rest_api_key, refresh_token):
    """리프레시 토큰으로 액세스 토큰 갱신"""
    url = "https://kauth.kakao.com/oauth/token"
    data = {
        "grant_type": "refresh_token",
        "client_id": rest_api_key,
        "refresh_token": refresh_token,
    }
    response = requests.post(url, data=data)
    return response.json()


def test_send_message(access_token):
    """테스트 메시지 전송 (나에게 보내기)"""
    url = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
    headers = {"Authorization": f"Bearer {access_token}"}
    data = {
        "template_object": json.dumps({
            "object_type": "text",
            "text": "[크립토 모니터] 카카오톡 알림 설정이 완료되었습니다! 급등 코인 발견 시 이곳으로 알림이 전송됩니다.",
            "link": {
                "web_url": "https://www.binance.com",
                "mobile_web_url": "https://www.binance.com",
            },
        })
    }
    response = requests.post(url, headers=headers, data=data)
    return response


def main():
    print()
    print(f"{BOLD}{CYAN}{'=' * 55}{RESET}")
    print(f"{BOLD}{CYAN}  카카오톡 API 토큰 발급 도우미{RESET}")
    print(f"{BOLD}{CYAN}{'=' * 55}{RESET}")
    print()

    # ── Step 1: REST API 키 입력 ──
    print(f"{BOLD}[Step 1] 카카오 REST API 키 입력{RESET}")
    print(f"{YELLOW}  developers.kakao.com → 내 애플리케이션 → 앱 키 에서 확인{RESET}")
    print()
    rest_api_key = input(f"  REST API 키: ").strip()

    if not rest_api_key:
        print(f"{RED}  API 키를 입력해주세요.{RESET}")
        return

    save_env(rest_api_key)
    print(f"{GREEN}  ✓ API 키가 .env 파일에 저장되었습니다.{RESET}")
    print()

    # ── Step 2: 인증 URL 생성 ──
    print(f"{BOLD}[Step 2] 카카오 로그인 인증{RESET}")
    auth_url = (
        f"https://kauth.kakao.com/oauth/authorize"
        f"?client_id={rest_api_key}"
        f"&redirect_uri={REDIRECT_URI}"
        f"&response_type=code"
        f"&scope=talk_message"
    )
    print(f"{YELLOW}  아래 URL을 브라우저에 붙여넣고 접속하세요:{RESET}")
    print()
    print(f"  {CYAN}{auth_url}{RESET}")
    print()
    print(f"{YELLOW}  → 카카오 로그인 & 동의 후 리다이렉트된 페이지 URL에서{RESET}")
    print(f"{YELLOW}    'code=' 뒤의 값을 복사하세요{RESET}")
    print(f"{YELLOW}    예: https://example.com/oauth?code={BOLD}ABCDEFG123{RESET}")
    print()
    auth_code = input(f"  인가 코드(code): ").strip()

    if not auth_code:
        print(f"{RED}  인가 코드를 입력해주세요.{RESET}")
        return

    # ── Step 3: 토큰 발급 ──
    print()
    print(f"{BOLD}[Step 3] 액세스 토큰 발급 중...{RESET}")
    token_data = get_access_token(rest_api_key, auth_code)

    if "access_token" not in token_data:
        print(f"{RED}  토큰 발급 실패: {token_data}{RESET}")
        print(f"{YELLOW}  인가 코드가 만료되었을 수 있습니다. 다시 시도해주세요.{RESET}")
        return

    save_token(token_data)
    print(f"{GREEN}  ✓ 토큰이 kakao_token.json에 저장되었습니다.{RESET}")
    print(f"{GREEN}  ✓ 액세스 토큰: {token_data['access_token'][:20]}...{RESET}")
    print()

    # ── Step 4: 테스트 메시지 ──
    print(f"{BOLD}[Step 4] 테스트 메시지 전송 중...{RESET}")
    result = test_send_message(token_data["access_token"])

    if result.status_code == 200:
        print(f"{GREEN}  ✓ 카카오톡으로 테스트 메시지가 전송되었습니다!{RESET}")
        print(f"{GREEN}  ✓ 카카오톡을 확인해보세요.{RESET}")
    else:
        print(f"{RED}  테스트 메시지 전송 실패: {result.text}{RESET}")
        print(f"{YELLOW}  카카오 로그인 → 동의항목에서 '카카오톡 메시지 전송'을 활성화했는지 확인하세요.{RESET}")

    print()
    print(f"{BOLD}{CYAN}{'=' * 55}{RESET}")
    print(f"{GREEN}  설정 완료! 이제 monitor.py를 실행하면{RESET}")
    print(f"{GREEN}  급등 코인 발견 시 카카오톡으로 알림이 전송됩니다.{RESET}")
    print(f"{BOLD}{CYAN}{'=' * 55}{RESET}")
    print()


if __name__ == "__main__":
    main()
