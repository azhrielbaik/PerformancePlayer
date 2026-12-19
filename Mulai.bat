@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.11 -m venv .venv
  if errorlevel 1 goto error
)
.venv\Scripts\python.exe -c "import uvicorn, fastapi, onnxruntime, lap, numpy, PIL, cv2" 2>nul || .venv\Scripts\python.exe -m pip install --timeout 180 -r requirements.txt
if errorlevel 1 goto error
where ffmpeg >nul 2>nul || (echo Instal FFmpeg dan tambahkan ke PATH. & goto error)
where ffprobe >nul 2>nul || (echo Instal FFprobe dan tambahkan ke PATH. & goto error)
if not exist models mkdir models
.venv\Scripts\python.exe -c "from pipeline import MODEL,SHA,hashlib; assert MODEL.is_file() and hashlib.sha256(MODEL.read_bytes()).hexdigest()==SHA" 2>nul
if errorlevel 1 (
  curl.exe --fail --location --retry 3 https://huggingface.co/mobilint/YOLO11n/resolve/main/yolo11n.onnx -o models\download.tmp
  if errorlevel 1 goto error
  move /Y models\download.tmp models\yolo11n.onnx >nul
)
.venv\Scripts\python.exe appearance.py
if errorlevel 1 echo Model OSNet belum siap. Periksa koneksi untuk pemasangan awal atau salin models\osnet.onnx secara manual.
.venv\Scripts\python.exe app.py --open
if not errorlevel 1 exit /b 0
:error
pause
