
from fastapi import FastAPI
from app.schemas import TranslationRequest, TranslationResponse
from app.retrieval import retrieve_signs

app = FastAPI(
    title="SYNC API",
    description="Nigerian Sign Language Translation System",
    version="0.1.0",
)


@app.get("/")
def root():
    return {
        "message": "SYNC API is running",
        "status": "healthy",
        "version": "0.1.0",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post("/translate", response_model=TranslationResponse)
def translate(request: TranslationRequest):
    result = retrieve_signs(request.text)

    return TranslationResponse(
        original_text=request.text,
        translated_text=(
            result["sign_units"][0]["phrase"]
            if result["matched"]
            else None
        ),
        sign_units=result["sign_units"],
        confidence=result["confidence"],
        status="matched" if result["matched"] else "not_found",
        message=result["message"],
    )
