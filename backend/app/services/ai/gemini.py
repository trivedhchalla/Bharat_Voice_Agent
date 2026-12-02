import json
import asyncio
import google.generativeai as genai
from app.core.config import settings

# Try importing groq — installed via pip
try:
    from groq import AsyncGroq
    _groq_available = True
except ImportError:
    _groq_available = False


class GeminiClient:
    """
    LLM Client that uses Groq (llama-3.3-70b) as the primary provider
    and falls back to Gemini 2.0 Flash if Groq is unavailable or fails.
    This avoids Gemini free-tier daily quota exhaustion.
    """

    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self._gemini_model = genai.GenerativeModel('gemini-2.0-flash')

        self._groq_client = None
        if _groq_available and settings.GROQ_API_KEY and settings.GROQ_API_KEY != "YOUR_GROQ_API_KEY_HERE":
            self._groq_client = AsyncGroq(api_key=settings.GROQ_API_KEY)
            print("LLM: Groq (llama-3.3-70b) is primary, Gemini is fallback.")
        else:
            print("LLM: Groq key not set — using Gemini 2.0 Flash only.")

    async def _call_groq(self, prompt: str) -> str:
        """Call Groq's llama-3.1-8b-instant (separate token budget from 70b)."""
        try:
            chat_completion = await self._groq_client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="llama-3.1-8b-instant",
                temperature=0.1,
                max_tokens=1024,
            )
            return chat_completion.choices[0].message.content or ""
        except Exception as e:
            print(f"Groq API Error: {e}")
            return ""

    async def _call_gemini(self, prompt: str) -> str:
        """Call Gemini 2.0 Flash."""
        try:
            response = await self._gemini_model.generate_content_async(
                prompt,
                generation_config={"temperature": 0.1}
            )
            return response.text
        except Exception as e:
            print(f"Gemini API Error: {e}")
            return ""

    async def _call_llm(self, prompt: str, system_prompt: str = None) -> str:
        """Primary LLM call: try Groq first, fall back to Gemini."""
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt

        if self._groq_client:
            result = await self._call_groq(full_prompt)
            if result:
                return result
            print("Groq returned empty — falling back to Gemini.")

        return await self._call_gemini(full_prompt)

    def _rule_based_extract(self, transcript: str, existing_profile: dict = None) -> dict:
        """Zero-LLM keyword-based extractor. Works offline for Hindi/Telugu/English."""
        import re
        t = transcript.lower()
        result = dict(existing_profile or {})

        # --- STATES (English + Hindi + Telugu transliterations) ---
        STATE_MAP = {
            "andhra pradesh": "Andhra Pradesh", "andhra": "Andhra Pradesh",
            "ఆంధ్రప్రదేశ్": "Andhra Pradesh", "ఆంధ్ర": "Andhra Pradesh",
            "telangana": "Telangana", "తెలంగాణ": "Telangana",
            "uttar pradesh": "Uttar Pradesh", "up ": "Uttar Pradesh",
            "उत्तर प्रदेश": "Uttar Pradesh",
            "maharashtra": "Maharashtra", "महाराष्ट्र": "Maharashtra",
            "karnataka": "Karnataka", "ಕರ್ನಾಟಕ": "Karnataka",
            "tamil nadu": "Tamil Nadu", "tamilnadu": "Tamil Nadu", "தமிழ்நாடு": "Tamil Nadu",
            "kerala": "Kerala", "കേരളം": "Kerala",
            "rajasthan": "Rajasthan", "राजस्थान": "Rajasthan",
            "gujarat": "Gujarat", "गुजरात": "Gujarat",
            "madhya pradesh": "Madhya Pradesh", "mp ": "Madhya Pradesh",
            "west bengal": "West Bengal", "bengal": "West Bengal",
            "punjab": "Punjab", "haryana": "Haryana",
            "bihar": "Bihar", "odisha": "Odisha", "assam": "Assam",
            "jharkhand": "Jharkhand", "chhattisgarh": "Chhattisgarh",
            "uttarakhand": "Uttarakhand", "himachal": "Himachal Pradesh",
            "goa": "Goa", "delhi": "Delhi",
        }
        for key, val in STATE_MAP.items():
            if key in t or key in transcript:
                result["state"] = val
                break

        # --- OCCUPATION ---
        OCC_MAP = {
            "farm": "Farmer", "kisan": "Farmer", "rythu": "Farmer", "agriculture": "Farmer",
            "రైతు": "Farmer", "రైతుగా": "Farmer", "వ్యవసాయం": "Farmer",
            "కిసాన్": "Farmer", "ఫార్మింగ్": "Farmer", "ఫార్మర్": "Farmer",
            "किसान": "Farmer", "खेती": "Farmer",
            "student": "Student", "విద్యార్థి": "Student", "छात्र": "Student",
            "teacher": "Teacher", "professor": "Teacher",
            "labour": "Labourer", "laborer": "Labourer", "కూలి": "Labourer",
            "driver": "Driver", "vendor": "Street Vendor",
            "unemploy": "Unemployed", "నిరుద్యోగి": "Unemployed",
            "business": "Business", "shop": "Business",
            "government": "Government Employee", "govt": "Government Employee",
        }
        for key, val in OCC_MAP.items():
            if key in t or key in transcript:
                result["occupation"] = val
                break

        # --- CASTE CATEGORY ---
        CASTE_MAP = {
            " sc ": "SC", "scheduled caste": "SC", "sc కేటగిరీ": "SC",
            " st ": "ST", "scheduled tribe": "ST", "tribal": "ST",
            " obc ": "OBC", "other backward": "OBC", "ఓబిసి": "OBC",
            "open category": "General", "general": "General",
            "ఓపెన్": "General", "జనరల్": "General",
            "oc ": "General", " oc": "General",
        }
        for key, val in CASTE_MAP.items():
            if key in t or key in transcript.lower():
                result["caste_category"] = val
                break

        # --- ANNUAL INCOME (numbers like 3 lakhs, 1.5 lakh, 50000, etc.) ---
        income_match = re.search(
            r'(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac|lacs|లక్షలు|లక్ష|लाख)',
            t + " " + transcript, re.I)
        if income_match and not result.get("annual_income"):
            result["annual_income"] = int(float(income_match.group(1)) * 100000)
        else:
            num_match = re.search(r'\b(\d{4,7})\b', transcript)
            if num_match and not result.get("annual_income"):
                val = int(num_match.group(1))
                if 1000 <= val <= 9999999:
                    result["annual_income"] = val

        # --- AGE ---
        age_match = re.search(r'\b(\d{1,2})\s*(?:years?|వయసు|ఏళ్ళు|साल|years old)', t + " " + transcript, re.I)
        if age_match and not result.get("age"):
            result["age"] = int(age_match.group(1))

        # Clean up internal keys
        for k in ["_id", "id", "updated_at", "created_at"]:
            result.pop(k, None)

        print(f"Rule-based extraction result: {result}")
        return result

    async def extract_profile(self, transcript: str, existing_profile: dict = None) -> dict:
        profile_context = ""
        if existing_profile:
            profile_context = f"\n        Existing Profile: {json.dumps(existing_profile)}\n        Note: Update the fields based on the transcript. If a field is already present in the existing profile and not contradicted by the transcript, retain it."

        prompt = f"""
        Extract the following information from the user's transcript into a JSON object:
        name, age, gender, state, district, occupation, education, annual_income, caste_category, parent_occupation, disability_status
        {profile_context}
        Rules for extraction:
        1. If the transcript is in Hindi, Telugu, or any other regional language, translate the meanings to English before populating the fields.
        2. Standardize key fields in English:
           - "occupation": Standardize as "Farmer" (if kisan/rythu/farming), "Student", "Unemployed", etc.
           - "state": Standardize as "Andhra Pradesh", "Telangana", "Uttar Pradesh", "Maharashtra", etc.
           - "caste_category": Standardize as "SC", "ST", "OBC", "General", etc.
           - "disability_status": Standardize as "Physically Handicapped" or "Yes"/"No".
           - "annual_income": Standardize as a clean integer number if possible (e.g. 300000).
        3. If a field is not mentioned or cannot be inferred, set it to null.
        
        Return ONLY a raw JSON object. Do not include markdown code blocks or formatting.
        
        Transcript: "{transcript}"
        """
        response_text = await self._call_llm(prompt)
        llm_result = {}
        try:
            text = response_text.replace('```json', '').replace('```', '').strip()
            llm_result = json.loads(text)
        except Exception as e:
            print("Error parsing profile from LLM:", e)

        # Always run rule-based extractor and merge — it fills gaps LLM misses
        rule_result = self._rule_based_extract(transcript, existing_profile)

        # LLM result takes priority; rule-based fills in anything LLM missed
        merged = {**rule_result, **{k: v for k, v in llm_result.items() if v is not None and v != ""}}
        print(f"Merged profile extraction: {merged}")
        return merged

    async def translate_text(self, text: str, target_language: str) -> str:
        if not target_language or target_language.lower().startswith("en"):
            return text
        prompt = f"""
        Translate the following text into the target language. Keep the original formatting, bullet points, numbers, and styling (like markdown bolding or stars). Do not add any conversational filler, explanations, or quotes. Just return the raw translation.
        
        Target Language Code/Name: {target_language}
        Text to translate:
        {text}
        """
        translated = await self._call_llm(prompt)
        if not translated:
            return text
        return translated.strip()

    async def generate_keywords(self, profile: dict) -> list[str]:
        prompt = f"""
        Given this user profile, generate a list of 5-10 key search terms or short phrases to search for relevant government schemes or scholarships.
        User Profile: {json.dumps(profile)}
        
        Return EXACTLY a JSON object with a single key "keywords" which holds an array of strings. Do not include markdown code blocks.
        Example format:
        {{
            "keywords": ["farmer", "telangana", "subsidy", "agriculture"]
        }}
        """
        response_text = await self._call_llm(prompt)
        try:
            text = response_text.replace('```json', '').replace('```', '').strip()
            data = json.loads(text)
            return data.get("keywords", [])
        except Exception:
            return [word.strip() for word in response_text.split(',') if word.strip()]

    async def evaluate_multiple_eligibility(self, profile: dict, schemes: list[dict]) -> list[dict]:
        schemes_input = []
        for s in schemes:
            schemes_input.append({
                "id": s.get("id"),
                "title": s.get("title"),
                "eligibility_criteria": s.get("eligibility_criteria")
            })

        prompt = f"""
        Analyze if the user is eligible for each of the following government schemes based on their profile.
        
        User Profile:
        {json.dumps(profile)}
        
        Schemes to evaluate:
        {json.dumps(schemes_input)}
        
        Rules for eligibility evaluation:
        1. If a profile field is null, None, or "Not specified", do NOT reject eligibility based on it. Assume the user is eligible for that specific field unless there is a direct contradiction.
        2. Focus heavily on positive matching fields. For example, if the user's occupation is "Kisan" or "Farmer", it matches "Farmer" or "Agriculture". If the user's state is "Uttar Pradesh", it matches "Uttar Pradesh" or "UP" or "All".
        3. If the core requirements (like occupation or state or education) align with the explicitly stated profile values, mark 'eligible' as true.
        
        For each scheme, determine:
        1. Whether the user is eligible (true/false)
        2. A confidence score (0-100)
        3. A brief specific reason why they qualify or do not qualify.
        
        Return EXACTLY a JSON object with a single key "evaluations" holding an array of objects.
        Example format:
        {{
            "evaluations": [
                {{
                    "id": "scheme_id_here",
                    "eligible": true,
                    "confidence": 95,
                    "reason": "explanation here"
                }}
            ]
        }}
        
        Do not include markdown, comments, or explanations outside the JSON object.
        """
        response_text = await self._call_llm(prompt)
        try:
            text = response_text.replace('```json', '').replace('```', '').strip()
            data = json.loads(text)
            evals = data.get("evaluations", [])
            print(f"Parsed {len(evals)} evaluations successfully.")
            return evals
        except Exception as e:
            print("Error parsing batch eligibility:", e)
            return []

    async def batch_translate_schemes(self, schemes: list[dict], target_language: str) -> list[dict]:
        if not target_language or target_language.lower().startswith("en"):
            return schemes
        prompt = f"""
        Translate the 'title', 'description', 'benefits', 'eligibility_reason', and elements of 'required_documents' in the following JSON array to {target_language}.
        Keep the JSON structure exactly the same. Do not translate the keys. Return ONLY the raw JSON array.
        
        {json.dumps(schemes)}
        """
        response_text = await self._call_llm(prompt)
        try:
            text = response_text.replace('```json', '').replace('```', '').strip()
            return json.loads(text)
        except Exception as e:
            print("Error parsing batch translation:", e)
            return schemes


gemini_client = GeminiClient()
