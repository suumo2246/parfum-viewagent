import os
import time
import typing
from pathlib import Path
from dotenv import load_dotenv
from PIL import Image
import io

# New: for parallel execution
import concurrent.futures
import threading
import random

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
    # Old Master (existing)
    "agent1": BASE_DIR / "skills" / "perfume-to-painting-prompt" / "SKILL.md",
    "agent3": BASE_DIR / "skills" / "synesthetic-art-critic" / "SKILL.md",

    # New styles
    "agent1_art_nouveau": BASE_DIR / "skills" / "perfume-to-art-nouveau-prompt" / "SKILL.md",
    "agent3_art_nouveau": BASE_DIR / "skills" / "art-nouveau-synesthetic-critic" / "SKILL.md",

    "agent1_minimalist": BASE_DIR / "skills" / "perfume-to-minimalist-prompt" / "SKILL.md",
    "agent3_minimalist": BASE_DIR / "skills" / "minimalist-synesthetic-critic" / "SKILL.md",

    "agent1_surrealist": BASE_DIR / "skills" / "perfume-to-surrealist-prompt" / "SKILL.md",
    "agent3_surrealist": BASE_DIR / "skills" / "surrealist-synesthetic-critic" / "SKILL.md",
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

# New: style-aware prompt architect
class Agent1_StyledPromptArchitect(Agent1_PromptArchitect):
    def __init__(self, skill_key: str):
        validate_api_key()
        self.skill_content = load_skill(skill_key)
        self.client = genai.Client(api_key=API_KEY)
        self.model_name = "gemini-3-pro-preview"


class Agent2_ImageGenerator:
    def __init__(self):
        self.client = genai.Client(api_key=API_KEY)
        # NOTE: imagen-3.0-generate-001 is not available in some projects/APIs.
        # Prefer Imagen 4, with auto-fallback.
        self.model_name = 'imagen-4.0-fast-generate-001'

    def _pick_available_model(self) -> str:
        """Pick an available Imagen model if the configured one is not found."""
        preferred = [
            self.model_name,
            'imagen-4.0-generate-001',
            'imagen-4.0-ultra-generate-001',
            'imagen-4.0-generate-preview-06-06',
            'imagen-4.0-ultra-generate-preview-06-06',
        ]
        try:
            names = [m.name for m in self.client.models.list() if getattr(m, 'name', None)]
            available = set(names)
            for short in preferred:
                full = short if short.startswith('models/') else f'models/{short}'
                if full in available:
                    return short
        except Exception:
            pass
        return self.model_name

    def run(self, prompt: str, reasoning: str = "") -> typing.Tuple[str, Image.Image]:
        """
        Generates an image from the prompt, optionally using the reasoning (thought signature).
        Returns: (status_log_jp, image_object)
        """
        model_to_use = self._pick_available_model()
        status_log = f"画像生成中... モデル: {model_to_use}"

        # Combine reasoning and prompt if reasoning exists (Thought Signature requirement)
        final_prompt = prompt
        if reasoning:
            final_prompt = f"--- Thought Process ---\n{reasoning}\n\n--- Image Prompt ---\n{prompt}"

        try:
            response = self.client.models.generate_images(
                model=model_to_use,
                prompt=final_prompt,
                config=types.GenerateImagesConfig(
                    number_of_images=1,
                    include_rai_reason=True,
                    output_mime_type="image/jpeg",
                ),
            )

            if response.generated_images:
                image_bytes = response.generated_images[0].image.image_bytes
                image = Image.open(io.BytesIO(image_bytes))
                return status_log, image
            else:
                return status_log + " (No images returned)", None

        except Exception as e:
            # Fallback attempts on NOT_FOUND or other errors
            for alt_model in [
                'imagen-4.0-generate-001',
                'imagen-4.0-fast-generate-001',
                'imagen-4.0-ultra-generate-001',
            ]:
                if alt_model == model_to_use:
                    continue
                try:
                    response = self.client.models.generate_images(
                        model=alt_model,
                        prompt=final_prompt,
                        config=types.GenerateImagesConfig(
                            number_of_images=1,
                            output_mime_type="image/jpeg",
                        ),
                    )
                    if response.generated_images:
                        image_bytes = response.generated_images[0].image.image_bytes
                        image = Image.open(io.BytesIO(image_bytes))
                        return status_log + f" (Fallback to {alt_model})", image
                except Exception:
                    continue

            return f"画像生成エラー ({model_to_use}): {str(e)}", None


class Agent3_VisualCritic:
    def __init__(self):
        self.skill_content = load_skill("agent3")
        self.client = genai.Client(api_key=API_KEY)
        # Using Gemini 3 Pro Preview
        self.model_name = "gemini-3-pro-preview"

    def run(self, perfume_description: str, prompt: str, image: Image.Image) -> typing.Tuple[str, int, str]:
        """Critiques the image."""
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
            # For multimodal in new SDK, we pass PIL image directly or bytes.
            # Limit concurrency for critic calls to avoid intermittent failures.
            def _do_call():
                with _CRITIC_SEMAPHORE:
                    return self.client.models.generate_content(
                        model=self.model_name,
                        contents=[
                            f"Original Perfume Description: {perfume_description}\n\nCurrent Prompt: {prompt}\n\nMIMPOTANT: Evaluate the attached image based on this description.",
                            image,
                            system_instruction,
                        ],
                    )

            response = _call_with_retries(_do_call, retries=int(os.getenv("CRITIC_RETRIES", "2")))
            content = response.text
        except Exception as e:
            return f"Error in Visual Critic: {str(e)}", 0, None

        thought_log = content

        import json
        import re

        score = 0
        revised_prompt = None

        json_match = re.search(r"```json\s*(.*?)\s*```", content, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                score = int(data.get("score", 0))
                revised_prompt = data.get("revised_prompt")
            except Exception:
                pass

        return thought_log, score, revised_prompt


class Agent3_StyledVisualCritic(Agent3_VisualCritic):
    """Style-specific visual critic (uses a different SKILL.md per style)."""

    def __init__(self, skill_key: str):
        self.skill_content = load_skill(skill_key)
        self.client = genai.Client(api_key=API_KEY)
        self.model_name = "gemini-3-pro-preview"


# --- Concurrency control for Gemini (critic) calls ---
# NOTE: Under parallel load, Gemini calls may intermittently fail. We serialize/limit critic calls
# while keeping image generation parallel.
_CRITIC_SEMAPHORE = threading.BoundedSemaphore(int(os.getenv("CRITIC_MAX_CONCURRENCY", "1")))


def _retry_sleep_seconds(attempt: int) -> float:
    # Exponential backoff with jitter
    base = min(8.0, 0.75 * (2 ** max(0, attempt - 1)))
    return base + random.random() * 0.25


def _call_with_retries(fn, *, retries: int = 2):
    last_exc: typing.Optional[Exception] = None
    for attempt in range(1, retries + 2):
        try:
            return fn()
        except Exception as e:
            last_exc = e
            if attempt >= retries + 1:
                break
            time.sleep(_retry_sleep_seconds(attempt))
    raise last_exc


def get_agents():
    return Agent1_PromptArchitect(), Agent2_ImageGenerator(), Agent3_VisualCritic()


# New: style set (4 parallel pipelines)
STYLE_PIPELINES = {
    "old_master": {
        "label": "Old Master (Renaissance/Baroque)",
        "prompt_skill": "agent1",
        "critic_skill": "agent3",
    },
    "art_nouveau": {
        "label": "Art Nouveau (1890-1910)",
        "prompt_skill": "agent1_art_nouveau",
        "critic_skill": "agent3_art_nouveau",
    },
    "minimalist": {
        "label": "Minimalist (Modern)",
        "prompt_skill": "agent1_minimalist",
        "critic_skill": "agent3_minimalist",
    },
    "surrealist": {
        "label": "Surrealist (1920s-1950s)",
        "prompt_skill": "agent1_surrealist",
        "critic_skill": "agent3_surrealist",
    },
}


def get_parallel_pipelines() -> dict:
    """Return 4 pipelines each with (prompt_agent, image_agent, critic_agent)."""
    image_agent = Agent2_ImageGenerator()
    pipelines = {}
    for key, cfg in STYLE_PIPELINES.items():
        pipelines[key] = {
            "label": cfg["label"],
            "agent1": Agent1_StyledPromptArchitect(cfg["prompt_skill"]),
            "agent2": image_agent,
            "agent3": Agent3_StyledVisualCritic(cfg["critic_skill"]),
        }
    return pipelines


def get_parallel_pipelines_filtered(style_keys: typing.Optional[typing.List[str]] = None) -> dict:
    """Return pipelines filtered by style_keys (order preserved by STYLE_PIPELINES)."""
    pipelines = get_parallel_pipelines()
    if not style_keys:
        return pipelines
    allowed = set(style_keys)
    return {k: v for k, v in pipelines.items() if k in allowed}


def run_pipeline_iterations(
    *,
    perfume_desc: str,
    pipeline: dict,
    max_iterations: int = 3,
) -> dict:
    """Run the same 3-phase iterative algorithm for a single style pipeline."""
    agent1 = pipeline["agent1"]
    agent2 = pipeline["agent2"]
    agent3 = pipeline["agent3"]

    thought_log_1, current_prompt = agent1.run(perfume_desc)

    history = []
    last_image = None

    # If the first iteration already passes, we still want to do one more iteration
    # when the critic indicates there are improvements.
    force_second_iteration_if_improvable = True

    for i in range(max_iterations):
        gen_log, generated_image = agent2.run(current_prompt, reasoning=thought_log_1)
        if not generated_image:
            return {
                "label": pipeline.get("label"),
                "ok": False,
                "error": gen_log,
                "thought_log_1": thought_log_1,
                "history": history,
            }

        last_image = generated_image
        thought_log_3, score, revised_prompt = agent3.run(perfume_desc, current_prompt, generated_image)

        # Try to detect "improvements exist" from critic JSON reasoning_summary.
        reasoning_summary = ""
        try:
            import re, json
            m = re.search(r"```json\s*(.*?)\s*```", thought_log_3, re.DOTALL)
            if m:
                data = json.loads(m.group(1))
                reasoning_summary = str(data.get("reasoning_summary") or "")
        except Exception:
            reasoning_summary = ""

        history.append({
            "iteration": i + 1,
            "image": generated_image,
            "prompt": current_prompt,
            "score": score,
            "critique": thought_log_3,
            "reasoning_summary": reasoning_summary,
        })

        if score >= 8:
            # If it passed on the first try, but critic hints improvements and we have a revised prompt,
            # force exactly one more iteration.
            improvable = bool(revised_prompt) and bool(reasoning_summary.strip())
            if force_second_iteration_if_improvable and i == 0 and improvable and (i + 1) < max_iterations:
                current_prompt = revised_prompt
                continue
            break

        if revised_prompt:
            current_prompt = revised_prompt
        else:
            break

    return {
        "label": pipeline.get("label"),
        "ok": True,
        "thought_log_1": thought_log_1,
        "history": history,
        "final_image": last_image,
    }


def run_all_pipelines_parallel(
    *,
    perfume_desc: str,
    max_iterations: int = 3,
    max_workers: int = 4,
) -> dict:
    """Run all style pipelines in parallel and return results keyed by style name."""
    pipelines = get_parallel_pipelines()
    results: dict = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        future_map = {
            ex.submit(
                run_pipeline_iterations,
                perfume_desc=perfume_desc,
                pipeline=pipe,
                max_iterations=max_iterations,
            ): style_key
            for style_key, pipe in pipelines.items()
        }

        for fut in concurrent.futures.as_completed(future_map):
            style_key = future_map[fut]
            try:
                results[style_key] = fut.result()
            except Exception as e:
                results[style_key] = {
                    "label": pipelines[style_key].get("label"),
                    "ok": False,
                    "error": str(e),
                    "history": [],
                }

    return results


def run_all_pipelines_parallel_stream(
    *,
    perfume_desc: str,
    max_iterations: int = 3,
    max_workers: int = 4,
    style_keys: typing.Optional[typing.List[str]] = None,
) -> typing.Iterator[typing.Tuple[str, dict]]:
    """Run all style pipelines in parallel and yield results as each style completes.

    Yields:
        (style_key, result_dict)
    """
    pipelines = get_parallel_pipelines_filtered(style_keys)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        future_map = {
            ex.submit(
                run_pipeline_iterations,
                perfume_desc=perfume_desc,
                pipeline=pipe,
                max_iterations=max_iterations,
            ): style_key
            for style_key, pipe in pipelines.items()
        }

        for fut in concurrent.futures.as_completed(future_map):
            style_key = future_map[fut]
            try:
                yield style_key, fut.result()
            except Exception as e:
                yield style_key, {
                    "label": pipelines[style_key].get("label"),
                    "ok": False,
                    "error": str(e),
                    "history": [],
                }
