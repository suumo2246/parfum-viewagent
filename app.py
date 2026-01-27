import streamlit as st
import time
from agents import get_agents
from PIL import Image

# New: parallel runner
from agents import run_all_pipelines_parallel_stream

# Page Config
st.set_page_config(
    page_title="Perfume Visualizer AI",
    page_icon="🎨",
    layout="wide"
)

# Custom CSS for aesthetics
st.markdown("""
<style>
    .stApp {
        background-color: #0e1117;
        color: #fafafa;
    }
    .agent-box {
        padding: 1rem;
        border-radius: 0.5rem;
        margin-bottom: 1rem;
        border: 1px solid #30333d;
    }
    .success-score {
        color: #00ff00;
        font-weight: bold;
    }
    .fail-score {
        color: #ff4b4b;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

st.title("🎨 Perfume to Painting: AI Synesthetic Studio")
st.markdown("Returns a Renaissance/Baroque masterpiece capturing the essence of your fragrance.")

# Initialize Session State
if "history" not in st.session_state:
    st.session_state.history = []
if "processing" not in st.session_state:
    st.session_state.processing = False
if "current_status" not in st.session_state:
    st.session_state.current_status = "Ready"

# Sidebar for Config/Status
with st.sidebar:
    st.header("Status Monitor")
    status_placeholder = st.empty()
    status_placeholder.info(st.session_state.current_status)

    st.divider()
    st.markdown("### Styles")
    STYLE_OPTIONS = {
        "old_master": "Old Master (Renaissance/Baroque)",
        "art_nouveau": "Art Nouveau (1890-1910)",
        "minimalist": "Minimalist (Modern)",
        "surrealist": "Surrealist (1920s-1950s)",
    }
    selected_styles = st.multiselect(
        "Select styles to generate (multiple allowed)",
        options=list(STYLE_OPTIONS.keys()),
        default=list(STYLE_OPTIONS.keys()),
        format_func=lambda k: STYLE_OPTIONS.get(k, k),
    )

    st.divider()
    st.markdown("### System Architecture")
    st.markdown("- **Agent 1**: Prompt Architect (Text → Prompt)")
    st.markdown("- **Agent 2**: Image Generator (Prompt → Image)")
    st.markdown("- **Agent 3**: Visual Critic (Image + Text → Critique)")

# Main Input
perfume_desc = st.text_area(
    "Describe the perfume (Notes, Atmosphere, Mood):",
    height=150,
    placeholder="Example: A fresh citrus opening with bergamot and lemon, heart of jasmine, base of white musk. Morning light, elegant and clean."
)

generate_btn = st.button("Generate Visualization", disabled=st.session_state.processing)

def update_status(text):
    st.session_state.current_status = text
    status_placeholder.info(text)

if generate_btn and perfume_desc:
    st.session_state.processing = True
    st.session_state.history = [] # Reset old single-style history
    if not selected_styles:
        st.warning("Please select at least one style.")
        st.session_state.processing = False
    else:
        update_status(f"Running {len(selected_styles)} style pipeline(s) in parallel...")

        try:
            if selected_styles:
                max_iterations = 3
                st.header(f"Results ({len(selected_styles)} Styles)")
                # Keep stable order
                master_order = ["old_master", "art_nouveau", "minimalist", "surrealist"]
                order = [k for k in master_order if k in selected_styles]
                cols = st.columns(len(order))

                # Placeholders per column so we can update as each style completes
                col_boxes = {}
                for idx, style_key in enumerate(order):
                    with cols[idx]:
                        col_boxes[style_key] = {
                            "container": st.container(),
                            "status": st.empty(),
                            "body": st.empty(),
                        }
                        col_boxes[style_key]["status"].info("Queued...")

                # Stream results as each completes
                completed = 0
                total = len(order)

                for style_key, r in run_all_pipelines_parallel_stream(
                    perfume_desc=perfume_desc,
                    max_iterations=max_iterations,
                    style_keys=order,
                ):
                    completed += 1
                    label = r.get("label", style_key)
                    box = col_boxes.get(style_key)
                    if not box:
                        continue

                    with box["container"]:
                        st.subheader(label)

                    if not r.get("ok"):
                        box["status"].error(f"Failed: {r.get('error', 'Unknown error')}")
                        box["body"].empty()
                    else:
                        history = r.get("history", [])
                        if not history:
                            box["status"].warning("No output")
                            box["body"].empty()
                        else:
                            final = history[-1]
                            box["status"].success(f"Done (Score: {final['score']}/10)")
                            with box["body"].container():
                                st.image(final["image"], caption=f"Final (Score: {final['score']}/10)")
                                with st.expander("Show iterations / prompts / critiques"):
                                    for h in history:
                                        st.markdown(f"### Iteration {h['iteration']} (Score: {h['score']}/10)")
                                        st.image(h["image"], caption=f"Iter {h['iteration']}")
                                        st.markdown("**Prompt**")
                                        st.code(h["prompt"])
                                        st.markdown("**Critique**")
                                        st.markdown(h["critique"])

                    update_status(f"Completed {completed}/{total} styles")

                update_status("Completed")

        except Exception as e:
            st.error(f"An error occurred: {str(e)}")
            import traceback
            st.code(traceback.format_exc())

        st.session_state.processing = False

# NOTE: Old single-style Evolution Gallery is intentionally left as-is but will not populate now

