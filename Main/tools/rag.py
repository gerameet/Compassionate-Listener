from langchain_core.tools import tool
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.retrievers import BM25Retriever
from langchain_community.document_loaders import PyPDFLoader
from sentence_transformers import CrossEncoder
import os
import glob

# 1. Setup Embeddings & Reranker (Load once)
embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

# Using a small, fast CrossEncoder model
RERANKER_MODEL = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')

# Global retrievers for hybrid search
FAISS_RETRIEVER = None
BM25_RETRIEVER = None

def setup_hybrid_retrievers():
    """Initialize both FAISS and BM25 retrievers for hybrid search."""
    global FAISS_RETRIEVER, BM25_RETRIEVER
    
    try:
        # Setup FAISS (Dense/Semantic) Retriever
        vectorstore = FAISS.load_local("vectorstore", embeddings, allow_dangerous_deserialization=True)
        FAISS_RETRIEVER = vectorstore.as_retriever(search_kwargs={"k": 10})
        print("✓ FAISS retriever initialized")
    except Exception as e:
        print(f"✗ FAISS retriever failed: {e}")
        FAISS_RETRIEVER = None
    
    try:
        # Setup BM25 (Keyword/Sparse) Retriever
        DATA_DIR = "rag_data"
        all_docs = []
        
        # Load all PDFs for BM25 index
        pdf_paths = glob.glob(os.path.join(DATA_DIR, "*.pdf"))
        if pdf_paths:
            for path in pdf_paths:
                try:
                    loader = PyPDFLoader(path)
                    all_docs.extend(loader.load())
                except Exception as e:
                    print(f"Warning: Error loading {path}: {e}")
        
        if all_docs:
            BM25_RETRIEVER = BM25Retriever.from_documents(all_docs, k=10)
            print(f"✓ BM25 retriever initialized with {len(all_docs)} documents")
        else:
            print("✗ No documents found for BM25 retriever")
            BM25_RETRIEVER = None
    except Exception as e:
        print(f"✗ BM25 retriever failed: {e}")
        BM25_RETRIEVER = None

# Initialize on import
setup_hybrid_retrievers()

def get_vectorstore():
    """Fallback function - kept for compatibility."""
    try:
        return FAISS.load_local("vectorstore", embeddings, allow_dangerous_deserialization=True)
    except:
        return None

def hybrid_retrieve(query: str):
    """
    Combine results from FAISS (semantic) and BM25 (keyword) retrievers.
    Returns deduplicated documents from both sources.
    """
    combined_docs = []
    doc_content_set = set()
    
    # Get FAISS results (semantic similarity)
    if FAISS_RETRIEVER:
        try:
            faiss_docs = FAISS_RETRIEVER.invoke(query)
            for doc in faiss_docs:
                if doc.page_content not in doc_content_set:
                    combined_docs.append(doc)
                    doc_content_set.add(doc.page_content)
        except Exception as e:
            print(f"FAISS retrieval error: {e}")
    
    # Get BM25 results (keyword matching)
    if BM25_RETRIEVER:
        try:
            bm25_docs = BM25_RETRIEVER.invoke(query)
            for doc in bm25_docs:
                if doc.page_content not in doc_content_set:
                    combined_docs.append(doc)
                    doc_content_set.add(doc.page_content)
        except Exception as e:
            print(f"BM25 retrieval error: {e}")
    
    return combined_docs

@tool
def rag_knowledge(query: str):
    """
    Use this tool ONLY in Step 5 to retrieve coping strategies, 
    grounding techniques, or psychoeducation materials.
    Uses hybrid retrieval (FAISS semantic + BM25 keyword search) for better recall.
    """
    
    # --- STEP 1: HYBRID RETRIEVAL (Recall) ---
    # Combine semantic (FAISS) and keyword (BM25) retrieval
    initial_docs = hybrid_retrieve(query)
    
    if not initial_docs:
        return "No relevant documents found in knowledge base."

    # --- STEP 2: RERANKING (Precision) ---
    # Prepare pairs for the CrossEncoder: [[query, doc_text], [query, doc_text], ...]
    pairs = [[query, doc.page_content] for doc in initial_docs]
    scores = RERANKER_MODEL.predict(pairs)
    
    # Attach scores to docs and sort by relevance
    scored_docs = sorted(
        zip(initial_docs, scores), 
        key=lambda x: x[1], 
        reverse=True
    )
    
    # --- STEP 3: FILTER & FORMAT ---
    # Take top 3 highest scored documents
    top_docs = scored_docs[:3]
    
    results = []
    for doc, score in top_docs:
        source = doc.metadata.get('source', 'Unknown')
        # Include the reranker score for transparency
        results.append(
            f"Source: {source} (Relevance Score: {score:.4f})\nContent: {doc.page_content}"
        )
    
    return "\n\n".join(results)