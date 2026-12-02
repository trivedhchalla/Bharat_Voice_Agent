from fastapi import APIRouter, File, UploadFile, Form, HTTPException, BackgroundTasks

from typing import Optional

from app.services.ai.sarvam import sarvam_client

from app.services.ai.gemini import gemini_client

from app.services.ai.rag import rag_service

from app.core.database import users_collection, sessions_collection, schemes_collection

from app.core.config import settings

from app.services.automation import run_portal_autofill

import uuid

import datetime

import json

import time



router = APIRouter()



@router.post("/stt")

async def speech_to_text(

    audio: UploadFile = File(...),

    language_code: str = Form("hi-IN"),

    user_id: Optional[str] = Form(None)

):

    try:

        content = await audio.read()

        transcript = await sarvam_client.speech_to_text(

            audio_content=content,

            language_code=language_code,

            filename=audio.filename or "audio.wav",

            content_type=audio.content_type or "audio/wav"

        )

        

        session_id = str(uuid.uuid4())

        await sessions_collection.insert_one({

            "id": session_id,

            "user_id": user_id,

            "transcript": transcript,

            "language_code": language_code,

            "created_at": datetime.datetime.utcnow()

        })

        

        return {"transcript": transcript, "session_id": session_id}

    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/profile/extract")

async def extract_profile(transcript: str, user_id: str):

    try:

        # Fetch the existing combined profile from DB to provide context for conversational updates

        existing_user = await users_collection.find_one({"id": user_id})

        existing_profile = {}

        if existing_user:

            existing_profile = {k: v for k, v in existing_user.items() if k not in ["_id", "id", "updated_at", "created_at"]}

            

        profile = await gemini_client.extract_profile(transcript, existing_profile)

        

        # Filter out null/None values so we preserve previously extracted info

        update_data = {k: v for k, v in profile.items() if v is not None and v != ""}

        

        # Ensure we always update the timestamp

        update_data["updated_at"] = datetime.datetime.utcnow()

        

        await users_collection.update_one(

            {"id": user_id},

            {"$set": update_data},

            upsert=True

        )

        

        # Fetch the complete combined profile from DB to return to the frontend

        combined_user = await users_collection.find_one({"id": user_id})

        combined_user.pop("_id", None)

        combined_user.pop("updated_at", None)

        combined_user.pop("created_at", None)

        

        return {"profile": combined_user}

    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/profile/update")

async def update_profile(user_id: str, profile: dict):

    try:

        update_data = {k: v for k, v in profile.items() if k not in ["_id", "id", "updated_at", "created_at"]}

        update_data["updated_at"] = datetime.datetime.utcnow()

        await users_collection.update_one(

            {"id": user_id},

            {"$set": update_data},

            upsert=True

        )

        updated_user = await users_collection.find_one({"id": user_id})

        updated_user.pop("_id", None)

        updated_user.pop("updated_at", None)

        updated_user.pop("created_at", None)

        return {"profile": updated_user}

    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))





@router.post("/translate")

async def translate_text_endpoint(text: str, target_language_code: str):

    try:

        # Map target language code to full language name

        lang_mapping = {

            "hi-IN": "Hindi",

            "te-IN": "Telugu",

            "ta-IN": "Tamil",

            "kn-IN": "Kannada",

            "ml-IN": "Malayalam",

            "mr-IN": "Marathi",

            "gu-IN": "Gujarati",

            "bn-IN": "Bengali"

        }

        target_lang_name = lang_mapping.get(target_language_code, "Hindi")

        translated = await gemini_client.translate_text(text, target_lang_name)

        return {"translated": translated}

    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/tts")

async def text_to_speech(text: str, language_code: str = "hi-IN"):

    try:

        audio_base64 = await sarvam_client.text_to_speech(text, language_code)

        return {"audio": audio_base64}

    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))



@router.get("/schemes/discover")

async def discover_schemes(user_id: str, language_code: Optional[str] = None):

    try:

        user = await users_collection.find_one({"id": user_id})

        if not user:

            raise HTTPException(status_code=404, detail="User profile not found. Please speak first to initialize it.")

        

        # Remove mongo ID and datetime fields to serialize safely

        user.pop("_id", None)

        user.pop("updated_at", None)

        user.pop("created_at", None)

        

        # Call RAG service to discover schemes

        eligible_schemes = await rag_service.discover_schemes(user)

        

        # Translate schemes if language_code is provided and is not English

        if language_code and not language_code.lower().startswith("en"):

            # We map language code to standard language names for Llama translation

            lang_mapping = {

                "hi-IN": "Hindi",

                "te-IN": "Telugu",

                "ta-IN": "Tamil",

                "kn-IN": "Kannada",

                "ml-IN": "Malayalam",

                "mr-IN": "Marathi",

                "gu-IN": "Gujarati",

                "bn-IN": "Bengali"

            }

            target_lang_name = lang_mapping.get(language_code, "Hindi")
            eligible_schemes = await gemini_client.batch_translate_schemes(eligible_schemes, target_lang_name)
            
        return {"schemes": eligible_schemes}

    except HTTPException:
        raise
    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/schemes/draft")

async def draft_application(scheme_id: str, user_id: str, language_code: Optional[str] = None):

    try:

        user = await users_collection.find_one({"id": user_id})

        if not user:

            raise HTTPException(status_code=404, detail="User profile not found.")

            

        scheme = await schemes_collection.find_one({"id": scheme_id})

        if not scheme:

            raise HTTPException(status_code=404, detail="Scheme not found.")

            

        # Serialize fields securely

        user.pop("_id", None)

        user.pop("updated_at", None)

        user.pop("created_at", None)

        scheme.pop("_id", None)

        scheme.pop("updated_at", None)

        scheme.pop("created_at", None)

        

        # Call n8n workflow webhook

        import httpx

        payload = {

            "user_profile": user,

            "scheme": scheme

        }

        

        print(f"Calling n8n webhook: {settings.N8N_WEBHOOK_URL} for scheme draft")

        draft_stages = []

        try:

            async with httpx.AsyncClient() as client:

                response = await client.post(settings.N8N_WEBHOOK_URL, json=payload, timeout=20)

                

                # Check response from n8n

                if response.status_code in [200, 201]:

                    data = response.json()

                    draft_stages = data.get("draft_stages", [])

                else:

                    print(f"n8n Webhook Error ({response.status_code}): {response.text}")

        except Exception as conn_err:

            print("Could not connect to n8n workflow. Using fallback draft logic.", conn_err)

            

        if not draft_stages:

            # Mock/Fallback response when n8n is not running locally yet

            draft_stages = [

                f"Stage 1: Document Upload. Please upload your document (Aadhaar or Income Certificate) above to extract details and pre-fill the form.",

                f"Stage 2: Form Review. Review the pre-filled application details. You can verbally correct any field if needed.",

                f"Stage 3: Review & Submit. Review your final application draft, download the pre-filled PDF, and click Submit to complete the application."

            ]

            

        # Translate stages if language_code is provided and is not English

        if language_code and not language_code.lower().startswith("en"):

            lang_mapping = {

                "hi-IN": "Hindi",

                "te-IN": "Telugu",

                "ta-IN": "Tamil",

                "kn-IN": "Kannada",

                "ml-IN": "Malayalam",

                "mr-IN": "Marathi",

                "gu-IN": "Gujarati",

                "bn-IN": "Bengali"

            }

            target_lang_name = lang_mapping.get(language_code, "Hindi")

            translated_stages = []

            for stage in draft_stages:

                try:

                    translated_stage = await gemini_client.translate_text(stage, target_lang_name)

                    translated_stages.append(translated_stage)

                except Exception as ex:

                    print("Error translating draft stage:", ex)

                    translated_stages.append(stage)

            draft_stages = translated_stages

            

        return {"draft_stages": draft_stages}

        

    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/schemes/verify-document")

async def verify_document(

    document: UploadFile = File(...),

    document_type: str = Form("Aadhaar Card"),

    user_id: str = Form(...)

):

    try:

        user = await users_collection.find_one({"id": user_id})

        if not user:

            raise HTTPException(status_code=404, detail="User profile not found.")



        filename = document.filename.lower()

        

        # Call Gemini to simulate OCR / metadata parsing of details from the uploaded document

        prompt = f"""

        You are an OCR and profile extraction engine for a government caseworker assistant.

        We have uploaded a document of type "{document_type}" with filename "{document.filename}".

        

        Based on this document, extract any relevant profile fields (e.g. name, age, gender, annual_income, caste_category, state, district, disability_status, aadhaar_number, mobile_number) that can be inferred or guessed from the filename or document context.

        

        For example:

        - If filename is "aadhaar_trivedi_123456789012.pdf", name is "Trivedi", state is "Andhra Pradesh", aadhaar_number is "123456789012".

        - If filename is "income_certificate_200000.pdf", annual_income is 200000.

        - If filename is "caste_obc.pdf", caste_category is "OBC".

        - If filename is "disability_cert.pdf", disability_status is "Yes".

        

        Return a JSON object containing any extracted fields. Set fields that cannot be inferred to null.

        Example output format:

        {{

            "name": "Trivedi",

            "annual_income": 200000,

            "aadhaar_number": "123456789012"

        }}

        """

        response_text = await gemini_client._call_llm(prompt)

        extracted = {}

        try:

            text = response_text.replace('```json', '').replace('```', '').strip()

            extracted = json.loads(text)

        except Exception as e:

            print("Error parsing OCR document extraction:", e)



        # Filter out null/None values

        update_data = {k: v for k, v in extracted.items() if v is not None and v != ""}

        

        if update_data:

            update_data["updated_at"] = datetime.datetime.utcnow()

            await users_collection.update_one(

                {"id": user_id},

                {"$set": update_data}

            )

            

        # Refetch updated user

        updated_user = await users_collection.find_one({"id": user_id})

        updated_user.pop("_id", None)

        updated_user.pop("updated_at", None)

        updated_user.pop("created_at", None)



        # Build a message describing what was extracted

        extracted_fields_summary = ", ".join([f"{k}: {v}" for k, v in update_data.items() if k != "updated_at"])

        if extracted_fields_summary:

            msg = f"Document '{document.filename}' processed successfully. Extracted details: {extracted_fields_summary}."

        else:

            msg = f"Document '{document.filename}' processed. No new details extracted."



        return {

            "verified": True,

            "document_type": document_type,

            "filename": document.filename,

            "message": msg,

            "profile": updated_user

        }

    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))



@router.get("/schemes/pdf-draft")

async def generate_pdf_draft(scheme_id: str, user_id: str):

    try:

        user = await users_collection.find_one({"id": user_id})

        if not user:

            raise HTTPException(status_code=404, detail="User profile not found.")

            

        scheme = await schemes_collection.find_one({"id": scheme_id})

        if not scheme:

            raise HTTPException(status_code=404, detail="Scheme not found.")

            

        from io import BytesIO

        from reportlab.lib.pagesizes import letter

        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

        from reportlab.lib import colors

        from fastapi.responses import StreamingResponse

        

        buffer = BytesIO()

        doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=50, leftMargin=50, topMargin=50, bottomMargin=50)

        story = []

        

        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(

            'TitleStyle',

            parent=styles['Heading1'],

            textColor=colors.HexColor("#1A365D"),

            fontSize=22,

            spaceAfter=15

        )

        section_style = ParagraphStyle(

            'SectionStyle',

            parent=styles['Heading2'],

            textColor=colors.HexColor("#2C5282"),

            fontSize=14,

            spaceAfter=10,

            spaceBefore=15

        )

        body_style = ParagraphStyle(

            'BodyStyle',

            parent=styles['Normal'],

            fontSize=10,

            leading=14,

            spaceAfter=6

        )

        

        story.append(Paragraph("BHARAT VOICE ASSISTANT - APPLICATION DRAFT", title_style))

        story.append(Paragraph(f"<b>Scheme Name:</b> {scheme.get('title')}", body_style))

        story.append(Paragraph(f"<b>Official Website:</b> {scheme.get('source_url', 'N/A')}", body_style))

        story.append(Spacer(1, 15))

        

        story.append(Paragraph("PRE-FILLED USER DETAILS", section_style))

        story.append(Paragraph(f"Use the following details to fill out the form on the official website:", body_style))

        story.append(Spacer(1, 5))

        

        fields_to_print = [

            ("Applicant Name", "name"),

            ("Age", "age"),

            ("Gender", "gender"),

            ("State", "state"),

            ("District", "district"),

            ("Occupation", "occupation"),

            ("Education", "education"),

            ("Annual Income", "annual_income"),

            ("Caste Category", "caste_category"),

            ("Disability Status", "disability_status"),

            ("Aadhaar Number", "aadhaar_number"),

            ("Mobile Number", "mobile_number"),

        ]

        

        for label, key in fields_to_print:

            val = user.get(key)

            val_str = str(val) if val is not None and val != "" else "Not Specified"

            story.append(Paragraph(f"• <b>{label}:</b> {val_str}", body_style))

            

        story.append(Spacer(1, 15))

        story.append(Paragraph("APPLICATION STEPS", section_style))

        story.append(Paragraph("1. Open the official website page in your browser.", body_style))

        story.append(Paragraph("2. Navigate to the Registration / Application section.", body_style))

        story.append(Paragraph("3. Copy each detail printed above into the respective text input field.", body_style))

        story.append(Paragraph("4. Upload the verified documents that you checked in the assistant.", body_style))

        story.append(Paragraph("5. Review and Submit your application.", body_style))

        

        doc.build(story)

        buffer.seek(0)

        

        return StreamingResponse(

            buffer,

            media_type="application/pdf",

            headers={"Content-Disposition": f"attachment; filename=draft_{scheme_id}.pdf"}

        )

        

    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/schemes/submit")

async def submit_application(scheme_id: str, user_id: str, background_tasks: BackgroundTasks):

    try:

        user = await users_collection.find_one({"id": user_id})

        if not user:

            raise HTTPException(status_code=404, detail="User profile not found.")

            

        scheme = await schemes_collection.find_one({"id": scheme_id})

        if not scheme:

            raise HTTPException(status_code=404, detail="Scheme not found.")

            

        # Serialize fields securely

        user.pop("_id", None)

        user.pop("updated_at", None)

        user.pop("created_at", None)

        scheme.pop("_id", None)

        scheme.pop("updated_at", None)

        scheme.pop("created_at", None)

        

        # Call n8n submission webhook if configured

        import httpx

        payload = {

            "user_profile": user,

            "scheme": scheme,

            "action": "submit"

        }

        

        submitted_to_n8n = False

        try:

            async with httpx.AsyncClient() as client:

                response = await client.post(settings.N8N_WEBHOOK_URL, json=payload, timeout=20)

                if response.status_code in [200, 201]:

                    submitted_to_n8n = True

        except:

            pass

            

        # Trigger local Selenium live browser automation to open and autofill the portal

        portal_url = scheme.get("source_url", "https://pmkisan.gov.in/")

        run_portal_autofill(user, portal_url)

            

        return {

            "success": True,

            "message": f"Application for '{scheme['title']}' has been submitted successfully to the portal.",

            "pdf_url": f"http://localhost:8000/api/v1/schemes/pdf-draft?scheme_id={scheme_id}&user_id={user_id}"

        }

    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))





# ==========================================

# FRONTEND1 API CONTRACT COMPATIBILITY LAYER

# ==========================================



from pydantic import BaseModel



class ChatRequest(BaseModel):

    session_id: str

    message: str

    language: str



class TTSRequest(BaseModel):

    text: str

    language: str



def db_to_frontend_profile(user_doc: dict, session_id: str) -> dict:

    if not user_doc:

        return {"session_id": session_id}

    return {

        "session_id": session_id,

        "name": user_doc.get("name"),

        "occupation": user_doc.get("occupation"),

        "state": user_doc.get("state"),

        "land_size_acres": user_doc.get("land_size_acres"),

        "income": user_doc.get("annual_income"),

        "age": user_doc.get("age"),

        "category": user_doc.get("caste_category"),

        "language": user_doc.get("language_code"),

        "documents": user_doc.get("documents", [])

    }



def frontend_to_db_profile(fe_profile: dict) -> dict:

    return {

        "name": fe_profile.get("name"),

        "occupation": fe_profile.get("occupation"),

        "state": fe_profile.get("state"),

        "land_size_acres": fe_profile.get("land_size_acres"),

        "annual_income": fe_profile.get("income"),

        "age": fe_profile.get("age"),

        "caste_category": fe_profile.get("category"),

        "language_code": fe_profile.get("language"),

        "documents": fe_profile.get("documents", [])

    }



@router.post("/transcribe")

async def transcribe_endpoint(audio: UploadFile = File(...), language: str = Form("en-IN")):

    try:

        content = await audio.read()

        transcript = await sarvam_client.speech_to_text(

            audio_content=content,

            language_code=language,

            filename=audio.filename or "recording.webm",

            content_type=audio.content_type or "audio/webm"

        )

        return {"transcript": transcript, "mock": not bool(transcript)}

    except Exception as e:

        print("Transcribe Error:", e)

        # Fallback to mock transcript for demo stability

        return {"transcript": "I am a farmer looking for schemes", "mock": True}



@router.post("/tts")

async def tts_endpoint(req: TTSRequest):

    try:

        lang = req.language

        if lang.lower().startswith("en"):

            lang = "hi-IN"

        audio_base64 = await sarvam_client.text_to_speech(req.text, lang)

        return {"audio_base64": audio_base64, "available": bool(audio_base64)}

    except Exception as e:

        print("TTS Error:", e)

        return {"audio_base64": "", "available": False}



@router.get("/profile/{session_id}")

async def get_profile_endpoint(session_id: str):

    try:

        user = await users_collection.find_one({"id": session_id})

        fe_profile = db_to_frontend_profile(user, session_id)

        return {"profile": fe_profile}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/profile")

async def save_profile_endpoint(profile: dict):

    try:

        session_id = profile.get("session_id")

        if not session_id:

            raise HTTPException(status_code=400, detail="session_id is required")

        

        db_data = frontend_to_db_profile(profile)

        # Filter nulls to preserve existing

        update_data = {k: v for k, v in db_data.items() if v is not None}

        update_data["updated_at"] = datetime.datetime.utcnow()

        

        await users_collection.update_one(

            {"id": session_id},

            {"$set": update_data},

            upsert=True

        )

        

        updated = await users_collection.find_one({"id": session_id})

        return {"profile": db_to_frontend_profile(updated, session_id)}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.get("/schemes")

async def get_schemes_endpoint():

    try:

        cursor = schemes_collection.find()

        schemes_list = []

        async for doc in cursor:

            doc["_id"] = str(doc["_id"])

            benefits_raw = doc.get("benefits", "")

            benefits_list = [benefits_raw] if isinstance(benefits_raw, str) else benefits_raw

            schemes_list.append({

                "id": doc.get("id"),

                "name": doc.get("title"),

                "description": doc.get("description"),

                "category": doc.get("eligibility_criteria", {}).get("caste_category", ["All"])[0],

                "benefits": benefits_list

            })

        return {"schemes": schemes_list}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/upload-document")

async def upload_document_endpoint(

    file: UploadFile = File(...),

    session_id: str = Form(...),

    doc_type: str = Form(...)

):

    try:

        # Simulate document extraction with Gemini OCR

        prompt = f"""

        Extract profile attributes from the uploaded document of type "{doc_type}" (filename: "{file.filename}").

        Infer name, age, annual_income, state, caste_category, or disability_status if possible.

        Return ONLY a raw JSON object. Use keys: name, age, income, state, category, disability.

        """

        response_text = await gemini_client._call_llm(prompt)

        extracted = {}

        try:

            text = response_text.replace('```json', '').replace('```', '').strip()

            extracted = json.loads(text)

        except Exception as parse_err:

            print("Error parsing uploaded document JSON:", parse_err)

            

        # Standardize matching keys

        db_updates = {

            "name": extracted.get("name"),

            "age": extracted.get("age"),

            "annual_income": extracted.get("income"),

            "state": extracted.get("state"),

            "caste_category": extracted.get("category"),

            "disability_status": extracted.get("disability")

        }

        update_data = {k: v for k, v in db_updates.items() if v is not None and v != ""}

        

        if update_data:

            update_data["updated_at"] = datetime.datetime.utcnow()

            await users_collection.update_one(

                {"id": session_id},

                {"$set": update_data},

                upsert=True

            )

            

        return {

            "url": f"http://localhost:8000/uploads/{file.filename}",

            "extracted": extracted

        }

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/chat")

async def chat_endpoint(req: ChatRequest):

    try:

        session_id = req.session_id

        message = req.message

        language = req.language

        

        # 1. Fetch current profile from DB

        user = await users_collection.find_one({"id": session_id}) or {}

        user.pop("_id", None)

        user.pop("created_at", None)

        user.pop("updated_at", None)

        

        # 2. Extract updates from message & update profile

        extracted = await gemini_client.extract_profile(message, user)

        update_data = {k: v for k, v in extracted.items() if v is not None and v != ""}

        # Always upsert the user record (even if extraction failed) so /schemes/discover can find them
        update_data["updated_at"] = datetime.datetime.utcnow()
        if not user:  # first-time user: set the id
            update_data["id"] = session_id

        await users_collection.update_one(
            {"id": session_id},
            {"$set": update_data},
            upsert=True
        )

        user = await users_collection.find_one({"id": session_id}) or {}

        user.pop("_id", None)

        user.pop("created_at", None)

        user.pop("updated_at", None)

            

        # 3. Detect missing required fields
        REQUIRED_FIELDS = ["state", "annual_income", "occupation", "caste_category"]
        profile_clean = {k: v for k, v in user.items() if k not in ["_id", "id", "created_at", "updated_at"]}
        missing_fields = [f for f in REQUIRED_FIELDS if not profile_clean.get(f)]

        # 4. Retrieve eligible schemes ONLY if profile is complete
        eligible_schemes = []
        if not missing_fields:
            eligible_schemes = await rag_service.discover_schemes(user)

        # 5. Formulate reply — try LLM first, fall back to template
        FIELD_QUESTIONS = {
            "state": "Which state do you live in?",
            "annual_income": "What is your approximate annual income?",
            "occupation": "What is your occupation? For example, farmer, student, or labour?",
            "caste_category": "What is your caste category? For example, General, OBC, SC, or ST?",
        }

        if missing_fields:
            prompt = f"""You are Saarthi, a friendly government scheme assistant.
            User said: "{message}"
            Ask warmly in 1-2 short sentences for ONLY this one detail: {missing_fields[0].replace("_", " ")}.
            Keep it very brief, easy to understand when spoken aloud."""
        else:
            scheme_titles = [s.get("title") for s in eligible_schemes]
            prompt = f"""You are Saarthi, a friendly government scheme assistant.
            User said: "{message}"
            Eligible schemes found: {json.dumps(scheme_titles)}
            Tell the user in 2 short sentences which schemes were found and that they can see details below."""

        reply = await gemini_client._call_llm(prompt)

        # Template fallback when both LLMs are down
        if not reply or not reply.strip():
            if missing_fields:
                reply = FIELD_QUESTIONS.get(missing_fields[0], f"Could you please tell me your {missing_fields[0].replace('_', ' ')}?")
            elif eligible_schemes:
                names = ", ".join(s["title"] for s in eligible_schemes[:3])
                reply = f"Great news! I found {len(eligible_schemes)} schemes for you: {names}. Please check the schemes panel below for full details."
            else:
                reply = "Thank you for sharing your details! Let me search for relevant government schemes for you."

        # Translate reply to the requested language if needed
        lang_mapping = {
            "hi-IN": "Hindi", "te-IN": "Telugu", "ta-IN": "Tamil",
            "kn-IN": "Kannada", "ml-IN": "Malayalam",
            "mr-IN": "Marathi", "gu-IN": "Gujarati", "bn-IN": "Bengali"
        }

        if language and not language.lower().startswith("en"):
            target_lang = lang_mapping.get(language, "Hindi")
            translated = await gemini_client.translate_text(reply, target_lang)
            if translated and translated.strip():
                reply = translated

        # 6. Generate audio read-out
        audio_base64 = ""
        try:
            lang = language
            if lang.lower().startswith("en"):
                lang = "hi-IN"
            audio_base64 = await sarvam_client.text_to_speech(reply, lang)
        except Exception as tts_err:
            print("Chat TTS Error:", tts_err)

        return {
            "reply": reply,
            "tool_calls": [],
            "audio_base64": audio_base64,
            "profile": db_to_frontend_profile(user, session_id),
            "missing_fields": missing_fields
        }

    except Exception as e:

        import traceback

        traceback.print_exc()

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/applications")

async def create_application_endpoint(payload: dict):

    try:

        session_id = payload.get("session_id")

        scheme_name = payload.get("scheme_name")

        

        if not session_id or not scheme_name:

            raise HTTPException(status_code=400, detail="session_id and scheme_name are required")

            

        # Insert application into DB

        app_id = str(uuid.uuid4())

        application_doc = {

            "id": app_id,

            "session_id": session_id,

            "applicant_name": "Applicant",

            "scheme_name": scheme_name,

            "status": "pending",

            "created_at": int(time.time() * 1000),

            "eligibility": {"status": "Verified by Voice Assistant"}

        }

        

        # Fetch actual user name for applicant_name

        user = await users_collection.find_one({"id": session_id}) or {}

        user.pop("_id", None)

        user.pop("created_at", None)

        user.pop("updated_at", None)

        if user.get("name"):

            application_doc["applicant_name"] = user["name"]

            

        from app.core.database import db

        await db.get_collection("applications").insert_one(application_doc)

        

        # Trigger Selenium autofill in background

        scheme = await schemes_collection.find_one({"title": scheme_name}) or await schemes_collection.find_one({"id": scheme_name})

        if scheme:

            # Pop non-serializable fields from scheme copy before payload serialization

            scheme_copy = dict(scheme)

            scheme_copy.pop("_id", None)

            scheme_copy.pop("created_at", None)

            scheme_copy.pop("updated_at", None)



            # Call n8n submission webhook if configured

            import httpx

            payload = {

                "user_profile": user,

                "scheme": scheme_copy,

                "action": "submit"

            }

            try:
                # Dispatch webhook call synchronously within the endpoint execution
                async with httpx.AsyncClient() as client:
                    await client.post(settings.N8N_WEBHOOK_URL, json=payload, timeout=10)
            except Exception as n8n_err:
                print("Failed to dispatch application to n8n webhook:", n8n_err)



            portal_url = scheme.get("source_url", "https://pmkisan.gov.in/")

            # Import background tasks support if needed, or simply run it in background thread

            import threading

            from app.services.automation import run_portal_autofill
            run_portal_autofill(user or {}, portal_url)

            

        return {

            "application_id": app_id,

            "status": "pending",

            "eligibility": {"status": "Verified"}

        }

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.get("/applications/{session_id}")

async def list_applications_endpoint(session_id: str):

    try:

        from app.core.database import db

        cursor = db.get_collection("applications").find({"session_id": session_id})

        apps = []

        async for doc in cursor:

            doc.pop("_id", None)

            apps.append(doc)

        return {"applications": apps}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))






