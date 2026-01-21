import streamlit as st
import time
from agents import get_agents
from PIL import Image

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
    st.session_state.history = [] # Reset history
    update_status("Initializing Agents...")
    
    try:
        agent1, agent2, agent3 = get_agents()
        
        # --- PHASE 1: Agent 1 (Prompting) ---
        update_status("Agent 1 (Prompt Architect) is thinking...")
        with st.chat_message("assistant", avatar="📝"):
            st.write("**Agent 1 Thinking Process:**")
            log_placeholder_1 = st.empty()
            
            thought_log_1, current_prompt = agent1.run(perfume_desc)
            log_placeholder_1.markdown(thought_log_1)
            
            st.success("Initial Prompt Generated!")
            with st.expander("Show Prompt"):
                st.code(current_prompt)

        # Iterate (Max 3 loops)
        max_iterations = 3
        
        for i in range(max_iterations):
            iteration_label = f"Iteration {i+1}/{max_iterations}"
            st.markdown(f"### {iteration_label}")
            update_status(f"Agent 2 Generating Image ({iteration_label})...")
            
            # --- PHASE 2: Agent 2 (Generation) ---
            with st.chat_message("assistant", avatar="🎨"):
                st.write(f"**Agent 2 Generating Image...**")
                
                # Setup columns for side-by-side if history exists to compare? 
                # For now just show current result
                
                # Pass reasoning (thought signature) to Image Generator
                gen_log, generated_image = agent2.run(current_prompt, reasoning=thought_log_1)
                
                if generated_image:
                    st.image(generated_image, caption=f"Generated Result ({iteration_label})")
                else:
                    st.error("Image generation failed.")
                    st.error(gen_log)
                    break
            
            # --- PHASE 3: Agent 3 (Critique) ---
            update_status(f"Agent 3 Critiquing ({iteration_label})...")
            with st.chat_message("assistant", avatar="🧐"):
                st.write("**Agent 3 Visual Critique:**")
                log_placeholder_3 = st.empty()
                
                thought_log_3, score, revised_prompt_instruction = agent3.run(perfume_desc, current_prompt, generated_image)
                
                log_placeholder_3.markdown(thought_log_3)
                
                st.markdown(f"**Score: {score}/10**")
                
                # Save to history
                st.session_state.history.append({
                    "iteration": i+1,
                    "image": generated_image,
                    "prompt": current_prompt,
                    "score": score,
                    "critique": thought_log_3
                })

                if score >= 8:
                    st.balloons()
                    st.success("Target Quality Achieved! Stopping loop.")
                    update_status("Completed (Success)")
                    break
                
                if i < max_iterations - 1:
                    if revised_prompt_instruction:
                        st.info("Agent 3 provided a revised prompt. Improving...")
                        current_prompt = revised_prompt_instruction # In my agent logic, Agent 3 returns the full new prompt if parsing succeeds
                    else:
                        st.warning("Score low but no revised prompt extracted. Stopping.")
                        break
                else:
                    st.warning("Max iterations reached.")
                    update_status("Completed (Max Iterations)")

    except Exception as e:
        st.error(f"An error occurred: {str(e)}")
        import traceback
        st.code(traceback.format_exc())
    
    st.session_state.processing = False

# Display History / Evolution at the bottom
if st.session_state.history:
    st.divider()
    st.header("Evolution Gallery")
    
    cols = st.columns(len(st.session_state.history))
    for idx, entry in enumerate(st.session_state.history):
        with cols[idx]:
            st.image(entry["image"], caption=f"Iter {entry['iteration']} (Score: {entry['score']})")
            with st.expander("Prompt used"):
                st.text(entry["prompt"][:100] + "...")

