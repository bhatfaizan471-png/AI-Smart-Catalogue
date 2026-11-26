import os
from io import BytesIO
import streamlit as st
import cloudinary
import cloudinary.api
import cloudinary.uploader
from PIL import Image

st.set_page_config(page_title="Test Cloudinary Connection", page_icon="☁️")

st.title("☁️ Cloudinary Connection Test")
st.caption("Testing Cloudinary authentication and upload capabilities using Streamlit secrets.")

# 1. Verify secrets presence
if "CLOUDINARY_URL" not in st.secrets:
    st.error("Missing 'CLOUDINARY_URL' in `.streamlit/secrets.toml`.")
    st.info("Please ensure `.streamlit/secrets.toml` contains your Cloudinary URL.")
    print("ERROR: Missing 'CLOUDINARY_URL' in st.secrets.")
else:
    # 2. Configure Cloudinary using the secret URL
    os.environ["CLOUDINARY_URL"] = st.secrets["CLOUDINARY_URL"]
    cloudinary.reset_config()

    config = cloudinary.config()
    cloud_name = config.cloud_name

    if not cloud_name:
        st.error("Failed to parse cloud name from `CLOUDINARY_URL`.")
        print("ERROR: Failed to parse cloud name from CLOUDINARY_URL.")
    else:
        st.success("Cloudinary configuration loaded successfully!")
        st.write(f"**Connected Cloud Name:** `{cloud_name}`")
        print(f"SUCCESS: Cloudinary configuration loaded. Cloud Name: {cloud_name}")

        # 3. Test API Ping (Authentication check)
        st.subheader("1. API Authentication Ping")
        try:
            ping_response = cloudinary.api.ping()
            if ping_response.get("status") == "ok":
                st.success("API Ping successful! Cloudinary credentials are valid.")
                print("SUCCESS: Cloudinary API Ping succeeded.")
            else:
                st.warning(f"API Ping returned unexpected status: {ping_response.get('status')}")
                print(f"WARNING: API Ping returned status: {ping_response.get('status')}")
        except Exception as exc:
            st.error(f"Cloudinary API Ping failed: {exc}")
            print(f"ERROR: Cloudinary API Ping failed: {exc}")

        # 4. Test real image upload
        st.subheader("2. Test Image Upload")
        st.caption("Upload a small sample image to confirm storage write permissions.")

        # Upload a minimal 100x100 colored square test image
        if st.button("Run Test Upload", type="primary"):
            with st.spinner("Uploading test image to Cloudinary..."):
                try:
                    test_image = Image.new("RGB", (100, 100), color=(41, 128, 185))
                    buffer = BytesIO()
                    test_image.save(buffer, format="PNG")
                    buffer.seek(0)

                    upload_result = cloudinary.uploader.upload(
                        buffer.getvalue(),
                        folder="smart_catalogue/test",
                        public_id="ping_test_image",
                        overwrite=True,
                        resource_type="image"
                    )

                    secure_url = upload_result.get("secure_url")
                    st.success("Test image uploaded to Cloudinary successfully!")
                    st.write(f"**Image Format:** `{upload_result.get('format')}`")
                    st.write(f"**Public ID:** `{upload_result.get('public_id')}`")
                    if secure_url:
                        st.image(secure_url, caption="Uploaded test image from Cloudinary", width=120)
                    print("SUCCESS: Test image uploaded to Cloudinary.")
                except Exception as exc:
                    st.error(f"Test image upload failed: {exc}")
                    print(f"ERROR: Test image upload failed: {exc}")
