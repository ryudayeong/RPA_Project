import anthropic

# API 키 설정
client = anthropic.Anthropic(
    api_key=""
)

print("--- 클로드 터미널 채팅을 시작합니다 (종료하려면 'q' 입력) ---")

while True:

    user_input = input("\n나: ")
    if user_input.lower() in ["q", "quit", "exit"]:
        break

    try:
        # 메시지 생성 (최신 모델인 claude-3-5-sonnet 사용)
        message = client.messages.create(
            model="claude-3-5-sonnet-20240620",
            max_tokens=2048,
            messages=[{"role": "user", "content": user_input}],
        )
        print(f"\n클로드: {message.content[0].text}")
    except Exception as e:
        print(f"\n오류 발생: {e}")
