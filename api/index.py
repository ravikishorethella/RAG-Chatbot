from fastapi import FastAPI, Query
from langchain_postgres import PGVector
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEndpointEmbeddings
from langchain_classic.chains import create_retrieval_chain
from langchain_classic.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate
import os
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

app = FastAPI()

# Create a list of allowed origins
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://rag-chatbot-rkthella.vercel.app", # Your frontend alias
    "https://rag-chatbot-ravikishorethellas-projects.vercel.app", # Your default Vercel URL
    os.getenv("FRONTEND_URL", "*") # Falls back to * if not set
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

embeddings = HuggingFaceEndpointEmbeddings(
    huggingfacehub_api_token=os.getenv("HUGGINGFACEHUB_API_TOKEN"),
    repo_id="sentence-transformers/all-MiniLM-L6-v2"
)

vector_store = PGVector(
    collection_name="interview_prep",
    connection=os.getenv("DATABASE_URL"),
    embeddings=embeddings,
    use_jsonb=True,
)

llm = ChatGroq(
    api_key=os.getenv("GROQ_API_KEY"), 
    model="llama-3.1-8b-instant",
    temperature=0.1
)

prompt = ChatPromptTemplate.from_template("""
You are a helpful Technical Interview Coach. 
Answer the user's question ONLY using the provided context from their notes. 
If the answer is not in the context, politely say you don't have that information.

Context:
{context}

Question: {input}
""")

combine_docs_chain = create_stuff_documents_chain(llm, prompt)
rag_chain = create_retrieval_chain(vector_store.as_retriever(), combine_docs_chain)

@app.get("/api/chat")
async def chat(question: str = Query(..., alias="query")):
    try:
        response = rag_chain.invoke({"input": question})
        return {"answer": response["answer"]}
    except Exception as e:
        return {"error": str(e)}