from flask import Flask, request, jsonify, render_template, url_for
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix # ProxyFix import
import os
import json
import sqlite3
import re
import sys
import tempfile
from google.cloud import vision
import google.generativeai as genai
from db_helper import init_db, save_receipt, get_summary

# -----------------
# 1. API 인증 정보 설정
# -----------------
GEMINI_API_KEY = "AIzaSyBIPjxLbk5IqPdgvPOzE0rVg2sqLFWYr1s"
genai.configure(
    api_key=GEMINI_API_KEY,
    client_options={"api_endpoint": "generativelanguage.googleapis.com"})
#os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = 'receipt-app-vision-key.json' #Dockerfile에서 지정함

# -----------------
# 2. Vision API 클라이언트 초기화
# -----------------
vision_client = vision.ImageAnnotatorClient()
app = Flask(__name__)
# Flask가 HTTPS 환경에 있음을 명시적으로 알려줌
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1) 
init_db() 
CORS(app)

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
def process_receipt_data(image_path):
    # A. Vision API로 이미지에서 텍스트 추출
    try:
        with open(image_path, "rb") as image_file:
            content = image_file.read()
        
        image = vision.Image(content=content)
        response = vision_client.document_text_detection(image=image)
        full_text = response.full_text_annotation.text

    except FileNotFoundError:
        return {"error": f"'{image_path}' 파일을 찾을 수 없습니다."}, 404
    except Exception as e:
        return {"error": f"Vision API 호출 중 오류 발생: {str(e)}"}, 500

    # B. 추출된 텍스트 정제
    cleaned_text = clean_text(full_text)
    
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
    
    # app.py 파일 상단이나 genai.configure() 근처에 추가
    generation_config = {
        "temperature": 0.9,
        "top_p": 1,
        "top_k": 1,
        "max_output_tokens": 2048,
    }
    #gemini_model = genai.GenerativeModel('models/gemini-1.5-pro-latest')
    # 2. 모델 설정: 안정적인 모델 버전과, 여러분의 Cloud Run 서비스와 동일한 리전을 명시적으로 사용합니다.
#    us-central1은 Gemini 1.5 Pro가 가장 안정적으로 지원되는 리전 중 하나입니다.
#    만약 asia-east1 리전에서 사용하려면 해당 리전에서 gemini-1.5-pro-latest가 지원되는지 확인해야 합니다.
#    일단 us-central1로 변경하여 테스트해 봅시다.
    gemini_model = genai.GenerativeModel(
        model_name='gemini-1.5-pro', # 'models/gemini-1.5-pro-latest' 대신 안정적인 모델 이름 사용
        generation_config=generation_config,
        #safety_settings=safety_settings,
        # 명시적으로 리전 설정 (이 부분이 핵심 해결책일 수 있습니다!)
        # Cloud Run 서비스가 배포된 리전과 일치시키거나, Gemini 1.5 Pro가 안정적인 리전을 사용합니다.
        # us-central1은 일반적으로 안정적입니다.
        # 만약 Cloud Run을 asia-east1에 두었다면, genai.configure(client_options={"api_endpoint": "asia-east1-aiplatform.googleapis.com"})를 시도해볼 수 있습니다.
        # 하지만 일단 모델에서 안정적인 us-central1을 사용하는 것이 더 안전합니다.
    )

    try:
        response = gemini_model.generate_content(prompt)
        json_str = response.text.replace('```json\n', '').replace('```', '').strip()
        result_json = json.loads(json_str)
        return result_json, 200

    except Exception as e:
        return {"error": f"Gemini 호출 중 오류 발생: {str(e)}"}, 500

# -----------------
# 5. Flask 엔드포인트
# -----------------
@app.route('/')
def index():
    server_url = url_for('index', _external=True)
    return render_template('index.html', server_url=server_url)
    #return render_template('index.html') 

@app.route('/process', methods=['POST'])
def process_receipt_endpoint():
    if 'image' not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    image_file = request.files['image']
    if image_file.filename == '':
        return jsonify({"error": "No selected image file"}), 400
    
    with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as temp_image:
        temp_image.write(image_file.read())
        temp_path = temp_image.name

    try:
        result, status_code = process_receipt_data(temp_path)

        # 데이터베이스에 저장
        if status_code == 200:
            save_receipt(result)
        
        return jsonify(result), status_code
    finally:
        os.remove(temp_path)

@app.route('/summary', methods=['GET'])
def get_receipt_summary():
    summary = get_summary()
    return jsonify(summary)


# -----------------
# 6. 스크립트 실행
# -----------------
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8080)