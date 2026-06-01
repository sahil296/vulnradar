--- a/backend/app/main.py
+++ b/backend/app/main.py
@@
-from app.ai.attack_chains import detect_chains
-from app.ai.commentary import get_commentary
-from app.ai.custom_agent_client import analyze_scan, chat
-from app.ai.model_client import is_available as model_is_available
-from app.ai.research_client import tor_status
-from app.ai.web_search import search_vulnerability, search_dark_web
+from app.ai.attack_chains import detect_chains
+from app.ai.commentary import get_commentary
+from app.ai.custom_agent_client import analyze_scan, chat
+from app.ai.model_client import is_available as model_is_available
+from app.ai.research_client import tor_status
+from app.ai.web_search import search_vulnerability, search_dark_web
@@
-from app.models.finding import Finding
-from app.models.scan import Scan
-from app.schemas.finding import FindingOut, ReportOut
+from app.models.finding import Finding
+from app.models.scan import Scan
+from app.schemas.finding import FindingOut, ReportOut
@@
-from app.services.agent_service import (
+from app.services.agent_service import (
@@
-from app.services.websocket_service import manager
+from app.services.websocket_service import manager
+
+# ------------------------------------------------------------------------
+#  File‑upload router
+# ------------------------------------------------------------------------
+from .routers import files  # new import
@@
-app = FastAPI(
+app = FastAPI(
@@
-    # Register the file router if it exists
-    #, otherwise avoid breaking imports
-    # (existing logic for other routers is omitted for brevity)
-    #app.include_router(files.router)
+    # Register the file router
+    app.include_router(files.router)
+
+    # Existing routers (scan, agent, runtime, osint, etc.) remain unchanged
