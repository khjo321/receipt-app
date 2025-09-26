import google.generativeai as genai
import os
import json
import re

# -----------------
# 1. 제미나이 API 키 설정
# -----------------
API_KEY = "AIzaSyBIPjxLbk5IqPdgvPOzE0rVg2sqLFWYr1s"
genai.configure(api_key=API_KEY)

# -----------------
# 2. 텍스트 파일에서 영수증 내용 읽기
# -----------------
file_path = "receipt_text.txt"
try:
    with open(file_path, 'r', encoding='utf-8') as file:
        receipt_text = file.read()

except FileNotFoundError:
    print(f"오류: '{file_path}' 파일을 찾을 수 없습니다. 파일 이름이나 경로를 다시 확인해주세요.")
    exit()

except (PermissionError, IsADirectoryError) as e:
    print(f"오류: 파일에 접근할 수 없습니다. '{file_path}'에 대한 권한을 확인해주세요.")
    exit()

except Exception as e:
    print(f"알 수 없는 오류가 발생했습니다: {e}")
    exit()

# -----------------
# 3. 제미나이에게 보낼 지시(프롬프트) 만들기
# -----------------
prompt = f"""
아래 영수증 텍스트를 분석하여, 다음 정보를 JSON 형식으로 정리해줘.

- "date": 영수증의 날짜를 "YYYY-MM-DD" 형식으로
- "store": 상호명을 정확하게
- "items": 영수증의 모든 품목을 이름과 가격을 포함한 리스트 형식으로
- "amount": 총 결제 금액을 숫자만
- "category": 항목을 "식비", "교통비", "생활용품", "기타" 중 하나로 분류

영수증 텍스트:
{receipt_text}
"""

# -----------------
# 4. 제미나이 모델에 요청 보내기
# -----------------
model = genai.GenerativeModel('models/gemini-1.5-pro-latest') 

try:
    response = model.generate_content(prompt)
    response_text = response.text.strip()

    # 정규 표현식을 사용해 텍스트 내의 JSON 객체만 찾아냅니다.
    json_match = re.search(r'```json\n(.*)\n```', response_text, re.DOTALL)
    
    if json_match:
        json_str = json_match.group(1).strip()
        result_json = json.loads(json_str)
        
        print("--- 제미나이가 분석한 최종 결과 ---")
        print(json.dumps(result_json, indent=4, ensure_ascii=False))

    else:
        # JSON 블록을 찾지 못하면 전체 텍스트를 출력합니다.
        print("--- 제미나이의 원본 텍스트 응답 ---")
        print(response_text)
        print("\n⚠️ 경고: JSON 형식이 포함되지 않았습니다.")

except Exception as e:
    print(f"오류가 발생했습니다: {e}")