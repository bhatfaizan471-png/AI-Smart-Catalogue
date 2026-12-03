import os
import streamlit as st
import firebase_admin
from firebase_admin import credentials, firestore

class FirebaseConfigError(RuntimeError):
    pass

class FirebaseService:
    """Service to handle product metadata storage and retrieval via Firebase Firestore."""

    def __init__(self):
        self._initialize()
        self.db = firestore.client()

    @staticmethod
    def _get_setting(env_name, secret_name):
        value = os.getenv(env_name)
        if value:
            return value
        try:
            return st.secrets.get(secret_name)
        except Exception:
            return None

    def _resolve_service_account_path(self, path_str):
        if not path_str:
            return None
        # Check direct path
        if os.path.isfile(path_str):
            return path_str
        # Check relative to project root
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        candidate = os.path.join(project_root, path_str)
        if os.path.isfile(candidate):
            return candidate
        # Check inside .streamlit
        candidate_streamlit = os.path.join(project_root, ".streamlit", os.path.basename(path_str))
        if os.path.isfile(candidate_streamlit):
            return candidate_streamlit
        return None

    def _initialize(self):
        if firebase_admin._apps:
            return

        service_account_setting = self._get_setting("GOOGLE_APPLICATION_CREDENTIALS", "service_account_path")
        resolved_path = self._resolve_service_account_path(service_account_setting)

        if resolved_path:
            cred = credentials.Certificate(resolved_path)
        else:
            try:
                service_account_info = dict(st.secrets["firebase_service_account"])
                if isinstance(service_account_info.get("private_key"), str):
                    service_account_info["private_key"] = service_account_info["private_key"].replace("\\n", "\n")
                cred = credentials.Certificate(service_account_info)
            except Exception as exc:
                raise FirebaseConfigError(
                    "Firebase service account credentials not found. Ensure 'service_account_path' "
                    "or '[firebase_service_account]' is configured in .streamlit/secrets.toml."
                ) from exc

        # Initialize Firebase Admin app for Firestore only (no Storage bucket required)
        firebase_admin.initialize_app(cred)

    def save_product(self, product):
        """Saves product metadata dictionary into the 'products' Firestore collection."""
        self.db.collection("products").document(product["id"]).set(product)

    def get_products(self):
        """Fetches all products from Firestore ordered by creation date."""
        docs = self.db.collection("products").order_by(
            "created_at", direction=firestore.Query.DESCENDING
        ).stream()
        return [doc.to_dict() for doc in docs]
