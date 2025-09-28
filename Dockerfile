# 공식 파이썬 이미지 사용
FROM python:3.9-slim

# 작업 디렉토리 설정
WORKDIR /app

# 의존성 파일 복사 및 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 애플리케이션 파일 복사
COPY . .

# 환경 변수로 서비스 계정 키 파일 위치를 지정
# ENV GOOGLE_APPLICATION_CREDENTIALS=/app/receipt-app-vision-key.json

# 컨테이너가 8080번 포트를 사용한다고 선언
EXPOSE 8080

# 서버 실행 명령어 정의
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "app:app"]