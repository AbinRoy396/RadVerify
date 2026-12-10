# System architecture

The original RAVEN dashboard and authenticated FastAPI routes share loopback port 8000. The operator enters the API key after opening the page. The frontend keeps it in tab memory and sends it in the request header. An optional Streamlit analysis workspace runs on port 8501. Both clients use the root api_server.py service.

FastAPI validates the upload and queues analysis. The pipeline passes the decoded image to frozen Phase 3 classification and optional calibrated experimental HC segmentation. Strict comparisons are generated independently and can abstain. Results remain in the job store by default, and local history retention is opt-in. History controls open or delete local entries. JSON and PDF omit raw input by default.

See [editable architecture](diagrams/architecture.mmd), [deployment](diagrams/deployment.mmd), and [verification](diagrams/verification.mmd).
