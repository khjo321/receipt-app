import os
from google.cloud import vision

# -----------------
# 1. 서비스 계정 키 환경 변수 설정
# -----------------
# 다운로드한 JSON 키 파일의 이름을 입력하세요.
# 파일은 read_receipt.py와 같은 폴더에 있어야 합니다.
os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = 'receipt-app-service-key.json'

# -----------------
# 2. 이미지 파일 경로 설정
# -----------------
# 여러분이 분석할 영수증 이미지 파일의 경로를 입력하세요.
# Vision API는 고화질 이미지도 잘 인식합니다.
image_path = "receipt_sample.jpg"

# -----------------
# 3. Vision API 클라이언트 초기화
# -----------------
try:
    client = vision.ImageAnnotatorClient()
    print("--- Vision API 클라이언트가 성공적으로 연결되었습니다 ---")
    
    with open(image_path, "rb") as image_file:
        content = image_file.read()

    image = vision.Image(content=content)
    
    # 문서 텍스트 감지 기능을 사용합니다.
    response = client.document_text_detection(image=image)
    
    if response.error.message:
        print(f"Vision API 오류 발생: {response.error.message}")
    else:
        full_text = response.full_text_annotation.text
        
        # 추출된 텍스트를 파일에 저장합니다.
        with open('receipt_text.txt', 'w', encoding='utf-8') as f:
            f.write(full_text)
        
        print(f"성공적으로 텍스트를 추출하여 'receipt_text.txt' 파일에 저장했습니다.")
        print("이제 analyze_receipt.py를 실행하여 최종 결과를 확인하세요.")

except FileNotFoundError:
    print(f"오류: '{image_path}' 파일을 찾을 수 없습니다. 파일 이름을 확인해주세요.")
except Exception as e:
    print(f"오류가 발생했습니다: {e}")