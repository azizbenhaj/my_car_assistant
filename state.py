from typing import TypedDict

class ChatState(TypedDict):
    messages: list  # List of {"role": "user"/"assistant", "content": "..."}
    extracted_car_data: dict  # Extracted car info (intent, maker, model, etc.)