const SYSTEM_PROMPT =
  "You are a senior fraud investigator writing a case note for a reviewer. " +
  "Use ONLY the facts in the evidence packet. Never invent account details, " +
  "amounts or dates. If evidence is thin, say so and lower your confidence. " +
  "Be concise: the summary is max 4 sentences. Recommend one action and say " +
  "what extra evidence would change your mind.";

module.exports = async function handler(request, response) {
  if (request.method !== "POST") {
    response.setHeader("Allow", "POST");
    return response.status(405).json({ error: "Use a POST request." });
  }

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

  if (body.accessCode !== process.env.ACCESS_CODE) {
    return response.status(401).json({ error: "Incorrect access code." });
  }

  if (typeof body.packet !== "string" || !body.packet.trim()) {
    return response.status(400).json({ error: "Paste an evidence packet first." });
  }

  if (!process.env.OPENROUTER_API_KEY) {
    return response.status(500).json({ error: "The service is not configured." });
  }

  let apiResponse;
  try {
    apiResponse = await fetch(
      "https://openrouter.ai/api/v1/chat/completions",
      {
        method: "POST",
        headers: {
          Authorization: "Bearer " + process.env.OPENROUTER_API_KEY,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          model: "openrouter/free",
          messages: [
            { role: "system", content: SYSTEM_PROMPT },
            { role: "user", content: body.packet },
          ],
        }),
      },
    );
  } catch (error) {
    console.error("Could not reach OpenRouter:", error);
    return response.status(502).json({ error: "Could not reach the AI service." });
  }

  if (!apiResponse.ok) {
    console.error("OpenRouter returned HTTP", apiResponse.status);
    return response.status(502).json({ error: "The AI service could not write a case note." });
  }

  let result;
  try {
    result = await apiResponse.json();
  } catch (error) {
    console.error("OpenRouter returned invalid JSON:", error);
    return response.status(502).json({ error: "The AI service returned an invalid response." });
  }

  const note = result.choices?.[0]?.message?.content;
  if (typeof note !== "string" || !note.trim()) {
    return response.status(502).json({ error: "The AI service returned no case note." });
  }

  return response.status(200).json({ note });
};
