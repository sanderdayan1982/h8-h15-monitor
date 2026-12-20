// Proxy FRED — inyecta la api_key server-side desde variable de entorno.
//
// Seguridad (acta T20DIC-H8, 20-dic-2026): antes reenviaba CUALQUIER endpoint/serie de FRED con la
// clave del propietario (proxy abierto: cualquiera podía agotar el cupo de 120 req/min y dejar el
// panel sin datos). Ahora solo sirve /series/observations de las series que usa index.html, solo GET,
// con parámetros conocidos y cabecera de caché corta. Para añadir una serie: ALLOWED_SERIES + test.
const ALLOWED_SERIES = new Set([
  // H.8 (index.html, specs H8)
  "TOTBKCR", "TOTLL", "TOTCI", "DPSACBW027SBOG", "H8B3094NCBA",
  // H.15 (index.html, specs H15)
  "DFF", "DTB3", "DGS2", "DGS10",
]);
const ALLOWED_ENDPOINTS = new Set(["/series/observations"]);
const ALLOWED_PARAMS = new Set([
  "series_id", "file_type", "sort_order", "observation_start", "observation_end", "limit", "offset", "units", "frequency",
]);

function json(statusCode, obj, extraHeaders) {
  return {
    statusCode,
    headers: Object.assign({ "Content-Type": "application/json" }, extraHeaders || {}),
    body: JSON.stringify(obj),
  };
}

// Valida la petición; devuelve { error } o { endpoint, params } (sin api_key).
function validate(event) {
  if ((event.httpMethod || "GET").toUpperCase() !== "GET") return { error: [405, "method not allowed"] };
  // Según cómo llegue la invocación (redirect o directa), event.path puede ser
  // "/fred-proxy/..." o "/.netlify/functions/fred-proxy/...".
  const endpoint = String(event.path || "")
    .replace(/^\/\.netlify\/functions\/fred-proxy/, "")
    .replace(/^\/fred-proxy/, "")
    .replace(/\/+$/, "");
  if (!ALLOWED_ENDPOINTS.has(endpoint)) return { error: [403, "endpoint not allowed"] };
  const q = event.queryStringParameters || {};
  const seriesId = String(q.series_id || "").toUpperCase();
  if (!ALLOWED_SERIES.has(seriesId)) return { error: [403, "series not allowed"] };
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (k === "api_key") continue;
    if (!ALLOWED_PARAMS.has(k)) return { error: [400, "parameter not allowed: " + k] };
    params.set(k, k === "series_id" ? seriesId : String(v));
  }
  return { endpoint, params };
}

exports.validate = validate;
exports.ALLOWED_SERIES = ALLOWED_SERIES;

exports.handler = async function (event) {
  const v = validate(event);
  if (v.error) return json(v.error[0], { error_message: v.error[1] });
  const KEY = process.env.FRED_API_KEY;
  if (!KEY) return json(500, { error_message: "FRED_API_KEY env var not set" });
  v.params.set("api_key", KEY);
  const url = "https://api.stlouisfed.org/fred" + v.endpoint + "?" + v.params.toString();
  try {
    const resp = await fetch(url);
    const body = await resp.text();
    return {
      statusCode: resp.status,
      headers: { "Content-Type": "application/json", "Cache-Control": "public, max-age=300" },
      body: body,
    };
  } catch (e) {
    return json(502, { error_message: String(e) });
  }
};
