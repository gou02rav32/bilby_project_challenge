# Part 3: Search System Architecture Design

This document outlines the architecture for a scalable system to enable natural language querying over the parsed financial documents, as required by the hiring task.

## 1. Architecture Diagram

[search_system_arch.drawio.pdf](search_system_arch.drawio.pdf)

[search_system_arch.xml](search_system_arch.xml)

The diagram would show the following flow:
`PDF Parsing Pipeline` -> `Message Queue (Kafka)` -> `Indexing Service` -> `Vector DB (Pinecone)` AND `Search Engine (Elasticsearch)` -> `Query API (RAG)` -> `User`

## 2. System Components and Technology Stack

| Component | Technology | Rationale |
| :--- | :--- | :--- |
| **1. PDF Parser** | Python, `pdfplumber`, `camelot` | The system already built. It acts as the "Producer" of structured data. |
| **2. Message Queue** | **Apache Kafka** | **Decoupling & Scalability:** Decouples parsing from indexing. If the search engine is down, parsers can still push data to Kafka, which acts as a durable buffer. [cite_start]This ensures no data is lost and allows the indexer to process at its own pace[cite: 163, 165]. |
| **3. Indexing Service**| Python (Async Worker) | **Transformation:** A dedicated, scalable service that consumes JSON from Kafka. Its sole job is to: 1. Generate vector embeddings for text fields. 2. Write the final document to both search engines. |
| **4. Embedding Model** | **Sentence-Transformers** (e.g., `all-MiniLM-L6-v2`) | **High-Speed & Open-Source:** Provides excellent sentence embeddings for semantic search without relying on a costly external API. It's lightweight enough to run within the Indexing Service. |
| **5. Search Engine** | **Elasticsearch** | **Keyword & Structured Search:** The best tool for structured data, full-text keyword search, and filtering. It will store the JSON data and handle queries like "find all `bulk_deal` reports for company 'XYZ' after `2024-01-01`". |
| **6. Vector Database**| **Pinecone** / **Weaviate** | **Semantic Search:** A specialized database built for extremely fast k-Nearest Neighbors (kNN) vector search. It will store *only* the document ID and its text embedding. This is crucial for "natural language" queries. |
| **7. Query API** | **FastAPI** (Python) | **Hybrid Search & RAG:** The single endpoint for users. It implements the Retrieval-Augmented Generation (RAG) pattern. |

## 3. Data Flow and Design Decisions

### Ingestion Flow (Parsing to Indexing) 

1.  **Produce:** The `DocumentPipeline` finishes parsing a PDF. Instead of writing to a JSON file, it serializes the `ParsedDocument` model to JSON and **produces it as a message to a Kafka topic** (e.g., `parsed_documents`).
2.  **Consume:** The `Indexing Service` (which can be scaled horizontally) consumes messages from this topic.
3.  **Transform:** For each document, the service takes the `full_text_context` field and passes it to the `Sentence-Transformers` model to generate a 384-dimension vector embedding.
4.  **Index (Hybrid Store):**
    * **Elasticsearch:** The service writes the *entire JSON document* (metadata, report_data, etc.) to an Elasticsearch index. The vector is *also* stored here in an `dense_vector` field.
    * **Vector DB (Optional but Recommended):** For extreme scale, the service writes *only* the `doc_id` and the `vector` to a dedicated vector DB like Pinecone. Elasticsearch's vector search is good, but a dedicated service is often faster.

### Query Flow (Natural Language to Answer)

This architecture enables powerful **Hybrid Search**, which is essential for accurate financial search.

A user asks: "**What resolutions were passed by 'Shenzhen Tech Co' regarding dividends in Q3 2024?**"

1.  **Query API Receives Request:** The API receives the natural language query.
2.  **Parallel Search:**
    * **Keyword/Filter Search (Elasticsearch):** The API extracts entities from the query (e.g., `company: "Shenzhen Tech Co"`, `date_range: Q3 2024`, `keyword: "dividends"`). It runs a *filtered search* on Elasticsearch to get a list of candidate documents.
    * **Semantic Search (Vector DB):** The API passes the *entire query string* to the `Sentence-Transformers` model to get a "query vector." It searches the Vector DB for document vectors that are *semantically similar* (kNN search). This finds documents that talk about "payouts" or "shareholder returns" even if they don't use the word "dividend."
3.  **Retrieve & Re-rank (RAG):** The API gets two lists of results. It combines them, re-ranks them (e.g., using Reciprocal Rank Fusion), and retrieves the full text/data for the top 5 results from Elasticsearch.
4.  **Generate (RAG):** The API passes the original query and the retrieved document snippets to a Large Language Model (LLM) (e.g., GPT-4 or a local model) with a prompt like: "Based on these documents, answer the user's question: ...".
5.  **Respond:** The LLM generates a concise, natural language answer (e.g., "On 2024-09-20, Shenzhen Tech Co passed resolution 2024-005, approving a Q3 dividend of $0.10 per share.") and provides the source document URLs.

## 4. Scaling and Deployment

* **Scalability:** Every component is horizontally scalable.
    * `PDF Parser` can be run on multiple machines (e.g., as AWS Lambda functions or Kubernetes pods).
    * `Kafka` scales by adding brokers and partitions.
    * `Indexing Service`, `Elasticsearch`, and the `Query API` can all be scaled by adding more pods/nodes in a Kubernetes cluster.
* **Deployment:** The entire system would be deployed on a cloud provider (e.g., AWS, GCP) using **Kubernetes (EKS/GKE)** for service orchestration and scaling. `Elasticsearch` and `Kafka` can be used as managed services to reduce operational overhead.