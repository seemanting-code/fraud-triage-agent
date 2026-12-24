const SYSTEM_PROMPT =
  "You are a senior fraud investigator writing a case note for a reviewer. " +
  "Use ONLY the facts in the evidence packet. Never invent account details, " +
  "amounts or dates. If evidence is thin, say so and lower your confidence. " +
  "Be concise: the summary is max 4 sentences. Recommend one action and say " +
  "what extra evidence would change your mind.";

const { timingSafeEqual } = require("node:crypto");

// Best-effort demo rate limit: this Map lives in one serverless instance,
// so counts reset on cold starts and are not shared across instances.
// That scope is acceptable for a gated portfolio demo; a production
// endpoint would use a shared store (e.g. Redis) instead.
const RATE_LIMIT_WINDOW_MS = 10 * 60 * 1000;
const RATE_LIMIT_MAX_REQUESTS = 10;
const requestsByIp = new Map();

module.exports = async function handler(request, response) {
  if (request.method !== "POST") {
    response.setHeader("Allow", "POST");
    return response.status(405).json({ error: "Use a POST request." });
  }

  const forwardedFor = request.headers["x-forwarded-for"];
  const ip = (Array.isArray(forwardedFor) ? forwardedFor[0] : forwardedFor)
    ?.split(",")[0]
    .trim() || request.socket?.remoteAddress || "unknown";
  const now = Date.now();
  for (const [key, limit] of requestsByIp) {
    if (limit.resetAt <= now) requestsByIp.delete(key);
  }
  const limit = requestsByIp.get(ip);
  if (limit && limit.count >= RATE_LIMIT_MAX_REQUESTS) {
    return response.status(429).json({ error: "Too many requests. Please try again in a few minutes." });
  }
  requestsByIp.set(ip, {
    count: limit ? limit.count + 1 : 1,
    resetAt: limit ? limit.resetAt : now + RATE_LIMIT_WINDOW_MS,
  });

  if (!process.env.ACCESS_CODE) {
    return response.status(500).json({ error: "The service is not configured." });
  }

  let body = request.body;
  if (typeof body === "string") {
    try {
      body = JSON.parse(body);
    } catch {
      return response.status(400).json({ error: "The request body must be valid JSON." });
    }
  }

  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return response.status(400).json({ error: "The request body must be a JSON object." });
  }

  const suppliedCode = Buffer.from(String(body.accessCode ?? ""));
  const expectedCode = Buffer.from(process.env.ACCESS_CODE);
  const codeMatches =
    suppliedCode.length === expectedCode.length &&
    timingSafeEqual(suppliedCode, expectedCode);
  if (!codeMatches) {
    return response.status(401).json({ error: "Incorrect access code." });
  }

  if (typeof body.packet !== "string" || !body.packet.trim()) {
    return response.status(400).json({ error: "Paste an evidence packet first." });
  }

  if (body.packet.length > 20000) {
    return response.status(413).json({ error: "The evidence packet must be 20,000 characters or fewer." });
  }

  if (!process.env.OPENROUTER_API_KEY) {
    return response.status(500).json({ error: "The service is not configured." });
  }

  const requestBody = JSON.stringify({
    models: ["google/gemma-4-31b-it:free", "google/gemma-4-26b-a4b-it:free", "liquid/lfm-3-1.7b:free", "nvidia/nemotron-3.5-lightning:free", "z-ai/glm-5.3:free"],
    max_tokens: 800,
    messages: [
      { role: "system", content: SYSTEM_PROMPT },
      { role: "user", content: body.packet },
    ],
  });

  for (let attempt = 0; attempt < 2; attempt++) {
    let apiResponse;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30 * 1000);
    try {
      apiResponse = await fetch(
        "https://openrouter.ai/api/v1/chat/completions",
        {
          method: "POST",
          headers: {
            Authorization: "Bearer " + process.env.OPENROUTER_API_KEY,
            "Content-Type": "application/json",
          },
          signal: controller.signal,
          body: requestBody,
        },
      );
    } catch (error) {
      console.error("Could not reach OpenRouter:", error.message);
      if (error.name === "AbortError") {
        return response.status(504).json({ error: "The AI service took too long to respond. Please try again." });
      }
      return response.status(502).json({ error: "Could not reach the AI service." });
    } finally {
      clearTimeout(timeout);
    }

    if (!apiResponse.ok) {
      let responseBody = "";
      try {
        responseBody = await apiResponse.text();
      } catch (error) {
        console.error("Could not read OpenRouter response body:", error.message);
      }
      console.error("OpenRouter returned HTTP", apiResponse.status, responseBody.slice(0, 500));
      return response.status(502).json({ error: "The AI service could not write a case note." });
    }

    const rawApiResponse = apiResponse.clone();
    let result;
    try {
      result = await apiResponse.json();
    } catch (error) {
      console.error("OpenRouter returned invalid JSON:", error.message);
      return response.status(502).json({ error: "The AI service returned an invalid response." });
    }

    const note = result.choices?.[0]?.message?.content;
    if (typeof note === "string" && note.trim().length >= 200) {
      return response.status(200).json({ note });
    }

    let responseBody = "";
    try {
      responseBody = await rawApiResponse.text();
    } catch (error) {
      console.error("Could not read OpenRouter response body:", error.message);
    }
    console.error("OpenRouter returned no or short case note. Response body:", responseBody.slice(0, 500));
  }

  return response.status(502).json({ error: "The AI service returned no case note." });
};
