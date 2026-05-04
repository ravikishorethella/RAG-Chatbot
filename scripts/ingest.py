import os
from dotenv import load_dotenv
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEndpointEmbeddings
from langchain_postgres.vectorstores import PGVector

load_dotenv()

# 1. Load your Markdown files
loader = DirectoryLoader('./data', glob="./*.md", loader_cls=TextLoader)
docs = loader.load()

# 2. Split into chunks
text_splitter = RecursiveCharacterTextSplitter(chunk_size=600, chunk_overlap=100)
chunks = text_splitter.split_documents(docs)

# 3. Initialize Embeddings (Must match index.py)
embeddings = HuggingFaceEndpointEmbeddings(
    huggingfacehub_api_token=os.getenv("HUGGINGFACEHUB_API_TOKEN"),
    repo_id="sentence-transformers/all-MiniLM-L6-v2"
)

# 4. Ingest into Neon
vector_store = PGVector.from_documents(
    documents=chunks,
    embedding=embeddings,
    collection_name="interview_prep",
    connection=os.getenv("DATABASE_URL"),
    use_jsonb=True,
)

print(f"Successfully ingested {len(chunks)} chunks into Neon.")