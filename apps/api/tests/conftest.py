import os
import sys
from pathlib import Path

# Provide mock environment variables for test collection and execution when missing
os.environ.setdefault("SUPABASE_URL", "https://mock-project.supabase.co")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "mock-service-role-key-for-ci-testing")
os.environ.setdefault("SUPABASE_JWT_SECRET", "mock-jwt-secret-key-for-ci-testing-32-chars")
os.environ.setdefault("ENVIRONMENT", "test")

# Ensure app module is importable in tests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

