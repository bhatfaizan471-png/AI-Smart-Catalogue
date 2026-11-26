import firebase_admin
from firebase_admin import credentials, firestore
import os

key_path = os.path.join(
    os.path.dirname(__file__),
    ".streamlit",
    "serviceAccountKey.json"
)

cred = credentials.Certificate(key_path)
firebase_admin.initialize_app(cred)

db = firestore.client()

db.collection("connection_test").document("test").set({
    "status": "Connected successfully",
    "project": "Smart Catalogue"
})

print("SUCCESS! Firebase Firestore connected.")
print("Test document created successfully.")