"""Video Generator using AI image models + ffmpeg for document video summaries."""

import asyncio
import logging
import os
import time
import hashlib
import tempfile
import base64
import subprocess
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import io

logger = logging.getLogger(__name__)


class VideoOrientation(str, Enum):
    """Video orientation options."""
    LANDSCAPE = "landscape"  # 16:9 (1920x1080)
    PORTRAIT = "portrait"  # 9:16 (1080x1920)
    SQUARE = "square"  # 1:1 (1080x1080)


class VideoDetailLevel(str, Enum):
    """Detail level for video content."""
    CONCISE = "concise"  # 3-5 scenes
    STANDARD = "standard"  # 5-8 scenes
    DETAILED = "detailed"  # 8-12 scenes


@dataclass
class VideoConfig:
    """Configuration for video generation."""
    orientation: VideoOrientation = VideoOrientation.LANDSCAPE
    detail_level: VideoDetailLevel = VideoDetailLevel.STANDARD
    include_audio: bool = True
    audio_language: str = "en-US"
    scene_duration: float = 5.0  # seconds per scene


@dataclass
class VideoResult:
    """Result of video generation."""
    success: bool
    video_path: Optional[str] = None
    duration_seconds: float = 0.0
    file_size_bytes: int = 0
    title: str = ""
    processing_time_ms: float = 0.0
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


# Resolution mapping
RESOLUTIONS = {
    VideoOrientation.LANDSCAPE: (1920, 1080),
    VideoOrientation.PORTRAIT: (1080, 1920),
    VideoOrientation.SQUARE: (1080, 1080),
}

# Scene count by detail level
SCENE_COUNTS = {
    VideoDetailLevel.CONCISE: 4,
    VideoDetailLevel.STANDARD: 6,
    VideoDetailLevel.DETAILED: 10,
}

# OpenRouter image generation models (in order of preference)
IMAGE_MODELS = [
    "black-forest-labs/flux-schnell",  # Fast FLUX model
    "black-forest-labs/flux-1.1-pro",  # FLUX Pro
    "stabilityai/stable-diffusion-3",  # Stable Diffusion 3
]


@dataclass
class Scene:
    """Represents a single scene in the video."""
    title: str
    narration: str
    image_prompt: str
    duration: float = 5.0


class VideoGenerator:
    """
    Generates video summaries from document content.

    Uses:
    - OpenRouter for AI-generated images (FLUX, Stable Diffusion)
    - Edge TTS for narration
    - ffmpeg for video composition (slideshow)
    """

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = Path(output_dir) if output_dir else Path("data/video_output")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._check_ffmpeg()

    def _check_ffmpeg(self) -> bool:
        """Check if ffmpeg is available."""
        try:
            result = subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.returncode == 0
        except Exception:
            logger.warning("ffmpeg not found. Video composition may fail.")
            return False

    async def generate_video_summary(
        self,
        document_content: str,
        document_title: str,
        config: VideoConfig,
        session_id: Optional[str] = None,
    ) -> VideoResult:
        """
        Generate a video summary from document content.

        Args:
            document_content: The full text content of the document(s)
            document_title: Title for the video
            config: Video generation configuration
            session_id: Optional session ID for file organization

        Returns:
            VideoResult with path to generated video file
        """
        start_time = time.time()

        try:
            # Step 1: Generate scenes/storyboard using LLM
            logger.info("Generating video storyboard...")
            scenes = await self._generate_storyboard(
                document_content, document_title, config
            )

            if not scenes:
                return VideoResult(
                    success=False,
                    error="Failed to generate video storyboard",
                    processing_time_ms=(time.time() - start_time) * 1000,
                )

            logger.info(f"Generated {len(scenes)} scenes")

            # Step 2: Generate images for each scene using OpenRouter
            logger.info("Generating images with AI...")
            images = await self._generate_images(scenes, config)

            if not images or len(images) != len(scenes):
                return VideoResult(
                    success=False,
                    error="Failed to generate all scene images",
                    processing_time_ms=(time.time() - start_time) * 1000,
                )

            # Step 3: Generate audio narration
            audio_path = None
            if config.include_audio:
                logger.info("Generating audio narration...")
                audio_path = await self._generate_narration(scenes, config, session_id)

            # Step 4: Compose video slideshow with ffmpeg
            logger.info("Composing final video...")
            video_path = await self._compose_video(
                scenes, images, audio_path, document_title, config, session_id
            )

            if not video_path or not Path(video_path).exists():
                return VideoResult(
                    success=False,
                    error="Failed to compose video",
                    processing_time_ms=(time.time() - start_time) * 1000,
                )

            # Get file info
            file_size = Path(video_path).stat().st_size
            total_duration = sum(s.duration for s in scenes)

            logger.info(f"Video generated: {video_path} ({file_size} bytes, {total_duration:.0f}s)")

            return VideoResult(
                success=True,
                video_path=video_path,
                duration_seconds=total_duration,
                file_size_bytes=file_size,
                title=document_title,
                processing_time_ms=(time.time() - start_time) * 1000,
                metadata={
                    "scene_count": len(scenes),
                    "resolution": RESOLUTIONS[config.orientation],
                    "has_audio": config.include_audio,
                    "detail_level": config.detail_level.value,
                },
            )

        except Exception as e:
            logger.exception(f"Video generation failed: {e}")
            return VideoResult(
                success=False,
                error=str(e),
                processing_time_ms=(time.time() - start_time) * 1000,
            )

    async def _generate_storyboard(
        self,
        content: str,
        title: str,
        config: VideoConfig,
    ) -> List[Scene]:
        """Generate video storyboard/scenes using LLM."""
        try:
            from openai import AsyncOpenAI
            from ..config import get_settings

            settings = get_settings()

            if not settings.openrouter_api_key:
                return self._create_simple_storyboard(content, title, config)

            client = AsyncOpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=settings.openrouter_api_key,
            )

            scene_count = SCENE_COUNTS.get(config.detail_level, 6)

            prompt = f"""Create a video storyboard for a document summary video.

Document Title: {title}

Document Content (excerpt):
{content[:6000]}

Create exactly {scene_count} scenes for this video. For each scene provide:
1. A short title (3-5 words)
2. Narration text (2-3 sentences, about 30-50 words)
3. An image prompt for AI image generation (describe a professional, clean visual)

Format your response as JSON array:
[
  {{
    "title": "Scene Title",
    "narration": "The narration text to be spoken...",
    "image_prompt": "A professional illustration showing..."
  }}
]

Guidelines for image prompts:
- Use professional, corporate/business style
- Avoid text in images
- Prefer abstract/conceptual visualizations
- Use clean, modern design aesthetic
- Include relevant visual metaphors
- Be specific about colors, composition, and style

Generate the storyboard now:"""

            response = await client.chat.completions.create(
                model=settings.openrouter_model,
                messages=[
                    {"role": "system", "content": "You are a professional video storyboard creator. Output only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=2000,
            )

            result = response.choices[0].message.content

            # Parse JSON
            import json
            # Clean up markdown code blocks if present
            if "```json" in result:
                result = result.split("```json")[1].split("```")[0]
            elif "```" in result:
                result = result.split("```")[1].split("```")[0]

            scenes_data = json.loads(result.strip())

            return [
                Scene(
                    title=s.get("title", f"Scene {i+1}"),
                    narration=s.get("narration", ""),
                    image_prompt=s.get("image_prompt", "Professional business illustration"),
                    duration=config.scene_duration,
                )
                for i, s in enumerate(scenes_data)
            ]

        except Exception as e:
            logger.warning(f"LLM storyboard generation failed: {e}, using simple storyboard")
            return self._create_simple_storyboard(content, title, config)

    def _create_simple_storyboard(
        self,
        content: str,
        title: str,
        config: VideoConfig,
    ) -> List[Scene]:
        """Create simple storyboard without LLM."""
        scene_count = SCENE_COUNTS.get(config.detail_level, 6)

        # Split content into chunks
        words = content.split()
        chunk_size = max(1, len(words) // scene_count)

        scenes = []
        for i in range(scene_count):
            start = i * chunk_size
            end = start + chunk_size
            chunk = " ".join(words[start:end])

            # Take first 50 words for narration
            narration = " ".join(chunk.split()[:50])

            scenes.append(Scene(
                title=f"{title} - Part {i+1}",
                narration=narration if narration else f"Section {i+1} of the document.",
                image_prompt=f"Professional business illustration representing {title}, modern clean design, abstract visualization, corporate style, vibrant colors, section {i+1}",
                duration=config.scene_duration,
            ))

        return scenes

    async def _generate_images(
        self,
        scenes: List[Scene],
        config: VideoConfig,
    ) -> List[bytes]:
        """Generate images for scenes using OpenRouter image models."""
        try:
            import httpx
            from ..config import get_settings

            settings = get_settings()

            if not settings.openrouter_api_key:
                logger.warning("OpenRouter API key not set, using placeholder images")
                return await self._generate_placeholder_images(scenes, config)

            # Determine size based on orientation
            width, height = RESOLUTIONS[config.orientation]

            images = []
            for i, scene in enumerate(scenes):
                logger.info(f"Generating image {i+1}/{len(scenes)}...")

                image_bytes = await self._generate_single_image(
                    scene.image_prompt,
                    width,
                    height,
                    settings.openrouter_api_key
                )

                if image_bytes:
                    images.append(image_bytes)
                else:
                    # Use placeholder if generation fails
                    logger.warning(f"Using placeholder for scene {i+1}")
                    placeholder = await self._create_placeholder_image(scene.title, config)
                    images.append(placeholder)

            return images

        except Exception as e:
            logger.warning(f"Image generation failed: {e}, using placeholders")
            return await self._generate_placeholder_images(scenes, config)

    async def _generate_single_image(
        self,
        prompt: str,
        width: int,
        height: int,
        api_key: str,
    ) -> Optional[bytes]:
        """Generate a single image using OpenRouter."""
        import httpx

        # Try each model in order
        for model in IMAGE_MODELS:
            try:
                async with httpx.AsyncClient(timeout=120.0) as client:
                    response = await client.post(
                        "https://openrouter.ai/api/v1/images/generations",
                        headers={
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": model,
                            "prompt": prompt,
                            "n": 1,
                            "size": f"{width}x{height}",
                            "response_format": "b64_json",
                        },
                    )

                    if response.status_code == 200:
                        data = response.json()
                        if "data" in data and len(data["data"]) > 0:
                            b64_image = data["data"][0].get("b64_json")
                            if b64_image:
                                logger.info(f"Successfully generated image with {model}")
                                return base64.b64decode(b64_image)

                            # If URL is provided instead
                            url = data["data"][0].get("url")
                            if url:
                                img_response = await client.get(url)
                                if img_response.status_code == 200:
                                    logger.info(f"Successfully downloaded image from {model}")
                                    return img_response.content
                    else:
                        logger.warning(f"Model {model} failed: {response.status_code} - {response.text[:200]}")

            except Exception as e:
                logger.warning(f"Model {model} error: {e}")
                continue

        # If all OpenRouter models fail, try using Together AI or fallback to placeholder
        logger.warning("All image models failed, using placeholder")
        return None

    async def _generate_placeholder_images(
        self,
        scenes: List[Scene],
        config: VideoConfig,
    ) -> List[bytes]:
        """Generate placeholder images when AI generation is not available."""
        images = []
        for scene in scenes:
            img = await self._create_placeholder_image(scene.title, config)
            images.append(img)
        return images

    async def _create_placeholder_image(
        self,
        title: str,
        config: VideoConfig,
    ) -> bytes:
        """Create a placeholder image with text and gradient."""
        try:
            from PIL import Image, ImageDraw, ImageFont

            width, height = RESOLUTIONS[config.orientation]

            # Create gradient background
            img = Image.new("RGB", (width, height), "#1a1a2e")
            draw = ImageDraw.Draw(img)

            # Draw gradient effect (purple to blue)
            for i in range(height):
                progress = i / height
                r = int(26 + progress * 40)
                g = int(26 + progress * 20)
                b = int(80 + progress * 60)
                draw.line([(0, i), (width, i)], fill=(r, g, b))

            # Add decorative elements
            # Draw some abstract shapes
            import random
            random.seed(hash(title) % 1000)  # Consistent based on title

            for _ in range(5):
                x1 = random.randint(0, width)
                y1 = random.randint(0, height)
                size = random.randint(50, 200)
                alpha = random.randint(20, 60)

                # Draw semi-transparent circles
                for offset in range(size, 0, -5):
                    color = (100 + alpha, 100 + alpha, 200 + alpha // 2)
                    draw.ellipse(
                        [x1 - offset, y1 - offset, x1 + offset, y1 + offset],
                        outline=color
                    )

            # Add title text
            try:
                # Try to use a nice font
                font_size = min(width, height) // 20
                font = ImageFont.truetype("arial.ttf", font_size)
            except:
                font = ImageFont.load_default()

            # Wrap text if too long
            max_chars = 30
            wrapped_title = title[:max_chars] + "..." if len(title) > max_chars else title

            # Center text
            text_bbox = draw.textbbox((0, 0), wrapped_title, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]
            x = (width - text_width) // 2
            y = (height - text_height) // 2

            # Draw text with shadow
            shadow_offset = 3
            draw.text((x + shadow_offset, y + shadow_offset), wrapped_title, fill="#000000", font=font)
            draw.text((x, y), wrapped_title, fill="white", font=font)

            # Save to bytes
            buffer = io.BytesIO()
            img.save(buffer, format="PNG", quality=95)
            return buffer.getvalue()

        except Exception as e:
            logger.error(f"Failed to create placeholder: {e}")
            # Return a minimal valid PNG (1x1 pixel)
            return self._create_minimal_png()

    def _create_minimal_png(self) -> bytes:
        """Create a minimal valid 1x1 PNG."""
        # Minimal valid PNG (1x1 black pixel)
        return bytes([
            0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,
            0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,
            0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
            0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53,
            0xDE, 0x00, 0x00, 0x00, 0x0C, 0x49, 0x44, 0x41,
            0x54, 0x08, 0xD7, 0x63, 0x60, 0x60, 0x60, 0x00,
            0x00, 0x00, 0x04, 0x00, 0x01, 0x5C, 0xCD, 0xFF,
            0x69, 0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4E,
            0x44, 0xAE, 0x42, 0x60, 0x82
        ])

    async def _generate_narration(
        self,
        scenes: List[Scene],
        config: VideoConfig,
        session_id: Optional[str] = None,
    ) -> Optional[str]:
        """Generate audio narration for all scenes."""
        try:
            import edge_tts

            # Combine all narrations with pauses
            full_narration = " ... ".join(s.narration for s in scenes)

            # Get voice for language
            from .audio_generator import VOICE_MAP
            voice = VOICE_MAP.get(config.audio_language, "en-US-AriaNeural")

            # Generate unique filename
            content_hash = hashlib.md5(full_narration.encode()).hexdigest()[:8]
            timestamp = int(time.time())
            filename = f"narration_{timestamp}_{content_hash}.mp3"

            if session_id:
                output_dir = self.output_dir / session_id
                output_dir.mkdir(parents=True, exist_ok=True)
                output_path = output_dir / filename
            else:
                output_path = self.output_dir / filename

            communicate = edge_tts.Communicate(full_narration, voice)
            await communicate.save(str(output_path))

            logger.info(f"Narration saved to: {output_path}")
            return str(output_path)

        except Exception as e:
            logger.warning(f"Narration generation failed: {e}")
            return None

    async def _compose_video(
        self,
        scenes: List[Scene],
        images: List[bytes],
        audio_path: Optional[str],
        title: str,
        config: VideoConfig,
        session_id: Optional[str] = None,
    ) -> Optional[str]:
        """Compose final video slideshow using ffmpeg."""
        temp_dir = None
        try:
            from PIL import Image

            width, height = RESOLUTIONS[config.orientation]

            # Create temp directory for images
            temp_dir = tempfile.mkdtemp(prefix="video_gen_")

            # Save images to temp files and create file list
            image_files = []
            for i, (scene, img_bytes) in enumerate(zip(scenes, images)):
                img_path = os.path.join(temp_dir, f"scene_{i:03d}.png")

                # Resize image to target resolution
                img = Image.open(io.BytesIO(img_bytes))
                img = img.convert("RGB")
                img = img.resize((width, height), Image.Resampling.LANCZOS)
                img.save(img_path, "PNG")

                image_files.append((img_path, scene.duration))

            # Create ffmpeg concat file
            concat_file = os.path.join(temp_dir, "concat.txt")
            with open(concat_file, "w") as f:
                for img_path, duration in image_files:
                    f.write(f"file '{img_path}'\n")
                    f.write(f"duration {duration}\n")
                # Add last frame again (ffmpeg concat quirk)
                if image_files:
                    f.write(f"file '{image_files[-1][0]}'\n")

            # Generate output path
            content_hash = hashlib.md5(title.encode()).hexdigest()[:8]
            timestamp = int(time.time())
            filename = f"video_{timestamp}_{content_hash}.mp4"

            if session_id:
                output_dir = self.output_dir / session_id
                output_dir.mkdir(parents=True, exist_ok=True)
                output_path = output_dir / filename
            else:
                output_path = self.output_dir / filename

            # Build ffmpeg command
            if audio_path and Path(audio_path).exists():
                # With audio
                cmd = [
                    "ffmpeg", "-y",
                    "-f", "concat",
                    "-safe", "0",
                    "-i", concat_file,
                    "-i", audio_path,
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-shortest",
                    "-movflags", "+faststart",
                    str(output_path)
                ]
            else:
                # Without audio
                cmd = [
                    "ffmpeg", "-y",
                    "-f", "concat",
                    "-safe", "0",
                    "-i", concat_file,
                    "-c:v", "libx264",
                    "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart",
                    str(output_path)
                ]

            logger.info(f"Running ffmpeg: {' '.join(cmd)}")

            # Run ffmpeg
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )

            if result.returncode != 0:
                logger.error(f"ffmpeg failed: {result.stderr}")
                return None

            logger.info(f"Video created: {output_path}")
            return str(output_path)

        except subprocess.TimeoutExpired:
            logger.error("ffmpeg timed out")
            return None
        except FileNotFoundError:
            logger.error("ffmpeg not found. Please install ffmpeg.")
            return None
        except Exception as e:
            logger.exception(f"Video composition failed: {e}")
            return None
        finally:
            # Cleanup temp directory
            if temp_dir and os.path.exists(temp_dir):
                try:
                    shutil.rmtree(temp_dir)
                except Exception as e:
                    logger.warning(f"Failed to cleanup temp dir: {e}")
