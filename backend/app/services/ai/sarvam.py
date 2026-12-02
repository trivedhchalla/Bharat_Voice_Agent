import httpx
import base64
import struct
import re
from app.core.config import settings

def combine_wav_base64s(base64_list: list[str]) -> str:
    if not base64_list:
        return ""
    if len(base64_list) == 1:
        return base64_list[0]
    try:
        raw_audios = []
        for b64 in base64_list:
            if b64:
                raw_audios.append(base64.b64decode(b64))
        if not raw_audios:
            return ""
        first_audio = raw_audios[0]
        if len(first_audio) < 44:
            return base64_list[0]
        combined_data = bytearray(first_audio[44:])
        for audio in raw_audios[1:]:
            if len(audio) > 44:
                combined_data.extend(audio[44:])
        total_data_size = len(combined_data)
        total_file_size = total_data_size + 36
        header = bytearray(first_audio[:44])
        header[4:8] = struct.pack("<I", total_file_size)
        header[40:44] = struct.pack("<I", total_data_size)
        combined_wav = header + combined_data
        return base64.b64encode(combined_wav).decode("utf-8")
    except Exception as e:
        print("Error combining WAV files:", e)
        return base64_list[0]

def chunk_text(text: str, max_chars: int = 400) -> list[str]:
    # split text by standard Hindi/English punctuation
    sentences = re.split(r'(?<=[।\.!\?\n])', text)
    chunks = []
    current_chunk = ""
    for sentence in sentences:
        if not sentence.strip():
            continue
        if len(current_chunk) + len(sentence) < max_chars:
            current_chunk += sentence
        else:
            if current_chunk.strip():
                chunks.append(current_chunk.strip())
            current_chunk = sentence
    if current_chunk.strip():
        chunks.append(current_chunk.strip())
    
    # Brutal split fallback for extremely long lines without punctuation
    final_chunks = []
    for chunk in chunks:
        if len(chunk) > max_chars:
            for i in range(0, len(chunk), max_chars):
                final_chunks.append(chunk[i:i+max_chars])
        else:
            final_chunks.append(chunk)
    return final_chunks

class SarvamClient:
    def __init__(self):
        self.api_key = settings.SARVAM_API_KEY
        self.headers = {"API-Subscription-Key": self.api_key}

    async def speech_to_text(self, audio_content: bytes, language_code: str = "hi-IN", filename: str = "audio.wav", content_type: str = "audio/wav"):
        url = "https://api.sarvam.ai/speech-to-text"
        files = {"file": (filename, audio_content, content_type)}
        data = {
            "language_code": language_code,
            "model": "saaras:v3",
            "mode": "transcribe"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=self.headers, files=files, data=data)
            if response.status_code == 200:
                return response.json().get("transcript", "")
            print("Sarvam STT Error:", response.text)
            return ""

    async def text_to_speech(self, text: str, target_language_code: str = "hi-IN"):
        # Split text into chunks below 500 characters to prevent API validation errors
        chunks = chunk_text(text)
        if not chunks:
            return ""
            
        url = "https://api.sarvam.ai/text-to-speech"
        base64_results = []
        
        async with httpx.AsyncClient() as client:
            for chunk in chunks:
                payload = {
                    "inputs": [chunk],
                    "target_language_code": target_language_code,
                    "speaker": "anushka", # Using 'anushka' as 'meera' is not a recognized speaker anymore
                    "pitch": 0,
                    "pace": 1.0,
                    "loudness": 1.5,
                    "speech_sample_rate": 8000,
                    "enable_preprocessing": True,
                    "model": "bulbul:v2"
                }
                headers = {**self.headers, "Content-Type": "application/json"}
                response = await client.post(url, headers=headers, json=payload)
                if response.status_code == 200:
                    audios = response.json().get("audios", [])
                    if audios:
                        base64_results.append(audios[0])
                else:
                    print("Sarvam TTS Error. Status:", response.status_code, "Body:", response.text)
                    
        return combine_wav_base64s(base64_results)

sarvam_client = SarvamClient()
