import os
import streamlit as st
import cloudinary
import cloudinary.api
import cloudinary.uploader


class CloudinaryConfigError(RuntimeError):
    """Raised when Cloudinary configuration is missing or invalid."""
    pass


class CloudinaryService:
    """Service to handle image upload and management on Cloudinary."""

    def __init__(self):
        self._initialize()

    def _initialize(self):
        url = None
        # Try reading from Streamlit secrets first
        try:
            if "CLOUDINARY_URL" in st.secrets:
                url = st.secrets["CLOUDINARY_URL"]
        except Exception:
            pass

        # Fallback to environment variable
        if not url:
            url = os.environ.get("CLOUDINARY_URL")

        url = str(url).strip() if url else ""
        if not url:
            raise CloudinaryConfigError(
                "Missing Cloudinary credentials. Please set 'CLOUDINARY_URL' in .streamlit/secrets.toml."
            )

        os.environ["CLOUDINARY_URL"] = url
        cloudinary.reset_config()

        config = cloudinary.config()
        if not config.cloud_name:
            raise CloudinaryConfigError(
                "Failed to parse Cloudinary configuration from CLOUDINARY_URL."
            )

    @property
    def cloud_name(self) -> str:
        """Returns the configured cloud name."""
        return cloudinary.config().cloud_name or ""

    def ping(self) -> bool:
        """Pings Cloudinary API to verify connectivity and credentials."""
        try:
            response = cloudinary.api.ping()
            return response.get("status") == "ok"
        except Exception:
            return False

    def upload_product_image(
        self,
        product_id: str,
        image_bytes: bytes,
        folder: str = "smart_catalogue/products"
    ) -> str:
        """
        Uploads in-memory image bytes to Cloudinary.
        Returns the secure HTTPS URL of the uploaded image.
        """
        try:
            result = cloudinary.uploader.upload(
                image_bytes,
                public_id=product_id,
                folder=folder,
                overwrite=True,
                resource_type="image"
            )
            secure_url = result.get("secure_url")
            if not secure_url:
                raise RuntimeError("Cloudinary did not return a secure URL for the uploaded image.")
            return secure_url
        except Exception as exc:
            raise RuntimeError(f"Cloudinary image upload failed: {exc}") from exc
