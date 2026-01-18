from typing import List
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from pydantic import BaseModel
from app import Me

load_dotenv()

app = FastAPI() 

me = Me()

class History(BaseModel):
    role: str
    content: str

class Chat(BaseModel):
    user_message: str
    history: List[History] = []

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api")
def hello():
    return "Welcome to my digital twin api"

@app.post("/api/chat")
def chat(data: Chat):
    return StreamingResponse(me.run(data.user_message, data.history), media_type="text/event-stream")