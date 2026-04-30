from typing import TypedDict


class ChatState(TypedDict):
    messages: list  # List of {"role": "user"/"assistant", "content": "..."}
    extracted_car_data: dict  # Extracted car info (intent, maker, model, etc.)
    retrieved_cars: list  # List of matching car rows for table display
    new_car_variants: list  # Variants from 2025 dataset for selected maker/model
    awaiting_pdf_confirm: bool  # After results, wait for yes/no on PDF
    pdf_bytes: bytes | None  # Populated when user accepts PDF
    pdf_filename: str | None  # Suggested download name
