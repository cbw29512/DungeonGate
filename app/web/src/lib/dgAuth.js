const DG_TOKEN_KEY = "dg_token";

function b64UrlToUtf8(b64url) {
  const b64 = b64url.replace(/-/g, "+").replace(/_/g, "/");
  const pad = b64.length % 4 === 0 ? "" : "=".repeat(4 - (b64.length % 4));
  const bin = atob(b64 + pad);
  let str = "";
  for (let i = 0; i < bin.length; i++) str += String.fromCharCode(bin.charCodeAt(i));
  // decode UTF-8
  try { return decodeURIComponent(escape(str)); } catch { return str; }
}

export function dgGetToken() {
  return localStorage.getItem(DG_TOKEN_KEY) || "";
}

export function dgSetToken(token) {
  if (!token) return;
  localStorage.setItem(DG_TOKEN_KEY, token);
}

export function dgClearAuth() {
  localStorage.removeItem(DG_TOKEN_KEY);
}

export function dgDecodeJwtPayload(token) {
  try {
    if (!token || token.split(".").length < 2) return null;
    const payload = token.split(".")[1];
    return JSON.parse(b64UrlToUtf8(payload));
  } catch {
    return null;
  }
}

export function dgGetRoleFromToken(token) {
  const p = dgDecodeJwtPayload(token);
  if (!p) return "";
  // common patterns
  return (p.role || p.roles?.[0] || p.r || "").toString();
}

export function dgIsRoleAllowed(role, allow) {
  if (!role) return false;
  if (!allow) return true;
  const arr = Array.isArray(allow) ? allow : [allow];
  return arr.includes(role);
}

export function dgRoleHome(role) {
  if (role === "admin") return "/admin";
  if (role === "dm") return "/dm";
  if (role === "player") return "/player";
  return "/login";
}