
import google.generativeai as genai
import os

# -----------------
# 1. 제미나이 API 키 설정
# -----------------
# 발급받은 제미나이 API 키를 여기에 붙여넣으세요.
API_KEY = "AIzaSyBIPjxLbk5IqPdgvPOzE0rVg2sqLFWYr1s"
genai.configure(api_key=API_KEY)

# -----------------
# 2. 사용 가능한 모델 목록 가져오기
# -----------------
print("--- 사용 가능한 모델 목록 ---")
try:
    for m in genai.list_models():
        # 'generateContent' 기능을 지원하는 모델만 필터링합니다.
        if 'generateContent' in m.supported_generation_methods:
            print(f"모델 이름: {m.name}")

except Exception as e:
    print(f"오류가 발생했습니다: {e}")