# -*- coding: utf-8 -*-
"""
NanoBanana Pro - gemini-3-pro-image-preview (image-to-image)
"""
import io
from PIL import Image

MODEL = "gemini-3-pro-image-preview"


class NanoBananaClient:

    def __init__(self, api_key: str = None):
        self.api_key = api_key

    def render(self, prompt: str, negative_prompt: str = "", input_image=None, **kwargs):
        if not self.api_key:
            raise ValueError("API 키 없음")

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.api_key)

        full_prompt = prompt
        if negative_prompt:
            full_prompt += f"\n\nDo NOT include: {negative_prompt}"

        if input_image is not None:
            buf = io.BytesIO()
            input_image.save(buf, "JPEG", quality=90)
            contents = [
                types.Part.from_text(text=full_prompt),
                types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg")
            ]
        else:
            contents = [types.Part.from_text(text=full_prompt)]

        response = client.models.generate_content(
            model=MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE", "TEXT"]
            )
        )

        for part in response.candidates[0].content.parts:
            if part.inline_data is not None:
                return Image.open(io.BytesIO(part.inline_data.data))

        return None
