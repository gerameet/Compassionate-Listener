import os
import json
import requests
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

# Configuration
DATA_DIR = "rag_data"
CHATS_DIR = os.path.join(DATA_DIR, "chats")
VECTORSTORE_DIR = "vectorstore"
LOG_FILE = "ingestion_log.json"

# Updated Link for the failing document
DOCUMENTS = [
  # ... (Keep your other docs) ...
  {
    # This link is more stable for direct download
    "document_name": "who_doing_what_matters",
    "link": "https://www.who.int/docs/default-source/mental-health/doing-what-matters-dark.pdf"
  },
  {
    "document_name": "who_coping_with_stress",
    "link": "https://www.who.int/docs/default-source/coronaviruse/coping-with-stress.pdf"
  },
  {
    "document_name": "nimh_stress_factsheet",
    "link": "https://www.nimh.nih.gov/sites/default/files/documents/health/publications/so-stressed-out-fact-sheet/Im-So-Stressed-Out.pdf"
  },
  {
    "document_name": "stress_management_handbook",
    "link": "https://www.cgg.gov.in/wp-content/uploads/2017/07/Stress-Management-Skill.pdf"
  },
  {
    "document_name": "cbt_triangle",
    "link": "https://scscounseling.com/wp-content/uploads/2023/09/CBT-Triangle.pdf"
  },
  {
    "document_name": "cognitive_distortions_nau",
    "link": "https://in.nau.edu/wp-content/uploads/sites/202/Cog.-Distortions.pdf"
  },
  {
    "document_name": "beck_cognitive_model",
    "link": "https://www.scirp.org/pdf/psych2025161_26904584.pdf"
  }
]

def load_processed_log():
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r") as f:
            return set(json.load(f))
    return set()

def save_processed_log(processed_set):
    with open(LOG_FILE, "w") as f:
        json.dump(list(processed_set), f)

def download_files(processed_set):
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    
    new_pdf_paths = []
    print(f"⬇️  Checking source documents...")
    
    for doc in DOCUMENTS:
        name = doc["document_name"]
        filename = f"{name}.pdf"
        file_path = os.path.join(DATA_DIR, filename)
        
        # Download if missing or invalid
        if not os.path.exists(file_path) or os.path.getsize(file_path) < 1000:
            try:
                print(f"   Downloading: {name}...")
                response = requests.get(doc["link"], headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
                
                if response.status_code == 200:
                    # Validation Check: Ensure it's actually a PDF
                    if response.content.startswith(b'%PDF'):
                        with open(file_path, "wb") as f:
                            f.write(response.content)
                        print(f"   ✅ Success: {name}")
                    else:
                        print(f"   ❌ Error: {name} returned HTML/Text, not PDF. (Skipping)")
                        continue
                else:
                    print(f"   ❌ Failed: {name} (Status {response.status_code})")
                    continue
            except Exception as e:
                print(f"   ❌ Error: {name} ({str(e)})")
                continue
        
        # Only add to processing list if it hasn't been ingested yet
        if filename not in processed_set:
            new_pdf_paths.append(file_path)
            
    return new_pdf_paths

def get_new_chats(processed_set):
    if not os.path.exists(CHATS_DIR):
        return []
    
    new_chats = []
    for filename in os.listdir(CHATS_DIR):
        if filename.endswith(".txt") and filename not in processed_set:
            new_chats.append(os.path.join(CHATS_DIR, filename))
    return new_chats

def ingest():
    # 1. Load History
    processed_files = load_processed_log()
    print(f"📜 Found {len(processed_files)} previously processed files.")

    # 2. Identify NEW content
    new_pdfs = download_files(processed_files)
    new_chats = get_new_chats(processed_files)

    if not new_pdfs and not new_chats:
        print("✅ No new content to ingest. Vector Database is up to date.")
        return

    # 3. Load NEW content
    new_docs = []
    
    # Process PDFs
    if new_pdfs:
        print(f"\n🔄 Processing {len(new_pdfs)} NEW PDF documents...")
        for file_path in new_pdfs:
            try:
                loader = PyPDFLoader(file_path)
                docs = loader.load()
                for doc in docs:
                    doc.metadata["source"] = os.path.basename(file_path)
                    doc.metadata["type"] = "knowledge_base"
                new_docs.extend(docs)
                processed_files.add(os.path.basename(file_path))
            except Exception as e:
                print(f"   ⚠️ Failed to read {file_path}: {e}")

    # Process Chats
    if new_chats:
        print(f"🔄 Processing {len(new_chats)} NEW chat logs...")
        for file_path in new_chats:
            try:
                loader = TextLoader(file_path)
                docs = loader.load()
                for doc in docs:
                    doc.metadata["source"] = f"Chat Log: {os.path.basename(file_path)}"
                    doc.metadata["type"] = "episodic_memory"
                new_docs.extend(docs)
                processed_files.add(os.path.basename(file_path))
            except Exception as e:
                print(f"   ⚠️ Failed to read {file_path}: {e}")

    # 4. Update Vector Store
    if new_docs:
        print(f"\n🧠 Embedding {len(new_docs)} new pages/chunks...")
        embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
        
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000, 
            chunk_overlap=200,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        splits = text_splitter.split_documents(new_docs)

        try:
            # Try loading existing DB to append
            vectorstore = FAISS.load_local(VECTORSTORE_DIR, embeddings, allow_dangerous_deserialization=True)
            vectorstore.add_documents(splits)
            print("   ➕ Appended to existing VectorStore.")
        except:
            # Create new if doesn't exist
            print("   🆕 Creating NEW VectorStore.")
            vectorstore = FAISS.from_documents(splits, embeddings)

        vectorstore.save_local(VECTORSTORE_DIR)
        save_processed_log(processed_files)
        print(f"✨ Success! Index updated.")
    
    else:
        print("⚠️  Files found but no text content extracted.")

if __name__ == "__main__":
    ingest()