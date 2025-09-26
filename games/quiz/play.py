import os
import json
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import List, Optional, Literal
from dotenv import load_dotenv

from langchain_google_genai import ChatGoogleGenerativeAI 
from langchain.prompts import ChatPromptTemplate
from langchain.output_parsers import PydanticOutputParser

load_dotenv()
app = FastAPI(title="AI Quiz Generator API with LangChain")
app.mount('/static', StaticFiles (directory = "static"), name = "static")

try:
    model = ChatGoogleGenerativeAI(
        model="gemini-1.5-flash",
        temperature=0.5,
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )
    print("✅ LangChain Google Gemini model initialized successfully.")
except Exception as e:
    print(f"⚠️ Error initializing LangChain model: {e}")
    model = None

class QuizRequest(BaseModel):
    context: str = Field(description="The conversation history or text to base the quiz on.")
    difficulty: Literal["Easy", "Medium", "Hard"] = Field("Medium", description="The difficulty level of the quiz.")
    mcq_count: int = 3
    subjective_count: int = 2
    image_question_count: int = 1

class QuizMCQ(BaseModel):
    question: str = Field(description="The multiple-choice question.")
    options: List[str] = Field(description="A list of 4 possible options.")
    answer: str = Field(description="The correct option string.")
    explanation: str = Field(description="A brief explanation for why the answer is correct.")

class QuizSubjective(BaseModel):
    question_type: Literal["short_answer", "code", "math"] = Field(description="The type of subjective question.")
    question: str = Field(description="The question requiring a typed answer (text, code, or math expression).")
    answer: str = Field(description="The correct answer or code snippet.")

class QuizImage(BaseModel):
    question: str = Field(description="The question related to the image.")
    image_prompt: str = Field(description="A detailed text prompt for an AI image generator to create the required visual.")

class QuizData(BaseModel):
    mcq_questions: List[QuizMCQ]
    subjective_questions: List[QuizSubjective]
    image_questions: List[QuizImage]

parser = PydanticOutputParser(pydantic_object=QuizData)

prompt_template = ChatPromptTemplate.from_messages([
    ("system", "You are a world-class educator and expert quiz creator. Your task is to generate a comprehensive and engaging quiz based on the provided context. You must strictly adhere to the JSON format instructions."),
    ("user", """
        Based on the following conversation context, create a quiz.
        The user has been learning about this topic, so the quiz should be a helpful tool to test their knowledge.
        
        Conversation Context:
        ---
        {context}
        ---

        Quiz Requirements:
        - Difficulty: {difficulty}
        - Number of Multiple-Choice Questions: {mcq_count}
        - Number of Subjective (Typing) Questions: {subjective_count}
        - Number of Image-Based Questions: {image_question_count}

        Instructions for Image Questions:
        Do NOT generate code. Instead, create a detailed text prompt that an AI image generator (like DALL-E 3) can use to create a relevant visual for the question. For example, if the topic is the water cycle, a prompt could be "A detailed scientific diagram of the water cycle, showing evaporation, condensation, precipitation, and collection. Use clear labels and arrows. Digital art style."

        {format_instructions}
    """)
])

chain = prompt_template | model | parser
@app.get("/")
async def read_index():
    return FileResponse('static/index.html')


@app.post("/api/generate-quiz", response_model=QuizData)
async def generate_quiz(request: QuizRequest):
    if not model:
        raise HTTPException(status_code=503, detail="AI Model is not available.")

    try:
        print(f"Invoking LangChain chain for a '{request.difficulty}' quiz...")
        
        quiz_data: QuizData = chain.invoke({
            "context": request.context,
            "difficulty": request.difficulty,
            "mcq_count": request.mcq_count,
            "subjective_count": request.subjective_count,
            "image_question_count": request.image_question_count,
            "format_instructions": parser.get_format_instructions()
        })
        
        print("✅ Successfully generated quiz data.")
        return quiz_data

    except Exception as e:
        print(f"❌ An error occurred in the LangChain chain: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate quiz. Error: {str(e)}")

if __name__ == "__main__":
    
    print("Starting the quiz game")
    print("URL: http://0.0.0.0:8001")

    uvicorn.run(app, host="0.0.0.0", port= 8001 )