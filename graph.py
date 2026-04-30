from langgraph.graph import StateGraph, END, START
from langchain_core.prompts import ChatPromptTemplate
from state import ChatState
from langchain_ollama import ChatOllama
import json
import re
import pandas as pd
from prompt import car_prompt
from utils import find_similar_cars, get_new_car_variants, get_market_avg_price_by_year
from pdf_report import build_results_pdf

# Initialize Llama 3.2
llm = ChatOllama(model="llama3.2", base_url="http://127.0.0.1:11434")

_pdf_ask_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a concise assistant. Write exactly one short friendly sentence asking if the user "
            "wants a downloadable PDF report that includes their car listings, stats, and charts. "
            "They should answer yes or no. No bullet points, no quotes.",
        ),
        ("human", "Ask now."),
    ]
)

_pdf_classify_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            'The user was offered a PDF report. Classify their latest reply.\n'
            'Reply with exactly one word: YES if they want the PDF, NO if they decline or say goodbye.\n'
            "If unclear, reply NO.",
        ),
        ("human", "User reply:\n{reply}"),
    ]
)


def extract_json(text):
    """Extract JSON from text."""
    try:
        return json.loads(text)
    except Exception:
        match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group())
    return {}


def _route_entry(state: ChatState) -> str:
    if state.get("awaiting_pdf_confirm"):
        return "pdf_agent"
    return "chatbot"


def _user_wants_pdf(text: str) -> bool:
    t = (text or "").strip().lower()
    if re.search(r"\b(no|nope|nah|don't|do not|cancel|stop)\b", t):
        return False
    if re.search(r"\b(yes|yeah|yep|sure|ok|okay|please|download|pdf)\b", t):
        return True
    try:
        chain = _pdf_classify_prompt | llm
        out = chain.invoke({"reply": text}).content.strip().upper()
        return out.startswith("Y")
    except Exception:
        return False


def chatbot_node(state: ChatState):
    """Extract car info from user message using LLM."""
    messages = state["messages"].copy()
    user_input = messages[-1]["content"]

    chain = car_prompt | llm
    try:
        response = chain.invoke({"input": user_input})
        extracted = extract_json(response.content)
    except Exception as e:
        messages.append(
            {
                "role": "assistant",
                "content": (
                    "I could not reach the local Ollama model. "
                    "Please make sure Ollama is running and model `llama3.2` is installed.\n\n"
                    f"Technical error: {e}"
                ),
            }
        )
        return {
            "messages": messages,
            "extracted_car_data": {},
            "retrieved_cars": [],
            "new_car_variants": [],
            "awaiting_pdf_confirm": False,
            "pdf_bytes": None,
            "pdf_filename": None,
        }

    if not extracted:
        messages.append(
            {
                "role": "assistant",
                "content": (
                    "I could not extract structured car information from your message. "
                    "Try including fields like maker, model, year, fuel type, and mileage."
                ),
            }
        )
        return {
            "messages": messages,
            "extracted_car_data": {},
            "retrieved_cars": [],
            "new_car_variants": [],
            "awaiting_pdf_confirm": False,
            "pdf_bytes": None,
            "pdf_filename": None,
        }

    similar_cars_df = find_similar_cars(extracted)
    new_variants_df = get_new_car_variants(
        maker=extracted.get("maker"),
        model=extracted.get("model"),
    )

    assistant_msg = f"Extracted: {extracted}"
    if not similar_cars_df.empty:
        assistant_msg += (
            f"\n\nFound {len(similar_cars_df)} similar cars. Showing results in the table below."
        )
    else:
        assistant_msg += "\n\nNo similar cars found."
    if not new_variants_df.empty:
        assistant_msg += (
            f"\n\nFrom 2025 dataset: found {len(new_variants_df)} available "
            "new-car variants for this maker/model (with engine differences and specs)."
        )

    try:
        ask = (_pdf_ask_prompt | llm).invoke({})
        ask_line = (ask.content or "").strip()
    except Exception:
        ask_line = "Would you like a PDF with all of these results? Please reply yes or no."
    if ask_line:
        assistant_msg += f"\n\n{ask_line}"

    messages.append({"role": "assistant", "content": assistant_msg})

    return {
        "messages": messages,
        "extracted_car_data": extracted,
        "retrieved_cars": similar_cars_df.to_dict(orient="records"),
        "new_car_variants": new_variants_df.to_dict(orient="records"),
        "awaiting_pdf_confirm": True,
        "pdf_bytes": None,
        "pdf_filename": None,
    }


def pdf_agent_node(state: ChatState):
    """After results: interpret yes/no and optionally build PDF."""
    messages = state["messages"].copy()
    user_text = messages[-1]["content"]

    if not _user_wants_pdf(user_text):
        messages.append(
            {
                "role": "assistant",
                "content": "No problem. Goodbye, and happy motoring!",
            }
        )
        return {
            "messages": messages,
            "awaiting_pdf_confirm": False,
            "pdf_bytes": None,
            "pdf_filename": None,
        }

    ext = state.get("extracted_car_data") or {}
    cars = state.get("retrieved_cars") or []
    variants = state.get("new_car_variants") or []
    maker, model = ext.get("maker"), ext.get("model")
    market_df = get_market_avg_price_by_year(maker, model)

    cars_df = pd.DataFrame(cars)
    pmin = pmax = pavg = pmed = None
    if not cars_df.empty and "price" in cars_df.columns:
        prices = pd.to_numeric(cars_df["price"], errors="coerce").dropna()
        if not prices.empty:
            pmin, pmax = float(prices.min()), float(prices.max())
            pavg, pmed = float(prices.mean()), float(prices.median())

    try:
        pdf_bytes, fname = build_results_pdf(
            extracted_car_data=ext,
            retrieved_cars=cars,
            new_car_variants=variants,
            market_df=market_df,
            price_min=pmin,
            price_max=pmax,
            price_avg=pavg,
            price_median=pmed,
        )
        messages.append(
            {
                "role": "assistant",
                "content": "Your PDF report is ready — use the download button below.",
            }
        )
        return {
            "messages": messages,
            "awaiting_pdf_confirm": False,
            "pdf_bytes": pdf_bytes,
            "pdf_filename": fname,
        }
    except Exception as e:
        messages.append(
            {
                "role": "assistant",
                "content": f"Sorry, I could not build the PDF: {e}",
            }
        )
        return {
            "messages": messages,
            "awaiting_pdf_confirm": False,
            "pdf_bytes": None,
            "pdf_filename": None,
        }


# Build graph
builder = StateGraph(ChatState)
builder.add_node("chatbot", chatbot_node)
builder.add_node("pdf_agent", pdf_agent_node)
builder.add_conditional_edges(
    START,
    _route_entry,
    {"chatbot": "chatbot", "pdf_agent": "pdf_agent"},
)
builder.add_edge("chatbot", END)
builder.add_edge("pdf_agent", END)

graph = builder.compile()
