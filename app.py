import os
import uuid
from flask import Flask, render_template, request, jsonify
from PIL import Image
from gtts import gTTS
import easyocr

app = Flask(__name__)
UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# EasyOCR loads once when server starts (~30 sec first time, fast after)
print("Loading OCR engine... please wait...")
reader = easyocr.Reader(['en', 'hi'], gpu=False)
print("OCR engine ready!")

# ── Translation helper ──
def translate_text(text, src_lang, dest_lang):
    try:
        from googletrans import Translator
        t = Translator()
        result = t.translate(text, src=src_lang, dest=dest_lang)
        if result and result.text:
            return result.text
    except Exception as e:
        print(f"googletrans failed: {e}")

    try:
        from deep_translator import GoogleTranslator
        result = GoogleTranslator(source='auto', target=dest_lang).translate(text)
        if result:
            return result
    except Exception as e:
        print(f"deep_translator failed: {e}")

    return text

# ── Language detection ──
def detect_language(text):
    try:
        from googletrans import Translator
        t = Translator()
        detected = t.detect(text)
        if detected and detected.lang:
            return detected.lang
    except Exception as e:
        print(f"Detection failed: {e}")
    return 'hi'

LANGUAGE_NAMES = {
    'hi': 'Hindi', 'en': 'English', 'mr': 'Marathi',
    'fr': 'French', 'de': 'German', 'es': 'Spanish',
    'it': 'Italian', 'pt': 'Portuguese', 'ru': 'Russian',
    'ja': 'Japanese', 'ko': 'Korean', 'zh-cn': 'Chinese',
    'ar': 'Arabic', 'tr': 'Turkish', 'nl': 'Dutch',
    'pl': 'Polish', 'sv': 'Swedish', 'da': 'Danish',
    'fi': 'Finnish', 'no': 'Norwegian', 'bn': 'Bengali',
    'gu': 'Gujarati', 'ta': 'Tamil', 'te': 'Telugu',
    'ur': 'Urdu', 'kri': 'Hindi', 'zh-TW': 'Chinese', 'bh': 'bhojpuri'
}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/process', methods=['POST'])
def process():
    try:
        file = request.files.get('image')
        target_lang = request.form.get('target_lang', 'hi')

        if not file:
            return jsonify({'error': 'No file uploaded'})

        filename = str(uuid.uuid4()) + ".jpg"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        img = Image.open(file.stream).convert('RGB')
        img.save(filepath)

        # ── OCR ──
        results = reader.readtext(filepath)
        raw_text = " ".join([res[1] for res in results]).strip()
        print(f"OCR Result: {raw_text}")

        if not raw_text:
            return jsonify({'error': 'No text detected. Try a clearer image.'})

        # ── Detect language ──
        src_lang = detect_language(raw_text)
        print(f"Detected: {src_lang}")

        # ── Translate ──
        translated = raw_text if src_lang == target_lang else translate_text(raw_text, src_lang, target_lang)
        print(f"Translated: {translated}")

        # ── TTS Original ──
        orig_audio_name = None
        try:
            orig_audio_name = f"orig_{uuid.uuid4()}.mp3"
            gTTS(text=raw_text, lang=src_lang).save(os.path.join(UPLOAD_FOLDER, orig_audio_name))
        except Exception as e:
            print(f"Original TTS failed: {e}")
            try:
                gTTS(text=raw_text, lang='en').save(os.path.join(UPLOAD_FOLDER, orig_audio_name))
            except:
                orig_audio_name = None

        # ── TTS Translated ──
        trans_audio_name = None
        try:
            trans_audio_name = f"trans_{uuid.uuid4()}.mp3"
            gTTS(text=translated, lang=target_lang).save(os.path.join(UPLOAD_FOLDER, trans_audio_name))
        except Exception as e:
            print(f"Translated TTS failed: {e}")
            trans_audio_name = None

        return jsonify({
            'raw_text': raw_text,
            'translated_text': translated,
            'detected_lang': src_lang.upper(),
            'orig_audio': f'/static/uploads/{orig_audio_name}' if orig_audio_name else '',
            'trans_audio': f'/static/uploads/{trans_audio_name}' if trans_audio_name else ''
        })

    except Exception as e:
        print(f"SERVER ERROR: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'})

if __name__ == '__main__':
    app.run(debug=True)