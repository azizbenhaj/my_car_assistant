from langgraph.graph import StateGraph, END
from state import ChatState
from langchain_ollama import ChatOllama
import json
import re
from prompt import car_prompt

# Initialize Llama 3.2
llm = ChatOllama(model="llama3.2", base_url="http://127.0.0.1:11434")

def extract_json(text):
    """Extract JSON from text."""
    try:
        return json.loads(text)
    except:
        match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
        if match:
            return json.loads(match.group())
    return {}

def chatbot_node(state: ChatState):
    """Extract car info from user message using LLM."""
    messages = state["messages"].copy()
    user_input = messages[-1]["content"]
    
    # Extract car info from latest user message
    chain = car_prompt | llm
    response = chain.invoke({"input": user_input})
    extracted = extract_json(response.content)
    
    # Add assistant message to messages
    assistant_msg = f"Extracted: {extracted}"
    messages.append({"role": "assistant", "content": assistant_msg})
    
    return {"messages": messages, "extracted_car_data": extracted}

# Build graph
builder = StateGraph(ChatState)
builder.add_node("chatbot", chatbot_node)
builder.set_entry_point("chatbot")
builder.add_edge("chatbot", END)

graph = builder.compile()

