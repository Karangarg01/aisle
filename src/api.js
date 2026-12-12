export async function request(path, method = "GET", body, signal, idempotencyKey) {
  const session = JSON.parse(sessionStorage.getItem("session"));
  const response = await fetch("/api/" + path, {
    method,
    body: JSON.stringify(body),
    signal,
    headers: {
      "Content-Type": "application/json",
      ...(idempotencyKey && { "Idempotency-Key": idempotencyKey }),
      ...(session && { Authorization: "Bearer " + session.token }),
    },
  });
  if (response.status === 204) return;
  const data = await response.json();
  if (!response.ok) {
    if (response.status === 401 && session) {
      sessionStorage.removeItem("session");
      location.reload();
    }
    const detail = data.detail;
    throw new Error(
      Array.isArray(detail)
        ? detail.map((d) => d.loc.at(-1) + " — " + d.msg).join(", ")
        : detail,
    );
  }
  return data;
}
export const money = (n) =>
  "₹" + n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
export const date = (s) =>
  new Date(s).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }) + " IST";
export const istInput = (s) =>
  new Date(Date.parse(s) + 330 * 60000).toISOString().slice(0, 16);
