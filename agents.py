import os
import time
import typing
from pathlib import Path
from dotenv import load_dotenv
from PIL import Image
import io

# New SDK Import
from google import genai
from google.genai import types

# Load environment variables
load_dotenv() # Fallback
BASE_DIR = Path(__file__).parent
env_path = BASE_DIR / ".env"
if env_path.exists():
    load_dotenv(env_path)

API_KEY = os.getenv("api_key")
if not API_KEY:
    # Try standard variable name just in case
    API_KEY = os.getenv("GOOGLE_API_KEY")

if not API_KEY:
    print("WARNING: API Key not found. Please set 'api_key' in .env")

# Define paths to skills
SKILL_PATHS = {
    "agent1": BASE_DIR / "skills" / "perfume-to-painting-prompt" / "SKILL.md",
    "agent3": BASE_DIR / "skills" / "synesthetic-art-critic" / "SKILL.md",
}

def load_skill(agent_name: str) -> str:
    """Loads the skill markdown file content."""
    path = SKILL_PATHS.get(agent_name)
    if path and path.exists():
        return path.read_text(encoding="utf-8")
    return ""

def validate_api_key():
    if not API_KEY:
        raise ValueError("API Key is missing. Please check your .env file contains 'api_key=YOUR_KEY'.")

class Agent1_PromptArchitect:
    def __init__(self):
        validate_api_key()
        self.skill_content = load_skill("agent1")
        # Initialize Client
        self.client = genai.Client(api_key=API_KEY)
        # Using Gemini 3 Pro Preview as requested/available
        self.model_name = "gemini-3-pro-preview"

    def run(self, perfume_description: str) -> typing.Tuple[str, str]:
        """
        Converts perfume description to an image generation prompt.
        Returns: (thought_log_jp, prompt)
        """
        system_instruction = f"""
{self.skill_content}

IMPORTANT OUTPUT INSTRUCTION:
1. Think step-by-step about how to translate the scent.
2. Output your thought process (reasoning) in **JAPANESE** FIRST.
3. Then provide the final prompt in English inside a code block ```prompt ... ```.
4. The final prompt MUST be in English as it is for an image generation model, but your explanation should be Japanese.
"""
        
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=f"Perfume Description:\n{perfume_description}\n\n{system_instruction}"
            )
            content = response.text
        except Exception as e:
            return f"Error in Agent 1 ({self.model_name}): {str(e)}", ""

        # Simple parsing logic
        thought_log = content
        prompt = ""
        
        if "```prompt" in content:
            parts = content.split("```prompt")
            if len(parts) > 1:
                prompt_part = parts[1].split("```")[0].strip()
                prompt = prompt_part
        elif "```" in content: # Fallback
             parts = content.split("```")
             # Try to find the block that looks like a prompt if possible, or just default to failover
             pass
        
        if not prompt:
             # If no prompt properly extracted, try to clean the whole text
             prompt = content.replace("```", "")

        return thought_log, prompt

class Agent2_ImageGenerator:
    def __init__(self):
        self.client = genai.Client(api_key=API_KEY)
        # Using standard Imagen 3.0
        self.model_name = 'imagen-3.0-generate-001'

    def run(self, prompt: str, reasoning: str = "") -> typing.Tuple[str, Image.Image]:
        """
        Generates an image from the prompt, optionally using the reasoning (thought signature).
        Returns: (status_log_jp, image_object)
        """
        status_log = f"画像生成中... モデル: {self.model_name}"
        
        # Combine reasoning and prompt if reasoning exists (Thought Signature requirement)
        final_prompt = prompt
        if reasoning:
            # Some models might prefer the reasoning to be part of the context or prompt
            final_prompt = f"--- Thought Process ---\n{reasoning}\n\n--- Image Prompt ---\n{prompt}"
        
        try:
            # New SDK image generation call
            response = self.client.models.generate_images(
                model=self.model_name,
                prompt=final_prompt,
                config=types.GenerateImagesConfig(
                    number_of_images=1,
                    include_rai_reason=True, 
                    output_mime_type="image/jpeg"
                )
            )
            
            if response.generated_images:
                image_bytes = response.generated_images[0].image.image_bytes
                image = Image.open(io.BytesIO(image_bytes))
                return status_log, image
            else:
                return status_log + " (No images returned)", None

        except Exception as e:
            # Fallback to Imagen 4 or others
            try:
                alt_model = 'imagen-4.0-generate-001' # Seen in list
                response = self.client.models.generate_images(
                    model=alt_model,
                    prompt=final_prompt,
                    config=types.GenerateImagesConfig(
                        number_of_images=1,
                        output_mime_type="image/jpeg"
                    )
                )
                if response.generated_images:
                    image_bytes = response.generated_images[0].image.image_bytes
                    image = Image.open(io.BytesIO(image_bytes))
                    return status_log + f" (Fallback to {alt_model})", image
            except Exception as e2:
                pass
            
            return f"画像生成エラー ({self.model_name}): {str(e)}", None


class Agent3_VisualCritic:
    def __init__(self):
        self.skill_content = load_skill("agent3")
        self.client = genai.Client(api_key=API_KEY)
        # Using Gemini 3 Pro Preview
        self.model_name = "gemini-3-pro-preview"

    def run(self, perfume_description: str, prompt: str, image: Image.Image) -> typing.Tuple[str, int, str]:
        """
        Critiques the image.
        """
        system_instruction = f"""
{self.skill_content}

IMPORTANT OUTPUT INSTRUCTION:
1. Analyze the inputs step-by-step.
2. Output your entire evaluation critique/reasoning in **JAPANESE**.
3. At the end, output a JSON block with the score and revised prompt.
Format:
```json
{{
  "score": <number 1-10>,
  "revised_prompt": "<full revised prompt in English if score < 8, or null>",
  "reasoning_summary": "<short summary>"
}}
```
"""
        
        try:
            # For multimodal in new SDK, we pass PIL image directly or bytes
            # It handles PIL images automatically usually.
            
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=[
                    f"Original Perfume Description: {perfume_description}\n\nCurrent Prompt: {prompt}\n\nMIMPOTANT: Evaluate the attached image based on this description.",
                    image,
                    system_instruction
                ]
            )
            content = response.text
        except Exception as e:
             return f"Error in Visual Critic: {str(e)}", 0, None
        
        thought_log = content
        
        import json
        import re
        
        score = 0
        revised_prompt = None
        
        json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                score = int(data.get("score", 0))
                revised_prompt = data.get("revised_prompt")
            except:
                pass
        
        return thought_log, score, revised_prompt

def get_agents():
    return Agent1_PromptArchitect(), Agent2_ImageGenerator(), Agent3_VisualCritic()
