from langchain_core.prompts import ChatPromptTemplate

# Car extraction prompt
car_prompt = ChatPromptTemplate.from_messages([
    ("system", """You extract structured car information from user input. Return ONLY a valid JSON with these fields:
- intent: "buy" or "sell"
- maker
- model
- year
- engine_size
- fuel_type
- km
- body_type
- gearbox
- country

STRICT RULES:
1. "brand new", "new", "unused": → year = 2026 → km = 0
2. km: - "80k km" → 80000 - "100k" → 100000
3. Engine size: - "2.0", "2L", "2 liter" → 2.0
4. Fuel type: - gasoline, petrol → "gasoline" - diesel → "diesel" - electric → "electric" - hybrid → "hybrid"
5. Gearbox: - automatic → "automatic" - manual → "manual"
6. Body type: - SUV, sedan, hatchback, coupe, convertible
7. Intent: - "sell", "selling" → "sell" - "buy", "worth", "price check" → "buy"
8. Country - use full names: - "UK" → "United Kingdom" - "France" → "France"
9. If a field is missing → return null
10. Output MUST be valid JSON: - All strings in double quotes - No trailing commas - No explanations

Example 1:
Input: "Sell my 2018 BMW X3 diesel 2.0, SUV, automatic gearbox from UK"
Output: {{"intent": "sell", 
     "maker": "BMW", 
     "model": "X3", 
     "year": 2018, 
     "engine_size": 2.0, 
     "fuel_type": "diesel", 
     "km": null, 
     "gearbox": "automatic", 
     "body_type": "SUV", 
     "country": "United Kingdom"}}

Example 2:
Input: "I want to buy a brand new Audi A4 gasoline 2.0, sedan, manual gearbox from France"
Output: {{"intent": "buy", 
     "maker": "Audi", 
     "model": "A4", 
     "year": 2026, 
     "engine_size": 2.0, 
     "fuel_type": "gasoline", 
     "km": 0, 
     "gearbox": "manual", 
     "body_type": "sedan", 
     "country": "France"}}"""),
    ("human", "{input}")
])
