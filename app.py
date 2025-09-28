from flask import Flask, request, jsonify, render_template, url_for
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix
import os
import json
import sqlite3
import re
import sys
import tempfile
from google.cloud import vision
# import google.generativeai as genai # 이 라인 삭제!
from db_helper import init_db, save_receipt, get_summary
from google.oauth2 import service_account

# Vertex AI SDK import (필수!)
import vertexai
from vertexai.preview.generative_models import GenerativeModel, Part
import base64 # 이미지 인코딩을 위해 필요 (멀티모달 프롬프트 보낼 때)
import traceback # 오류 디테일 출력을 위해 추가

# -----------------
# 1. API 인증 정보 설정
# -----------------
# 이전 google.generativeai 관련 설정은 모두 삭제합니다. (주석 처리된 부분 포함)
# Vertex AI SDK는 Google Cloud 프로젝트 ID와 서비스 계정(Cloud Run 기본 제공)을 통해 인증합니다.

# -----------------
# 2. Vision API 클라이언트 초기화 (현 상태 유지, 좋습니다)
# -----------------
vision_credentials_json = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS_JSON")

if vision_credentials_json:
    try:
        credentials_info = json.loads(vision_credentials_json)
        credentials = service_account.Credentials.from_service_account_info(credentials_info)
        vision_client = vision.ImageAnnotatorClient(credentials=credentials)
        print("Vision Client initialized using GOOGLE_APPLICATION_CREDENTIALS_JSON.")
    except (json.JSONDecodeError, Exception) as e:
        print(f"ERROR: Failed to initialize Vision Client with JSON credentials: {e}")
        vision_client = vision.ImageAnnotatorClient()
else:
    print("WARNING: GOOGLE_APPLICATION_CREDENTIALS_JSON not set. Attempting default credentials (e.g., from GOOGLE_APPLICATION_CREDENTIALS file path or metadata server).")
    vision_client = vision.ImageAnnotatorClient()


app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)
init_db()
CORS(app)


# -----------------
# 3. Vertex AI 초기화 및 Gemini 모델 설정 (가장 중요!)
# -----------------
PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT")
REGION = "us-central1" # Cloud Run 서비스의 리전과 동일하게 설정

if not PROJECT_ID:
    PROJECT_ID = "my-receit-app" # 여러분의 실제 프로젝트 ID로 변경
    sys.stderr.write(f"WARNING: GOOGLE_CLOUD_PROJECT env var not set. Using default for local: {PROJECT_ID}\n") # 로그 추가
    # print(f"WARNING: GOOGLE_CLOUD_PROJECT env var not set. Using default for local: {PROJECT_ID}")

try:
    sys.stderr.write(f"INFO: Attempting to initialize Vertex AI for project {PROJECT_ID} in region {REGION}.\n") # 로그 추가
    vertexai.init(project=PROJECT_ID, location=REGION)
    sys.stderr.write(f"INFO: Vertex AI initialized successfully for project {PROJECT_ID} in region {REGION}.\n") # 로그 추가
    # print(f"Vertex AI initialized for project {PROJECT_ID} in region {REGION}.")
except Exception as e:
    sys.stderr.write(f"ERROR: Failed to initialize Vertex AI: {str(e)}\n") # 로그 추가
    sys.stderr.write(f"DETAIL: {traceback.format_exc()}\n") # 로그 추가
    # print(f"ERROR: Failed to initialize Vertex AI: {e}")
    sys.exit(1)

# Vertex AI GenerativeModel 초기화
# 이제 'google.generativeai' 대신 'vertexai.preview.generative_models'를 사용합니다.
vertex_gemini_model = GenerativeModel("gemini-2.5-pro") # 최신 프리뷰 버전으로 명시

# 이전 google.generativeai 관련 generation_config 및 gemini_model 정의는 모두 삭제합니다.
# (아래 process_receipt_data 함수 내에서 generation_config가 명시되어 있으므로 불필요)
# generation_config = { ... } 블록 삭제
# gemini_model = genai.GenerativeModel(...) 블록 삭제
# 해당 주석들도 삭제

# -----------------
# 4. 텍스트 정제 함수 (현 상태 유지)
# -----------------
def clean_text(text):
    cleaned_text = re.sub(r'[|]', '', text)
    cleaned_text = re.sub(r'\s+', ' ', cleaned_text).strip()
    return cleaned_text

# -----------------
# 5. 전체 영수증 처리 워크플로우 (현 상태 유지, 이제 vertex_gemini_model 사용)
# -----------------
def process_receipt_data(image_path):
    # A. Vision API로 이미지에서 텍스트 추출 (현 상태 유지)
    try:
        with open(image_path, "rb") as image_file:
            content = image_file.read()

        image = vision.Image(content=content)
        response = vision_client.document_text_detection(image=image)
        full_text = response.full_text_annotation.text

    except FileNotFoundError:
        return {"error": f"'{image_path}' 파일을 찾을 수 없습니다."}, 404
    except Exception as e:
        return {"error": f"Vision API 호출 중 오류 발생: {str(e)}", "detail": traceback.format_exc()}, 500

    # B. 추출된 텍스트 정제 (현 상태 유지)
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

    try:
        response = vertex_gemini_model.generate_content(
            [prompt],
            generation_config={
                "temperature": 0.4,
                "top_p": 1,
                "top_k": 32,
                "max_output_tokens": 2048,
            }
        )
        json_str = response.text.replace('```json\n', '').replace('```', '').strip()

        # ---------- 이 부분을 추가합니다 ----------
        print(f"DEBUG: Raw Gemini response text: {response.text}")
        print(f"DEBUG: Cleaned JSON string (json_str): {json_str}")
        # ------------------------------------------

        result_json = json.loads(json_str)
        return result_json, 200

    except Exception as e:
        return {"error": f"Gemini (Vertex AI) 호출 중 오류 발생: {str(e)}", "detail": traceback.format_exc()}, 500


# -----------------
# 6. Flask 엔드포인트 (현 상태 유지)
# -----------------
@app.route('/')
def index():
    server_url = url_for('index', _external=True)
    return render_template('index.html', server_url=server_url)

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
# 7. 스크립트 실행 (현 상태 유지)
# -----------------
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8080)