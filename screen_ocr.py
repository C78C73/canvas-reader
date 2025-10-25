try:
	from PIL import ImageGrab, Image, ImageTk
except Exception:
	print("Pillow (PIL) is required. Install it in your Python environment: pip install pillow")
	raise
import pytesseract
import pyautogui
import time
import tkinter as tk
from tkinter import scrolledtext, messagebox, filedialog
import webbrowser
import argparse
import io
import sys
import os
import threading
import atexit
import json
from datetime import datetime

# AI config file
AI_CONFIG = os.path.join(os.path.dirname(__file__), '.ai_config.json')


def load_ai_config():
	try:
		with open(AI_CONFIG, 'r', encoding='utf-8') as f:
			return json.load(f)
	except Exception:
		return {}


def find_local_model():
	"""Search common locations for a local GGML/GPT4All model and return the path or None."""
	cfg = load_ai_config()
	# 1) explicit config
	p = cfg.get('model_path')
	if p and os.path.exists(p):
		return p
	# 2) env var
	p = os.environ.get('MODEL_PATH')
	if p and os.path.exists(p):
		return p
	# 3) common paths
	candidates = [
		os.path.join(os.path.dirname(__file__), 'models', 'ggml-mistral-7b-q4.bin'),
		r'C:\models\ggml-mistral-7b-q4.bin',
		r'C:\models\ggml-vicuna-7b-q4.bin',
		os.path.join(os.path.dirname(__file__), 'models'),
	]
	for c in candidates:
		if os.path.isfile(c):
			return c
	# lastly, search outputs or current dir for *.bin
	for root, dirs, files in os.walk(os.path.dirname(__file__)):
		for fn in files:
			if fn.endswith('.bin') and 'ggml' in fn:
				return os.path.join(root, fn)
	return None


def save_ai_config(cfg: dict):
	try:
		with open(AI_CONFIG, 'w', encoding='utf-8') as f:
			json.dump(cfg, f)
	except Exception:
		pass

# --- CONFIG ---
# For Windows, tell Python where tesseract.exe lives
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def show_results_gui(pil_img, text):
	"""Show a simple GUI with the captured image and extracted text.

	Buttons:
	- Copy: copy text to clipboard
	- Search: open default browser searching the text on Google
	- Local Model: placeholder to call a local model (not implemented)
	- Close: close the window
	"""
	root = tk.Tk()
	root.title("Screen OCR Results")

	# Image preview
	img_frame = tk.Frame(root)
	img_frame.pack(padx=8, pady=8)

	# Resize image for preview if too large
	max_w, max_h = 800, 600
	w, h = pil_img.size
	scale = min(1.0, max_w / w if w > 0 else 1.0, max_h / h if h > 0 else 1.0)
	preview = pil_img
	if scale < 1.0:
		preview = pil_img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

	tk_img = ImageTk.PhotoImage(preview)
	label = tk.Label(img_frame, image=tk_img)
	label.image = tk_img
	label.pack()

	# Text area
	text_frame = tk.Frame(root)
	text_frame.pack(fill='both', expand=True, padx=8, pady=(0,8))

	st = scrolledtext.ScrolledText(text_frame, wrap='word', width=80, height=12)
	st.pack(fill='both', expand=True)
	st.insert('1.0', text)

	# Buttons
	btn_frame = tk.Frame(root)
	btn_frame.pack(pady=8)

	def copy_text():
		root.clipboard_clear()
		root.clipboard_append(st.get('1.0', 'end'))
		messagebox.showinfo('Copied', 'Extracted text copied to clipboard')

	def search_text():
		query = st.get('1.0', 'end').strip()
		if not query:
			messagebox.showwarning('No text', 'There is no text to search')
			return
		try:
			from urllib.parse import quote
		except Exception:
			# Fallback: replace spaces
			q = query.replace(' ', '+')
		else:
			q = quote(query)
		url = 'https://www.google.com/search?q=' + q
		webbrowser.open(url)

	def run_local_model():
		model = find_local_model()
		if not model:
			# Offer to open download helper
			if messagebox.askyesno('No model found', 'No local model found. Open model download page?'):
				try:
					import download_model
					download_model.__main__()
				except Exception:
					webbrowser.open('https://huggingface.co')
			return

		# Run the local model on the selected text
		query = st.get('1.0', 'end').strip()
		if not query:
			messagebox.showwarning('No text', 'There is no text to ask about')
			return
		# background call
		def work():
			try:
				# force engine to llama_cpp
				cfg = load_ai_config()
				cfg['engine'] = 'llama_cpp'
				cfg['model_path'] = model
				save_ai_config(cfg)
				ans = ask_ai(query)
			except Exception as e:
				ans = f'Local model failed: {e}'

			def show():
				win = tk.Toplevel(root)
				win.title('Local Model Answer')
				ta = scrolledtext.ScrolledText(win, wrap='word', width=80, height=20)
				ta.pack(fill='both', expand=True)
				ta.insert('1.0', ans)
			root.after(0, show)

		threading.Thread(target=work, daemon=True).start()

	def retry_capture():
		# Re-run the interactive capture flow and update the UI
		messagebox.showinfo('Re-capture', 'You will be prompted in the console to set the new region.')
		try:
			print("Move your mouse to the top-left corner of the area you want to capture and press Enter...")
			input()
			x1, y1 = pyautogui.position()

			print("Now move your mouse to the bottom-right corner of the area and press Enter...")
			input()
			x2, y2 = pyautogui.position()

			print(f"Capturing area: ({x1},{y1}) -> ({x2},{y2})")
			time.sleep(1)
			new_img = ImageGrab.grab(bbox=(x1, y1, x2, y2))
			new_text = pytesseract.image_to_string(new_img, lang='eng')

			# Update image preview
			nw, nh = new_img.size
			scale = min(1.0, 800 / nw if nw > 0 else 1.0, 600 / nh if nh > 0 else 1.0)
			preview_img = new_img
			if scale < 1.0:
				preview_img = new_img.resize((int(nw * scale), int(nh * scale)), Image.LANCZOS)
			new_tk = ImageTk.PhotoImage(preview_img)
			label.configure(image=new_tk)
			label.image = new_tk

			# Update text area
			st.delete('1.0', 'end')
			st.insert('1.0', new_text)
		except Exception as e:
			messagebox.showerror('Error', f'Re-capture failed: {e}')

	def ask_ai_button():
		query = st.get('1.0', 'end').strip()
		if not query:
			messagebox.showwarning('No text', 'There is no text to ask about')
			return

		# Run AI call in background to avoid freezing GUI
		def worker():
			try:
				ans = ask_ai(query)
			except Exception as e:
				ans = f'AI call failed: {e}'
			# Show answer in a new window
			def show_answer():
				win = tk.Toplevel(root)
				win.title('AI Answer')
				ta = scrolledtext.ScrolledText(win, wrap='word', width=80, height=20)
				ta.pack(fill='both', expand=True)
				ta.insert('1.0', ans)
				def copy_ans():
					root.clipboard_clear()
					root.clipboard_append(ta.get('1.0', 'end'))
					messagebox.showinfo('Copied', 'Answer copied to clipboard')
				tk.Button(win, text='Copy Answer', command=copy_ans).pack(pady=6)
			root.after(0, show_answer)

		threading.Thread(target=worker, daemon=True).start()

	def open_settings():
		cfg = load_ai_config()
		win = tk.Toplevel(root)
		win.title('AI Settings')
		tk.Label(win, text='Engine:').grid(row=0, column=0, sticky='w', padx=6, pady=6)
		engine_var = tk.StringVar(win)
		engine_var.set(cfg.get('engine', 'auto'))
		tk.OptionMenu(win, engine_var, 'auto', 'llama_cpp', 'gpt4all', 'openai').grid(row=0, column=1, padx=6, pady=6)

		tk.Label(win, text='Model path (local):').grid(row=1, column=0, sticky='w', padx=6, pady=6)
		path_entry = tk.Entry(win, width=60)
		path_entry.grid(row=1, column=1, padx=6, pady=6)
		path_entry.insert(0, cfg.get('model_path', ''))

		def browse():
			p = filedialog.askopenfilename(title='Select local model file')
			if p:
				path_entry.delete(0, 'end')
				path_entry.insert(0, p)

		tk.Button(win, text='Browse', command=browse).grid(row=1, column=2, padx=6, pady=6)

		def save_settings():
			new = {'engine': engine_var.get(), 'model_path': path_entry.get()}
			save_ai_config(new)
			messagebox.showinfo('Saved', 'AI settings saved')
			win.destroy()

		tk.Button(win, text='Save', command=save_settings).grid(row=2, column=1, pady=8)

	tk.Button(btn_frame, text='Settings', command=open_settings).pack(side='left', padx=6)

	tk.Button(btn_frame, text='Copy', command=copy_text).pack(side='left', padx=6)
	tk.Button(btn_frame, text='Search', command=search_text).pack(side='left', padx=6)
	tk.Button(btn_frame, text='Ask AI', command=ask_ai_button).pack(side='left', padx=6)
	tk.Button(btn_frame, text='Local Model', command=run_local_model).pack(side='left', padx=6)
	tk.Button(btn_frame, text='Retry', command=retry_capture).pack(side='left', padx=6)
	def on_close():
		try:
			clear_console()
		except Exception:
			pass
		root.destroy()

	tk.Button(btn_frame, text='Close', command=on_close).pack(side='left', padx=6)

	root.mainloop()

def capture_region_and_ocr(args):
	# If auto mode and last bbox exists, load it and skip interactive capture
	bbox_file = os.path.join(os.path.dirname(__file__), '.last_bbox.json')
	if args.auto and os.path.exists(bbox_file):
		try:
			with open(bbox_file, 'r', encoding='utf-8') as f:
				b = json.load(f)
				x1, y1, x2, y2 = b['x1'], b['y1'], b['x2'], b['y2']
			print(f"Auto mode: using saved area ({x1},{y1}) -> ({x2},{y2})")
		except Exception as e:
			print(f"Failed to load saved bbox: {e}")
			args.auto = False

	if not args.auto:
		print("Move your mouse to the top-left corner of the area you want to capture and press Enter...")
		input()
		x1, y1 = pyautogui.position()

		print("Now move your mouse to the bottom-right corner of the area and press Enter...")
		input()
		x2, y2 = pyautogui.position()

	print(f"Capturing area: ({x1},{y1}) -> ({x2},{y2})")

	# Give yourself a second to switch screens
	time.sleep(2)

	# Take a screenshot of that region
	img = ImageGrab.grab(bbox=(x1, y1, x2, y2))

	# Use OCR to read text
	text = pytesseract.image_to_string(img, lang='eng')

	print("\n🧾 EXTRACTED TEXT ----------------")
	print(text)
	print("----------------------------------")

	if not args.nogui:
		try:
			show_results_gui(img, text)
		except Exception as e:
			print(f"Failed to show GUI: {e}")

	# Save last bbox for auto runs
	try:
		with open(bbox_file, 'w', encoding='utf-8') as f:
			json.dump({'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2}, f)
	except Exception:
		pass

	return img, text


def save_results(img, text, ai_answer=None):
	"""Save image, extracted text, and AI answer to a timestamped folder."""
	ts = datetime.now().strftime('%Y%m%d_%H%M%S')
	outdir = os.path.join(os.path.dirname(__file__), 'outputs', ts)
	os.makedirs(outdir, exist_ok=True)
	img_path = os.path.join(outdir, 'capture.png')
	text_path = os.path.join(outdir, 'ocr.txt')
	with open(img_path, 'wb') as f:
		bio = io.BytesIO()
		img.save(bio, format='PNG')
		f.write(bio.getvalue())
	with open(text_path, 'w', encoding='utf-8') as f:
		f.write(text)
	if ai_answer is not None:
		with open(os.path.join(outdir, 'ai_answer.txt'), 'w', encoding='utf-8') as f:
			f.write(ai_answer)
	return outdir


def parse_args(argv=None):
	p = argparse.ArgumentParser(description='Screen OCR with optional GUI')
	p.add_argument('--nogui', action='store_true', help='Do not open the GUI; just print results')
	p.add_argument('--auto', action='store_true', help='Run capture+ask-AI automatically without GUI (non-interactive not supported)')
	return p.parse_args(argv)


if __name__ == '__main__':
	args = parse_args()
	try:
		img, text = capture_region_and_ocr(args)
		if args.auto:
			print('Running automated pipeline: asking AI and saving results...')
			# Run AI (prefer local if implemented in ask_ai)
			ai_ans = None
			try:
				ai_ans = ask_ai(text)
			except Exception as e:
				ai_ans = f'AI call failed: {e}'
			outdir = save_results(img, text, ai_ans)
			print(f'Automation complete. Results saved to: {outdir}')
			# Clear console to leave a clean prompt
			try:
				clear_console()
			except Exception:
				pass
			sys.exit(0)
		else:
			# Normal interactive run already handled in capture_region_and_ocr
			pass
	except KeyboardInterrupt:
		print('\nInterrupted')
		try:
			clear_console()
		except Exception:
			pass
		sys.exit(1)


def clear_console():
	"""Clear the terminal/console in a cross-platform way.

	On Windows with PowerShell, 'cls' works; for cmd 'cls' also works; on Unix use 'clear'.
	"""
	try:
		if os.name == 'nt':
			# Use 'cls' which works in both cmd and PowerShell
			os.system('cls')
		else:
			os.system('clear')
	except Exception:
		pass


# Ensure console cleared on normal exit as well
atexit.register(clear_console)


def ask_ai(prompt: str) -> str:
	"""Try to answer prompt using OpenAI if OPENAI_API_KEY is set, otherwise return instructions.

	This is a lightweight helper. If you want real AI answers, set OPENAI_API_KEY in your environment
	or implement a local model integration and call it here.
	"""
	# Prefer OpenAI (if user has set the key). We import lazily to avoid hard dependency.
	# Load config
	cfg = load_ai_config()
	model_path = cfg.get('model_path') or os.environ.get('MODEL_PATH')
	engine_pref = cfg.get('engine', 'auto')

	# 1) Try local llama-cpp-python (GGML) if requested/available
	if engine_pref in ('auto', 'llama_cpp') and model_path:
		try:
			from llama_cpp import Llama
			llm = Llama(model_path=model_path)
			out = llm.create(prompt=prompt, max_tokens=512, temperature=0.2)
			return out['choices'][0]['text'].strip()
		except Exception as e:
			# continue to next option
			local_err = f'llama-cpp error: {e}'
	else:
		local_err = None

	# 2) Try GPT4All if configured and available
	if engine_pref in ('auto', 'gpt4all') and model_path:
		try:
			from gpt4all import GPT4All
			mdl = GPT4All(model=model_path)
			resp = mdl.generate(prompt)
			return resp
		except Exception as e:
			local_err = (local_err or '') + f' gpt4all error: {e}'

	# 3) Try OpenAI if API key exists
	key = os.environ.get('OPENAI_API_KEY') or os.environ.get('OPENAI_APIKEY')
	if engine_pref in ('auto', 'openai') or (engine_pref == 'auto' and key):
		if key:
			try:
				import openai
				openai.api_key = key
				resp = openai.ChatCompletion.create(
					model='gpt-3.5-turbo',
					messages=[{'role': 'user', 'content': prompt}],
					max_tokens=512,
					temperature=0.2,
				)
				return resp['choices'][0]['message']['content'].strip()
			except Exception as e:
				return f'OpenAI call failed: {e}'

	# Nothing worked
	msg = 'No AI model available.\n'
	if local_err:
		msg += 'Local errors: ' + str(local_err) + '\n'
	msg += ('To use a local model, set a model path in Settings (Settings button) pointing to a GGML or GPT4All model.\n'
			'Or set OPENAI_API_KEY for cloud use.')
	msg += '\n\nPrompt:\n' + prompt
	return msg
