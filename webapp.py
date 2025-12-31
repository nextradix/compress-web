import streamlit as st
import pydicom
import io
import zipfile
from pydicom.uid import ExplicitVRLittleEndian, generate_uid

# 1. Page Config
st.set_page_config(page_title="CBCT Downsampler", page_icon="🦷", layout="centered")
st.title("🦷 CBCT Downsampler Web App")
st.write("Upload DICOM files to reduce file size while preserving Patient Metadata.")

# 2. Sidebar Settings
with st.sidebar:
    st.header("Settings")
    factor = st.slider("Downsample Factor", 2, 4, 2, help="2 = Half size (Recommended)")
    st.info("Files are processed in memory and deleted immediately after download.")

# 3. File Uploader
uploaded_files = st.file_uploader("Drop your .dcm files here", accept_multiple_files=True)

if uploaded_files:
    if st.button(f"Process {len(uploaded_files)} Files"):
        
        # UI Progress Bar
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        # Create ZIP in memory
        zip_buffer = io.BytesIO()
        success_count = 0
        total = len(uploaded_files)

        with zipfile.ZipFile(zip_buffer, "a", zipfile.ZIP_DEFLATED, False) as zf:
            for i, uploaded_file in enumerate(uploaded_files):
                try:
                    # Read file from RAM
                    ds = pydicom.dcmread(uploaded_file, force=True)
                    
                    # Decompress if needed
                    try:
                        ds.decompress()
                    except:
                        pass 

                    if hasattr(ds, 'PixelData'):
                        # --- DOWNSAMPLE LOGIC ---
                        pixel_array = ds.pixel_array
                        downsampled = pixel_array[::factor, ::factor]
                        
                        # Update Dimensions
                        ds.Rows, ds.Columns = downsampled.shape
                        if "PixelSpacing" in ds:
                            ds.PixelSpacing = [float(x)*factor for x in ds.PixelSpacing]

                        # --- FIX METADATA (The crucial part) ---
                        # Convert to standard Uncompressed
                        ds.PixelData = downsampled.astype(pixel_array.dtype).tobytes()
                        ds.is_little_endian = True
                        ds.is_implicit_VR = False
                        ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
                        
                        # New Unique ID
                        new_uid = generate_uid()
                        ds.SOPInstanceUID = new_uid
                        ds.file_meta.MediaStorageSOPInstanceUID = new_uid

                        # Save to ZIP
                        # write_like_original=False ensures the header is fixed
                        with io.BytesIO() as temp_buffer:
                            ds.save_as(temp_buffer, write_like_original=False)
                            zf.writestr(uploaded_file.name, temp_buffer.getvalue())
                        
                        success_count += 1
                
                except Exception as e:
                    print(f"Error: {e}")

                # Update Progress
                progress_bar.progress(int((i + 1) / total * 100))
                status_text.text(f"Processing {i+1}/{total}...")

        # 4. Download Button
        if success_count > 0:
            st.success(f"✅ Success! {success_count} images processed.")
            st.download_button(
                label="⬇️ Download Result (ZIP)",
                data=zip_buffer.getvalue(),
                file_name="downsampled_cbct.zip",
                mime="application/zip"
            )
        else:
            st.error("No valid DICOMs found.")