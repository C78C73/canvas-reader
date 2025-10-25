# canvas-reader

A small tool to capture a screen region, run Tesseract OCR, and optionally ask an AI for an answer.

Features
- Interactive region capture (move mouse to top-left and bottom-right and press Enter).
- Preview GUI showing captured image and OCR text.
- Buttons: Copy, Search, Ask AI (cloud/local), Retry, Close.
- Automated pipeline: reuse last capture region and run capture -> OCR -> AI -> save outputs (`--auto`).

Requirements
- Python 3.10+ recommended.
- Windows: Tesseract installed and accessible. Update the path in `screen_ocr.py` if needed:
	```python
	pytesseract.pytesseract.tesseract_cmd = r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
	```

Install base Python deps in your virtualenv:

```powershell
.\ThisIsMyVenv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Notes on optional packages
- `llama-cpp-python` and `gpt4all` are optional. Install them only if you want local model support.
- `openai` is optional; set `OPENAI_API_KEY` environment variable to use OpenAI cloud from the GUI.

Recommended local-model setup for your machine (16GB RAM + RTX 4060)
- You can run small/medium models locally without killing your PC by using quantized GGML models or using a 7B FP16 model on GPU.
- Recommendation: start with a quantized Mistral-7B or Llama-2-7B ggml model and run it via `llama-cpp-python` (CPU quantized mode) or via the GPU-enabled bindings if available. This gives good quality while being conservative with VRAM.

Quick start for automated pipeline
- First run once interactively to select the capture region (this saves `.last_bbox.json`):
```powershell
python .\screen_ocr.py
```
- Then run automated (it will reuse the last saved region, ask AI, and save outputs):
```powershell
python .\screen_ocr.py --auto
```
- Outputs are saved in `outputs/<timestamp>/` containing `capture.png`, `ocr.txt`, and `ai_answer.txt` (if AI was used).

Local model integration
- To add local AI (llama-cpp-python):
	- pip install llama-cpp-python
	- download a GGML-converted model (e.g., `ggml-mistral-7b-q4.bin`) and place it under `C:\\models\\`
	- modify `ask_ai()` in `screen_ocr.py` to call the local runtime (or set environment variable to detect it).

Safety and resource notes
- GPU memory: For your RTX 4060 (8GB VRAM), prefer 7B quantized models or use CPU quantized models to avoid OOM. Running 13B+ on GPU will likely OOM.
- CPU memory: Quantized GGML 7B models often fit into ~8-12GB; keep an eye on system memory when running.

If you want, I can:
- Add a built-in local-model detection path (auto use `llama-cpp-python` if a model file is present).
- Add a small script to download a recommended quantized model into `C:\\models`.
- Implement a GUI option to tune model path and parameters.

Which of those would you like next?

