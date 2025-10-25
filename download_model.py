"""
Helper to open a browser to recommended model pages for manual download.
Automating downloads often requires Hugging Face auth; this helper makes it simple to open a page.
"""
import webbrowser
import sys

RECOMMENDED = {
    'mistral-7b-ggml': 'https://huggingface.co/ndjinn/mistral-7b-ggml',
    'ggml-mistral-7b-q4': 'https://huggingface.co/Anonymind/ggml-mistral-7b-q4',
    'gpt4all-j': 'https://gpt4all.io/models/',
}

if __name__ == '__main__':
    key = sys.argv[1] if len(sys.argv) > 1 else 'mistral-7b-ggml'
    url = RECOMMENDED.get(key, list(RECOMMENDED.values())[0])
    print('Opening', url)
    webbrowser.open(url)
