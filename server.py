import json
import re
import os
from flask import Flask, request, jsonify, send_from_directory
import anthropic

app = Flask(__name__, static_folder=".")


@app.route("/")
def index():
    return send_from_directory(".", "index.html")


@app.route("/api/analyze", methods=["POST"])
def analyze():
    data = request.json or {}
    origin    = data.get("origin", "").strip().upper()
    dest      = data.get("destination", "").strip().upper()
    works_for = data.get("worksFor", "").strip()
    api_key   = data.get("apiKey", "").strip() or os.environ.get("ANTHROPIC_API_KEY", "")

    if not origin or not dest:
        return jsonify({"error": "Origin and destination are required."}), 400
    if not api_key:
        return jsonify({"error": "Anthropic API key is required."}), 400

    client = anthropic.Anthropic(api_key=api_key)

    if works_for:
        personalization = (
            f"The user works for {works_for}. "
            f"Write the Strategic Takeaway exclusively from {works_for}'s perspective: "
            f"what does this route mean for {works_for}? Where is {works_for} strong or vulnerable? "
            f"What should {works_for}'s network team do? Begin the takeaway with 'For {works_for},...'."
        )
    else:
        personalization = (
            "Write the Strategic Takeaway from a neutral analyst perspective. "
            "Do not favor any carrier. Identify who is winning and why."
        )

    system = (
        "You are a senior airline strategy consultant producing precise, data-rich route analysis reports. "
        "Use web search to gather current information. Cite specific numbers, carrier names, and dates. "
        "Be direct — no hedging. Return ONLY valid JSON as instructed."
    )

    prompt = f"""Produce a comprehensive route analysis for: {origin} → {dest}

PERSONALIZATION INSTRUCTION:
{personalization}

CONFIDENCE LABEL RULES — apply one of these three labels after every key statistic in content fields:
- [confirmed]   = sourced from a named OTA, publication, or official data (e.g. Cirium, OAG, DOT, airline IR)
- [ai-estimate] = Claude-generated estimate based on route signals — not from a data source
- [synthesized] = Claude's analytical conclusion drawn from multiple confirmed sources

Search the web for current data, then return ONLY a valid JSON object with no markdown fences, no preamble:

{{
  "route": "{origin} → {dest}",
  "generatedDate": "today's date as: Month DD, YYYY",
  "worksFor": "{works_for}",
  "sections": {{

    "strategicTakeaway": {{
      "title": "Strategic Takeaway",
      "icon": "🎯",
      "content": "3-5 sentences. {personalization.split('.')[0]}. Identify the key dynamic (hub dominance, LCC disruption, premium battle, capacity war). End with the single most actionable insight. Tag stats with [confirmed], [ai-estimate], or [synthesized]."
    }},

    "routeOverview": {{
      "title": "Route Overview",
      "icon": "✈",
      "carriers": [
        {{
          "name": "<full carrier name>",
          "code": "<IATA 2-letter code>",
          "aircraft": "<aircraft type(s)>",
          "weeklySeats": <integer, one-way weekly seats>,
          "weeklyFrequency": <integer, one-way weekly departures>,
          "confidence": "<confirmed | ai-estimate | synthesized>"
        }}
      ],
      "content": "Markdown. Brief contextual notes on the route: distance, flight time, key hubs served, codeshare/alliance landscape. Tag stats."
    }},

    "demandProfile": {{
      "title": "Demand Profile",
      "icon": "📊",
      "mix": {{
        "business":   <integer 0-100, % of pax>,
        "leisure":    <integer 0-100>,
        "vfr":        <integer 0-100, visiting friends/relatives; 0 if negligible>,
        "government": <integer 0-100, gov/military; 0 if negligible>
      }},
      "mixConfidence": "ai-estimate",
      "loadFactor": <integer 0-100>,
      "loadFactorConfidence": "<confirmed | ai-estimate | synthesized>",
      "seasonPeak": "<e.g. Jun–Sep, Dec>",
      "content": "Markdown. Demand drivers, forward booking trend, seasonality detail, O&D vs connecting split. Tag stats."
    }},

    "yieldEnvironment": {{
      "title": "Yield Environment",
      "icon": "💰",
      "fareLadder": {{
        "currency": "USD",
        "floor":   {{ "fare": <integer>, "label": "<e.g. Sale / Basic Economy>" }},
        "average": {{ "fare": <integer>, "label": "<e.g. Avg All-In Economy>" }},
        "peak":    {{ "fare": <integer>, "label": "<e.g. Walk-up / Flex>" }}
      }},
      "content": "Markdown. Yield per RPM or RASK, premium vs economy revenue split, YoY trajectory, RM dynamics. Tag stats."
    }},

    "capacitySchedule": {{
      "title": "Capacity & Schedule",
      "icon": "📅",
      "carriers": [
        {{
          "name": "<full carrier name>",
          "code": "<IATA 2-letter code>",
          "weeklyFrequency": <integer, one-way departures/week>,
          "aircraft": "<aircraft type(s)>",
          "seatsPerFlight": <integer, avg seats/departure>,
          "weeklySeats": <integer>,
          "confidence": "<confirmed | ai-estimate | synthesized>"
        }}
      ],
      "content": "Markdown. Recent capacity changes with dates, schedule patterns, fleet substitutions, hub timing."
    }},

    "competitiveFlashpoints": {{
      "title": "Competitive Flashpoints",
      "icon": "⚡",
      "scoreboard": {{
        "winner": {{ "label": "<carrier or entity>", "reason": "<one crisp sentence on competitive advantage>" }},
        "loser":  {{ "label": "<carrier or entity, empty string if none>", "reason": "<one sentence, empty if none>" }},
        "threat": {{ "label": "<carrier or upcoming entrant>", "reason": "<one sentence on near-term threat>" }}
      }},
      "content": "Markdown. New entrants, exits, launches, competitive responses, pricing/capacity battles. Tag stats."
    }},

    "latestNews": {{
      "title": "Latest News",
      "icon": "📰",
      "content": "Markdown. 4-6 news items from last 90 days. Format: **[Mon YYYY]** — item. Include carrier, topic, context."
    }},

    "pricingIntelligence": {{
      "title": "Pricing Intelligence",
      "icon": "🏷",
      "currency": "USD",
      "cabins": [
        {{
          "name": "<Economy | Premium Economy | Business | First>",
          "low":  <integer>,
          "mid":  <integer>,
          "high": <integer>,
          "confidence": "<confirmed | ai-estimate | synthesized>",
          "available": true
        }}
      ],
      "content": "Markdown. Advance purchase patterns, sale dynamics, premium cabin occupancy, ancillary fees. Tag stats."
    }}

  }}
}}

HARD CONSTRAINTS:
- demandProfile.mix values MUST be integers summing to exactly 100
- demandProfile.mixConfidence MUST be "ai-estimate" (never "confirmed" — this is always estimated)
- routeOverview.carriers and capacitySchedule.carriers MUST list every operating carrier found — no omissions
- weeklySeats in routeOverview.carriers should match capacitySchedule.carriers for the same airline
- fareLadder.floor < fareLadder.average < fareLadder.peak
- All numeric fields MUST be numbers, not strings
- Return ONLY the JSON — no text before or after, no code fences"""

    messages = [{"role": "user", "content": prompt}]
    tools = [{"type": "web_search_20250305", "name": "web_search"}]
    text = ""

    for _ in range(14):
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=10000,
            system=system,
            tools=tools,
            messages=messages,
        )

        if response.stop_reason == "end_turn":
            text = next((b.text for b in response.content if b.type == "text"), "")
            break

        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})
            results = [
                {"type": "tool_result", "tool_use_id": b.id, "content": ""}
                for b in response.content if b.type == "tool_use"
            ]
            if results:
                messages.append({"role": "user", "content": results})
            continue

        text = next((b.text for b in response.content if b.type == "text"), "")
        break

    if not text:
        return jsonify({"error": "No text response from Claude."}), 500

    text = re.sub(r"^```(?:json)?\s*", "", text.strip())
    text = re.sub(r"\s*```$", "", text.strip())

    try:
        report = json.loads(text)
        return jsonify(report)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return jsonify(json.loads(match.group()))
            except Exception:
                pass
        return jsonify({"error": "Could not parse response as JSON.", "raw": text[:1000]}), 500


if __name__ == "__main__":
    print("\n  RouteIQ v3 — http://localhost:5001\n")
    app.run(debug=False, port=5001)
