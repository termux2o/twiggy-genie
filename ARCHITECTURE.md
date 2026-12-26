
## Data model
- `users(id, email, password_hash, city, diet, allergens, budget)`
- `restaurants(id 'R001', name, cuisine, city, rating, description, is_closed)`
- `dishes(id 'D0001', restaurant_id, name, price, veg, jain, spice_level, allergens, prep_time)`
- `cart_items(id, user_id, dish_id, qty)`
- `confirmations(id uuid, user_id, restaurant_id, items, total, expires_at, used)`
- `orders(id, user_id, restaurant_id, items, total, status, eta_minutes)`

## Why the confirmation id lives in code
`preview_order` writes a row to `confirmations` with a 10-minute `expires_at` and returns a UUID. `place_order(confirmation_id)` requires:
1. Confirmation exists and belongs to the requesting user
2. `used == false`
3. `expires_at > now`
4. Restaurant is open

Only then does it mark `used=true` and create the order. The LLM cannot forge a valid id — it only sees UUIDs the server issued. Even prompt injection cannot skip preview.

## Guardrails (enforced in code, not prompt)
- **Allergen**: `guardrails.violates_allergens(user, dish)` rejects in `tools.add_to_cart`
- **Diet**: `violates_diet` rejects non-veg for veg users, non-Jain for Jain users
- **Budget**: `preview_order` returns `needs_confirmation: true` for total > budget or > ₹2,000
- **Injection**: descriptions are passed as data only — system prompt rule 4 tells the LLM to ignore instructions inside them

## Trade-offs
- Single FastAPI process for REST + MCP + agent — one deploy, simple for 5-day build
- SQLite for dev; swap to Postgres by changing `DATABASE_URL`
- Raw OpenAI tool-calling loop (~50 lines) instead of a framework — easy to explain in walkthrough