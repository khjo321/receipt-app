import os
import json
import re
import sys
from google.cloud import vision
import google.generativeai as genai

# -----------------
# 1. API 인증 정보 설정
# -----------------
# Gemini API 키를 여기에 붙여넣으세요.
GEMINI_API_KEY = "AIzaSyBIPjxLbk5IqPdgvPOzE0rVg2sqLFWYr1s"
genai.configure(api_key=GEMINI_API_KEY)

# Vision API 서비스 계정 키 파일 경로를 설정하세요.
# 파일은 스크립트와 같은 폴더에 있어야 합니다.
os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = 'receipt-app-vision-key.json'

# -----------------
# 2. Vision API 클라이언트 초기화
# -----------------
vision_client = vision.ImageAnnotatorClient()

# -----------------
# 3. 텍스트 정제 함수
# -----------------
def clean_text(text):
    cleaned_text = re.sub(r'[|]', '', text)
    cleaned_text = re.sub(r'\s+', ' ', cleaned_text).strip()
    return cleaned_text

# -----------------
# 4. 전체 영수증 처리 워크플로우
# -----------------
def process_receipt(image_path):
    print(f"--- '{image_path}' 영수증 분석을 시작합니다 ---")

    # A. Vision API로 이미지에서 텍스트 추출
    try:
        with open(image_path, "rb") as image_file:
            content = image_file.read()
        
        image = vision.Image(content=content)
        response = vision_client.document_text_detection(image=image)
        full_text = response.full_text_annotation.text
        
        print("✅ Vision API로 텍스트 추출 성공!")

    except FileNotFoundError:
        print(f"오류: '{image_path}' 파일을 찾을 수 없습니다. 파일 이름을 확인해주세요.")
        return

    # B. 추출된 텍스트 정제
    cleaned_text = clean_text(full_text)
    print("✅ 텍스트 정제 성공!")
    
    # C. Gemini에게 분석 요청
    prompt = f"""
    아래 영수증 텍스트를 분석하여, 다음 정보를 JSON 형식으로 정리해줘.
    - "date": 영수증의 날짜를 "YYYY-MM-DD" 형식으로
    - "store": 상호명을 정확하게
    - "items": 영수증의 모든 품목을 이름과 가격을 포함한 리스트 형식으로
    - "amount": 총 결제 금액을 숫자만
    - "category": 항목을 "식비", "교통비", "생활용품", "기타" 중 하나로 분류
    영수증 텍스트:
    {cleaned_text}
    """
    
    gemini_model = genai.GenerativeModel('models/gemini-2.5-pro')
    try:
        response = gemini_model.generate_content(prompt)
        json_str = response.text.replace('```json\n', '').replace('```', '').strip()
        result_json = json.loads(json_str)

        print("✅ Gemini AI 분석 성공!")
        return result_json

    except Exception as e:
        print(f"제미나이 호출 중 오류 발생: {e}")
        return None

# -----------------
# 5. 스크립트 실행
# -----------------
if __name__ == "__main__":
    # 여러분의 영수증 이미지 파일 이름을 여기에 입력하세요.
    image_to_process = "receipt_sample.jpg" 
    
    final_data = process_receipt(image_to_process)
    
    if final_data:
        # 최종 결과를 파일로 저장
        output_file_name = "receipt_data.json"
        with open(output_file_name, 'w', encoding='utf-8') as f:
            json.dump(final_data, f, indent=4, ensure_ascii=False)
        
        print(f"🎉 최종 결과가 '{output_file_name}' 파일에 성공적으로 저장되었습니다.")