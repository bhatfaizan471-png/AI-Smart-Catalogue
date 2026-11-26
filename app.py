import streamlit as st
from PIL import Image
from io import BytesIO
from datetime import datetime, timezone
import uuid

from services.firebase_service import FirebaseService, FirebaseConfigError
from services.cloudinary_service import CloudinaryService, CloudinaryConfigError
from services.cv_processor import enhance_image, remove_background, image_to_png_bytes

st.set_page_config(page_title="Artisan Smart Catalogue", page_icon="🧵", layout="wide")

st.title("🧵 Artisan Smart Catalogue")
st.caption("SIH26090 • AI-driven product presentation for marginalized artisans")
st.info("Upload a handmade product photo, improve it with Computer Vision, and publish it to your digital catalogue.")

@st.cache_resource
def get_firebase():
    return FirebaseService()

@st.cache_resource
def get_cloudinary():
    return CloudinaryService()

def show_connections():
    st.sidebar.header("Backend Services")
    fb_service = None
    cd_service = None

    try:
        fb_service = get_firebase()
        st.sidebar.success("Firebase Firestore connected")
    except Exception as exc:
        st.sidebar.error("Firebase Firestore is not configured")
        st.sidebar.caption(str(exc))

    try:
        cd_service = get_cloudinary()
        st.sidebar.success(f"Cloudinary connected ({cd_service.cloud_name})")
    except Exception as exc:
        st.sidebar.error("Cloudinary is not configured")
        st.sidebar.caption(str(exc))

    return fb_service, cd_service

firebase, cloudinary_svc = show_connections()

tab_upload, tab_catalogue, tab_about = st.tabs(["➕ Add product", "🛍️ Product catalogue", "ℹ️ About this project"])

with tab_upload:
    st.subheader("Create a product listing")
    left, right = st.columns([1, 1])
    with left:
        uploaded = st.file_uploader("Upload product image", type=["jpg", "jpeg", "png", "webp"])
        if uploaded:
            original = Image.open(uploaded).convert("RGB")
            st.image(original, caption="Original image", use_container_width=True)
    with right:
        product_name = st.text_input("Product name", placeholder="e.g. Handmade walnut-wood bowl")
        category = st.selectbox("Category", [
            "Handicrafts", "Jewellery", "Textiles", "Woodwork", "Pottery",
            "Paintings", "Home decor", "Toys", "Other"
        ])
        price = st.number_input("Price (₹)", min_value=0.0, value=0.0, step=50.0)
        description = st.text_area("Product description", placeholder="Describe the material, craft and story behind this product.")
        artisan_name = st.text_input("Artisan / seller name")
    st.markdown("#### Computer Vision processing")
    method = st.radio(
        "Background processing method",
        ["AI background removal (rembg)", "GrabCut segmentation (OpenCV)", "Keep original background"],
        horizontal=True
    )
    enhance = st.checkbox("Apply brightness / contrast enhancement", value=True)
    if uploaded:
        try:
            processed = original.copy()
            if enhance:
                processed = enhance_image(processed)
            if method == "AI background removal (rembg)":
                processed = remove_background(processed, method="rembg")
            elif method == "GrabCut segmentation (OpenCV)":
                processed = remove_background(processed, method="grabcut")
            st.image(processed, caption="Processed preview", use_container_width=True)
            st.caption("The processing preview is generated locally using OpenCV / rembg.")
            st.download_button(
                "Download processed PNG",
                data=image_to_png_bytes(processed),
                file_name="processed_product.png",
                mime="image/png"
            )
        except Exception as exc:
            processed = original
            st.warning(f"Could not process image: {exc}")
    else:
        processed = None
        st.caption("Upload an image to see the processing preview.")

    can_publish = (uploaded is not None and firebase is not None and cloudinary_svc is not None)
    if st.button("Publish product to Catalogue", type="primary", disabled=(not can_publish)):
        if not product_name.strip():
            st.error("Please enter a product name.")
        elif firebase is None:
            st.error("Configure Firebase Firestore before publishing.")
        elif cloudinary_svc is None:
            st.error("Configure Cloudinary before publishing.")
        else:
            with st.spinner("Uploading image to Cloudinary and saving details to Firestore..."):
                try:
                    product_id = str(uuid.uuid4())
                    image_bytes = image_to_png_bytes(processed if processed is not None else original)
                    
                    # 1. Upload image to Cloudinary (image storage)
                    image_url = cloudinary_svc.upload_product_image(product_id, image_bytes)

                    # 2. Save metadata + Cloudinary URL to Firebase Firestore
                    record = {
                        "id": product_id,
                        "product_name": product_name.strip(),
                        "category": category,
                        "price": float(price),
                        "description": description.strip(),
                        "artisan_name": artisan_name.strip(),
                        "image_url": image_url,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                        "cv_processing": {
                            "method": method,
                            "enhancement_applied": bool(enhance)
                        }
                    }
                    firebase.save_product(record)
                    st.success("Product published successfully! Image hosted on Cloudinary and metadata saved in Firestore.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not publish product: {exc}")
                    st.info("Check your Cloudinary credentials and Firebase Firestore configuration.")

with tab_catalogue:
    st.subheader("Published products")
    if firebase is None:
        st.warning("Connect Firebase Firestore to view products.")
    else:
        try:
            products = firebase.get_products()
            if not products:
                st.info("No products yet. Add the first artisan product using the 'Add product' tab.")
            else:
                cols = st.columns(3)
                for index, product in enumerate(products):
                    with cols[index % 3]:
                        image_url = product.get("image_url", "")
                        if image_url:
                            try:
                                st.image(image_url, use_container_width=True)
                            except Exception:
                                st.caption("Product image could not be loaded.")
                        st.markdown(f"**{product.get('product_name', 'Unnamed product')}**")
                        st.caption(f"{product.get('category', 'Other')} • ₹{product.get('price', 0):,.2f}")
                        if product.get("artisan_name"):
                            st.caption(f"Artisan: {product['artisan_name']}")
                        st.write(product.get("description", ""))
        except Exception as exc:
            st.error(f"Could not load catalogue: {exc}")

with tab_about:
    st.subheader("Project overview")
    st.write(
        "This student-level FCV prototype supports artisans by preparing product photographs "
        "and organizing them into a digital catalogue. It demonstrates image enhancement, "
        "colour handling, foreground/background segmentation and cloud-based product records."
    )
    st.markdown("""
    **Computer Vision concepts demonstrated**
    - Image enhancement using CLAHE and contrast adjustment.
    - Foreground/background segmentation using OpenCV GrabCut.
    - Optional AI-assisted background removal using rembg.
    - PNG image generation with transparency.
    - Product image and metadata organization.

    **Architecture:**
    - **Cloudinary:** Cloud storage for processed product images.
    - **Firebase Firestore:** NoSQL database for product metadata and catalogue records (no paid Firebase Storage required).

    **Important:** This is an academic prototype, not a complete marketplace. It does not yet
    include payments, shipping, customer orders, recommendations or verified AI product recognition.
    """)
    st.markdown("**Tech stack:** Python • Streamlit • OpenCV • Pillow • Firebase Firestore • Cloudinary")
